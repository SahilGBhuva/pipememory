"""Sensitivity band: use the model settings as a set of estimates, not a probability.

Same 7 L19 cases, 100 in-prior truths (seed 20261212), six tests, noise stream, detection limit
and day-57 72-h target as `scripts/mismatch_coverage.py` and `scripts/summary_matrix.py`.
**All truths and observations are simulated [SYN].**

For each truth, each model setting gives a middle answer (the 50th percentile of its forecast).
The band is the lowest and highest middle answer across these settings:

  all_off         app defaults: one stagnant structure (300x90), fixed sigma 0.15
  wall            wall thickness uncertain only: wall drawn 0.8-1.25x the entered wall
  noise           lab noise estimated only (leave-one-out adaptive sigma)
  large_ensemble  larger history ensemble only (900x270)
  sealed          one-structure model with a sealed outer wall (outer_bc noflux)
  batch           one-structure model with batch exposure (mode batch)
  flowing_use     flowing-use option only: 3 equal-weight structures (stagnant, full, partial flow)
  ramp            flow-ramp option only: 4 structures (stagnant, full, partial, rising ramp)
  all_five_on     all five app switches on: wall + adaptive sigma + larger ensemble +
                  flowing use + ramp (ramp replaces flowing use in the mixture)

`sealed` and `batch` are not app switches. They are single-structure engine alternates, computed
here as settings a user could choose by changing the model assumption. The larger ensemble is an
app switch, so it is included as its own estimate as well.

For each truth: low = min q50 across settings, high = max q50 across settings, and the band ratio
is low / q50(all_off) and high / q50(all_off). A truth is inside the band when low <= truth <= high.
This is a spread of model settings, not a probability interval. No default and no 90% interval changes.

Run:
    .venv/bin/python scripts/sensitivity_band_study.py
    .venv/bin/python scripts/sensitivity_band_study.py --reuse   # rebuild the json/csv summary
"""
from __future__ import annotations

import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from mismatch_coverage import N_TRUTHS, SCENARIOS, SEED  # noqa: E402
from summary_matrix import truth_for  # noqa: E402
from src.inference.ensemble import (Prior, WALL_UNCERTAINTY_SPAN, build_ensemble,  # noqa: E402
                                    build_structural_ensemble, update, weighted_quantiles)
from src.validation import benchmark as bm  # noqa: E402

OUT = ROOT / "results"
STEM = "sensitivity_band_study"
SCENARIO_ORDER = tuple(SCENARIOS)
CASE_LABEL = {
    "well_specified": "Clean control",
    "wall_thicker": "Thicker wall",
    "sealed_outer": "Sealed outer wall",
    "batch_exposure": "Batch exposure",
    "flow_between": "Flowing use",
    "noise_2x": "2x lab noise",
    "mismatch_all": "All five changes",
}
BASE = dict(mode="held", outer_bc="sink", wall_factor=1.0)
STAG = dict(name="stagnant gaps (default)", **BASE)
FULL = dict(name="full-gap flowing use", between="flow", **BASE)
PART = dict(name="partial flowing use (fraction of each gap)", flow_fraction_range=(0.0, 1.0),
            flow_order="last", **BASE)
RAMP = dict(name="steady rising flow ramp (start fraction and slope per gap)",
            flow_fraction_range=(0.0, 0.30), flow_slope_range=(0.05, 0.28), flow_order="first", **BASE)
RAMP_WEIGHTS = (1.0 / 6.0, 1.0 / 6.0, 1.0 / 6.0, 0.5)

SETTINGS = (
    ("all_off", "All off (default)", "all_off", False,
     "One stagnant structure, 300x90, fixed sigma 0.15; all switches off."),
    ("wall", "Wall uncertain", "wall", False,
     "Wall drawn 0.8-1.25x the entered wall; same as the app switch."),
    ("noise", "Noise estimated", "all_off", True,
     "Lab noise estimated from leave-one-out residuals; same as the app switch."),
    ("large_ensemble", "Larger ensemble", "large", False,
     "900x270 histories instead of 300x90; same as the app switch."),
    ("sealed", "Sealed outer wall", "sealed", False,
     "Single structure with a sealed outer wall (outer_bc noflux); not an app switch."),
    ("batch", "Batch exposure", "batch", False,
     "Single structure with batch exposure (mode batch); not an app switch."),
    ("flowing_use", "Flowing use", "flow", False,
     "3 equal-weight structures: stagnant, full flow, partial flow; same as the app switch."),
    ("ramp", "Flow ramp", "ramp", False,
     "4 structures: stagnant, full flow, partial flow, rising ramp; ramp weight 1/2; same as the app switch."),
    ("all_five_on", "All five on", "all_wall_ramp_large", True,
     "All five app switches on: wall uncertain + adaptive sigma + larger ensemble + flowing use + ramp."),
)
SETTING_LABEL = {k: lab for k, lab, _, _, _ in SETTINGS}
SETTING_KEYS = tuple(k for k, _, _, _, _ in SETTINGS)
SETTING_ENS = {k: e for k, _, e, _, _ in SETTINGS}
SETTING_ADAPTIVE = {k: a for k, _, _, a, _ in SETTINGS}
SETTING_NOTE = {k: note for k, _, _, _, note in SETTINGS}

_ENS: dict = {}


def ensembles() -> dict:
    """Build each prior ensemble once per worker process (same geometry, prior and seed as L19)."""
    if not _ENS:
        g, pr = bm.GEOM_ASSUMED, Prior()
        _ENS["all_off"] = build_ensemble(g, pr, n_phys=300, n_conc=90, seed=SEED)
        _ENS["wall"] = build_ensemble(g, pr, n_phys=300, n_conc=90, seed=SEED,
                                      wall_factor_range=WALL_UNCERTAINTY_SPAN)
        _ENS["large"] = build_ensemble(g, pr, n_phys=900, n_conc=270, seed=SEED)
        _ENS["sealed"] = build_ensemble(g, pr, n_phys=300, n_conc=90, seed=SEED, outer_bc="noflux")
        _ENS["batch"] = build_ensemble(g, Prior(exposure_mode="batch"), n_phys=300, n_conc=90, seed=SEED)
        _ENS["flow"] = build_structural_ensemble(g, pr, structures=[STAG, FULL, PART],
                                                 n_phys_per=100, n_conc=90, seed=SEED)
        _ENS["ramp"] = build_structural_ensemble(g, pr, structures=[STAG, FULL, PART, RAMP],
                                                 n_phys_per=75, n_conc=90, seed=SEED,
                                                 structure_weights=RAMP_WEIGHTS)
        _ENS["all_wall_ramp_large"] = build_structural_ensemble(
            g, pr, structures=[dict(s, wall_span=WALL_UNCERTAINTY_SPAN) for s in (STAG, FULL, PART, RAMP)],
            n_phys_per=225, n_conc=270, seed=SEED, structure_weights=RAMP_WEIGHTS)
    return _ENS


def _fresh(base):
    e = copy(base)
    e.log_w = np.zeros_like(base.log_w)
    e.observations = []
    return e


def _lg(x: float) -> float:
    return math.log(max(float(x), bm.QOI_FLOOR))


def run_truth(args):
    k, scenario = args
    tests, obs, tq = truth_for(k, scenario)
    sched = list(tests) + list(bm.EVALS)
    rows = []
    for setting in SETTING_KEYS:
        base = ensembles()[SETTING_ENS[setting]]
        e = _fresh(base)
        d = update(e, obs, bm.SIGMA, adaptive_sigma=SETTING_ADAPTIVE[setting])
        w = e.weights()
        p = e.predict(sched)[:, :, -1]
        q05, q50, q95 = [float(v) for v in weighted_quantiles(p, w, (0.05, 0.5, 0.95))]
        rows.append(dict(
            truth=k, scenario=scenario, setting=setting,
            truth_qoi_ug_L=float(tq),
            q05_ug_L=q05, q50_ug_L=q50, q95_ug_L=q95,
            covered90=bool(q05 <= tq <= q95),
            width90_log=float(_lg(q95) - _lg(q05)),
            sigma_used=float(d.sigma_used), mismatch=bool(d.mismatch),
        ))
    return rows


def _build_frames(df: pd.DataFrame):
    df = df.copy()
    piv = df.pivot(index=["scenario", "truth"], columns="setting", values="q50_ug_L")
    piv = piv[list(SETTING_KEYS)]
    idx = piv.index
    truth = df.drop_duplicates(["scenario", "truth"]).set_index(["scenario", "truth"])["truth_qoi_ug_L"].reindex(idx)
    off = piv["all_off"]
    low = piv.min(axis=1)
    high = piv.max(axis=1)
    band = pd.DataFrame({
        "truth_qoi_ug_L": truth,
        "all_off_q50": off,
        "low_q50": low,
        "high_q50": high,
        "low_ratio": low / off,
        "high_ratio": high / off,
        "band_covered": (low <= truth) & (truth <= high),
    }, index=idx)
    off_cov = df[df.setting == "all_off"].set_index(["scenario", "truth"])["covered90"].reindex(idx)
    all_cov = df[df.setting == "all_five_on"].set_index(["scenario", "truth"])["covered90"].reindex(idx)
    band["covered90_all_off"] = off_cov
    band["covered90_all_five_on"] = all_cov
    return df, piv.reset_index(), band.reset_index()


def _summary_tables(df: pd.DataFrame, piv: pd.DataFrame, band: pd.DataFrame):
    rows = []
    for sc in SCENARIO_ORDER:
        b = band[band.scenario == sc]
        p = piv[piv.scenario == sc].set_index("truth")[list(SETTING_KEYS)]
        rows.append(dict(
            scenario=sc, label=CASE_LABEL[sc], n=len(b),
            all_off_q50_median=float(b.all_off_q50.median()),
            low_q50_median=float(b.low_q50.median()),
            high_q50_median=float(b.high_q50.median()),
            low_ratio_median=float(b.low_ratio.median()),
            high_ratio_median=float(b.high_ratio.median()),
            low_ratio_min=float(b.low_ratio.min()),
            high_ratio_max=float(b.high_ratio.max()),
            band_covered=float(b.band_covered.mean()),
            band_n=int(b.band_covered.sum()),
            covered90_all_off=float(b.covered90_all_off.mean()),
            covered90_all_off_n=int(b.covered90_all_off.sum()),
            covered90_all_five_on=float(b.covered90_all_five_on.mean()),
            covered90_all_five_on_n=int(b.covered90_all_five_on.sum()),
            min_setting_counts=p.idxmin(axis=1).value_counts().to_dict(),
            max_setting_counts=p.idxmax(axis=1).value_counts().to_dict(),
        ))
    b = band
    overall = dict(
        scenario="all_cases", label="All seven cases", n=len(b),
        all_off_q50_median=float(b.all_off_q50.median()),
        low_q50_median=float(b.low_q50.median()),
        high_q50_median=float(b.high_q50.median()),
        low_ratio_median=float(b.low_ratio.median()),
        high_ratio_median=float(b.high_ratio.median()),
        low_ratio_min=float(b.low_ratio.min()),
        high_ratio_max=float(b.high_ratio.max()),
        band_covered=float(b.band_covered.mean()),
        band_n=int(b.band_covered.sum()),
        covered90_all_off=float(b.covered90_all_off.mean()),
        covered90_all_off_n=int(b.covered90_all_off.sum()),
        covered90_all_five_on=float(b.covered90_all_five_on.mean()),
        covered90_all_five_on_n=int(b.covered90_all_five_on.sum()),
    )
    setting_medians = []
    for sc in SCENARIO_ORDER:
        p = piv[piv.scenario == sc].set_index("truth")[list(SETTING_KEYS)]
        setting_medians.append(dict(scenario=sc, label=CASE_LABEL[sc],
                                    **{k: float(p[k].median()) for k in SETTING_KEYS}))
    # Min/max setting counts, summed over all cases.
    min_counts, max_counts = {}, {}
    for sc in SCENARIO_ORDER:
        p = piv[piv.scenario == sc].set_index("truth")[list(SETTING_KEYS)]
        for k, v in p.idxmin(axis=1).value_counts().items():
            min_counts[k] = min_counts.get(k, 0) + int(v)
        for k, v in p.idxmax(axis=1).value_counts().items():
            max_counts[k] = max_counts.get(k, 0) + int(v)
    return rows, overall, setting_medians, min_counts, max_counts


def _fmt(v: float, n: int = 3) -> str:
    if abs(v) >= 1e4 or (abs(v) < 1e-2 and v != 0):
        return f"{v:.2e}"
    return f"{v:.{n}g}"


def _write_report(df: pd.DataFrame, piv: pd.DataFrame, band: pd.DataFrame, rows, overall, setting_medians,
                  min_counts, max_counts, runtime_s: float, rows_path: Path, json_path: Path):
    L = [
        "# Sensitivity band: the model settings as a set of estimates",
        "",
        f"Generated by `scripts/sensitivity_band_study.py` (seed {SEED}, {N_TRUTHS} simulated truths per case, "
        f"runtime {runtime_s:.0f} s). **All truths and observations are simulated [SYN].** "
        "Same 7 L19 cases, six tests, noise stream, detection limit and day-57 72-h target as "
        "`results/mismatch_coverage.md` and `results/summary_matrix.json`.",
        "",
        "## What the band is",
        "",
        "For each truth, every setting gives a **middle answer** (the 50th percentile, q50, of its simulated "
        "forecast). The **band** is the lowest and highest middle answer across the settings. It is a spread "
        "of model settings, **not a probability interval** and not a confidence statement. All-off is one of "
        "the settings, so the band always contains the all-off middle answer.",
        "",
        "For each truth, the ratios are `low / q50(all off)` and `high / q50(all off)`. A ratio of 0.70x "
        "means the answer could be 30% lower than the all-off answer; 1.25x means 25% higher. The tables "
        "below print the median across the 100 truths of each case, with the actual middle answers in ug/L.",
        "",
        "## Settings in the band",
        "",
        "| Setting | Key | What it is |",
        "|---|---|---|",
    ]
    for k in SETTING_KEYS:
        L.append(f"| {SETTING_LABEL[k]} | `{k}` | {SETTING_NOTE[k]} |")
    L += [
        "",
        "`sealed` and `batch` are not switches in the app. They are single-structure engine alternatives "
        "computed here as model assumptions a user can consider. The app's five switches are `wall`, "
        "`noise`, `large_ensemble`, `flowing_use` and `ramp`; `all_five_on` has all five on (the ramp "
        "option replaces the flowing-use structure in the mixture, as in the app).",
        "",
        "## Band by case",
        "",
        "Medians across the 100 truths in each case. `All five changes` is the case where all five physics "
        "or noise changes are present, not a setting. `All seven cases` pools all 700 truths.",
        "",
        "| Case | All-off middle (ug/L) | Band low (ug/L) | Band high (ug/L) | Could be this much lower | Could be this much higher | Band covers truth | 90% interval covers truth (all off) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        L.append(
            f"| {r['label']} | {_fmt(r['all_off_q50_median'])} | {_fmt(r['low_q50_median'])} | "
            f"{_fmt(r['high_q50_median'])} | {r['low_ratio_median']:.2f}x | {r['high_ratio_median']:.2f}x | "
            f"{r['band_n']}/{r['n']} ({r['band_covered']:.2f}) | {r['covered90_all_off_n']}/{r['n']} "
            f"({r['covered90_all_off']:.2f}) |")
    L.append(
        f"| **{overall['label']}** | **{_fmt(overall['all_off_q50_median'])}** | "
        f"**{_fmt(overall['low_q50_median'])}** | **{_fmt(overall['high_q50_median'])}** | "
        f"**{overall['low_ratio_median']:.2f}x** | **{overall['high_ratio_median']:.2f}x** | "
        f"**{overall['band_n']}/{overall['n']} ({overall['band_covered']:.2f})** | "
        f"**{overall['covered90_all_off_n']}/{overall['n']} ({overall['covered90_all_off']:.2f})** |")
    clean = next(r for r in rows if r["scenario"] == "well_specified")
    L += [
        "",
        f"For example, in the clean control the median band is {clean['low_ratio_median']:.2f}x to "
        f"{clean['high_ratio_median']:.2f}x the all-off middle answer: about "
        f"{abs(clean['low_ratio_median'] - 1) * 100:.0f}% lower to {abs(clean['high_ratio_median'] - 1) * 100:.0f}% "
        "higher. The band ratios above are medians of the per-truth ratios. The widest single-truth ratios "
        f"in the study are {overall['low_ratio_min']:.3g}x on the low side and {overall['high_ratio_max']:.3g}x "
        "on the high side; the median lines are the representative band.",
        "",
        "## Coverage comparison",
        "",
        "`Band holds truth` means the truth is between the lowest and highest middle answer across the "
        "settings for that truth. `90% interval` is the current default all-off 90% forecast interval; "
        "the all-five-on 90% interval is shown for reference. A larger band is not a calibrated interval: "
        "it is a range of model estimates.",
        "",
        "| Case | Band holds truth | 90% interval holds truth (all off) | Difference (band - interval) | 90% interval holds truth (all five on) |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        L.append(
            f"| {r['label']} | {r['band_n']}/{r['n']} ({r['band_covered']:.2f}) | "
            f"{r['covered90_all_off_n']}/{r['n']} ({r['covered90_all_off']:.2f}) | "
            f"{r['band_covered'] - r['covered90_all_off']:+.2f} | "
            f"{r['covered90_all_five_on_n']}/{r['n']} ({r['covered90_all_five_on']:.2f}) |")
    L.append(
        f"| **{overall['label']}** | **{overall['band_n']}/{overall['n']} ({overall['band_covered']:.2f})** | "
        f"**{overall['covered90_all_off_n']}/{overall['n']} ({overall['covered90_all_off']:.2f})** | "
        f"**{overall['band_covered'] - overall['covered90_all_off']:+.2f}** | "
        f"**{overall['covered90_all_five_on_n']}/{overall['n']} ({overall['covered90_all_five_on']:.2f})** |")
    better_cases = [r["label"] for r in rows if r["band_covered"] > r["covered90_all_off"]]
    worse_cases = [r["label"] for r in rows if r["band_covered"] < r["covered90_all_off"]]
    equal_cases = [r["label"] for r in rows if r["band_covered"] == r["covered90_all_off"]]
    better_five = [r["label"] for r in rows if r["band_covered"] > r["covered90_all_five_on"]]
    worse_five = [r["label"] for r in rows if r["band_covered"] < r["covered90_all_five_on"]]
    equal_five = [r["label"] for r in rows if r["band_covered"] == r["covered90_all_five_on"]]
    guide_ok = bool(overall["band_covered"] > overall["covered90_all_off"]
                    and overall["band_covered"] > overall["covered90_all_five_on"])
    d_off = (overall["band_covered"] - overall["covered90_all_off"]) * 100
    d_five = (overall["band_covered"] - overall["covered90_all_five_on"]) * 100
    if guide_ok:
        verdict = ("**Bottom line:** The band holds the truth more often than the current 90% interval in this "
                   "study. If the project keeps that comparison, add one guide row: run every switch you can "
                   "justify, then report the low and high middle answer as an honest range, not just the middle "
                   "one; the band is a spread of settings, not a probability.")
        guide_sentence = ("Because the band holds the truth more often than the current 90% interval here, one guide "
                          "row would be supported. No guide file is edited by this script.")
    else:
        verdict = (f"**Bottom line:** The band does **not** hold the truth more often than the current 90% "
                   f"interval. It holds {overall['band_covered']*100:.1f}% ({overall['band_n']}/{overall['n']}), "
                   f"against {overall['covered90_all_off']*100:.1f}% ({overall['covered90_all_off_n']}/"
                   f"{overall['n']}) for the default all-off 90% interval and {overall['covered90_all_five_on']*100:.1f}% "
                   f"({overall['covered90_all_five_on_n']}/{overall['n']}) for the all-five-on 90% interval. "
                   f"It loses by {abs(d_off):.1f} percentage points to the default interval and {abs(d_five):.1f} "
                   "points to the all-five-on interval.")
        guide_sentence = ("Because the band does not hold truth more often than the current 90% interval, **no guide "
                          "row was added**. The guide is unchanged.")
    L += [
        "",
        "### What the comparison says",
        "",
        verdict,
        "",
        f"- Against the default all-off 90% interval: band wins in {len(better_cases)} of 7 cases"
        + (": " + ", ".join(better_cases) + "." if better_cases else ".")
        + f" Band loses in {len(worse_cases)} of 7 cases"
        + (": " + ", ".join(worse_cases) + "." if worse_cases else ".")
        + f" Band ties in {len(equal_cases)} of 7 cases.",
        f"- Against the all-five-on 90% interval: band wins in {len(better_five)} of 7 cases"
        + (": " + ", ".join(better_five) + "." if better_five else ".")
        + f" Band loses in {len(worse_five)} of 7 cases"
        + (": " + ", ".join(worse_five) + "." if worse_five else ".")
        + f" Band ties in {len(equal_five)} of 7 cases.",
        f"- {guide_sentence}",
        "",
        "The band is much narrower than the 90% interval: its median width is only a few percent of the all-off "
        "middle answer. That is why it misses truth more often. A user should report the low and high middle "
        "answer only as a spread of settings, never as a probability, a guarantee or a replacement for the 90% "
        "interval.",
        "",
        "## Median middle answer by case and setting (ug/L)",
        "",
        "Each cell is the median q50 across the 100 truths in the case. This shows which settings move the "
        "middle answer. The settings are defined above.",
        "",
        "| Case | " + " | ".join(SETTING_LABEL[k] for k in SETTING_KEYS) + " |",
        "|---|" + "---:|" * len(SETTING_KEYS),
    ]
    for r in setting_medians:
        L.append(f"| {r['label']} | " + " | ".join(_fmt(r[k]) for k in SETTING_KEYS) + " |")
    L += [
        "",
        "Lowest/highest setting counts across all 700 truths:",
        "",
        "- Most often the lowest middle answer: " +
        ", ".join(f"{SETTING_LABEL.get(k, k)} ({v})" for k, v in sorted(min_counts.items(), key=lambda kv: (-kv[1], kv[0]))) + ".",
        "- Most often the highest middle answer: " +
        ", ".join(f"{SETTING_LABEL.get(k, k)} ({v})" for k, v in sorted(max_counts.items(), key=lambda kv: (-kv[1], kv[0]))) + ".",
        "",
        "## Limits",
        "",
        "- All truths, observations and forecasts are simulated [SYN]. No field or lab validation is added here.",
        "- The band is a spread of the chosen settings, not a sampling distribution or a probability. It can be "
        "wide or narrow depending on which settings are included; it is not a 90% (or any other) interval.",
        "- `sealed` and `batch` are engine structural alternatives, not app switches. A user cannot tick them "
        "in the app today. The all-five-on setting uses the five app switches and does not include those two "
        "model structures.",
        "- The band uses the same 100 truths per case and the same six-test schedule as the L19 studies; "
        "it does not cover every possible wrong-physics pattern or every field condition.",
        "- No default was changed, no 90% interval was changed and no correction factor was added.",
        "",
        "## Sources and files",
        "",
        "- `scripts/sensitivity_band_study.py`",
        "- `results/sensitivity_band_study_rows.csv` (one row per truth and setting)",
        "- `results/sensitivity_band_study.json` (aggregates and per-truth band values)",
        "- `results/summary_matrix_rows.csv` and `results/flow_ramp_study_rows.csv` (existing comparator runs)",
        "",
    ]
    (OUT / f"{STEM}.md").write_text("\n".join(L) + "\n")
    payload = dict(
        seed=SEED, n_truths=N_TRUTHS, scenarios={k: SCENARIOS[k] for k in SCENARIO_ORDER},
        settings=[dict(key=k, label=SETTING_LABEL[k], ensemble=SETTING_ENS[k], adaptive_sigma=SETTING_ADAPTIVE[k],
                       note=SETTING_NOTE[k]) for k in SETTING_KEYS],
        note="All truths and observations are simulated [SYN]. Band = lowest and highest q50 across all listed "
             "settings for each truth. Spread of settings, not a probability. No default or interval changed.",
        runtime_s=runtime_s,
        band_by_case=rows, overall=overall, guide_row_condition_met=guide_ok,
        setting_medians_ug_L=setting_medians,
        min_setting_counts=min_counts, max_setting_counts=max_counts,
        per_truth_band=band.to_dict(orient="records"),
    )
    (OUT / f"{STEM}.json").write_text(json.dumps(payload, indent=1, default=float) + "\n")
    return payload


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rows_path = OUT / f"{STEM}_rows.csv"
    json_path = OUT / f"{STEM}.json"
    t0 = time.time()
    if "--reuse" in argv and rows_path.exists():
        df = pd.read_csv(rows_path)
        prev = json.loads(json_path.read_text()) if json_path.exists() else {}
        rt = float(prev.get("runtime_s", 0.0))
        print(f"reused {len(df)} rows from {rows_path}", flush=True)
    else:
        jobs = [(k, sc) for sc in SCENARIO_ORDER for k in range(N_TRUTHS)]
        rows = []
        with ProcessPoolExecutor(max_workers=2) as ex:
            for done, rr in enumerate(ex.map(run_truth, jobs, chunksize=4), 1):
                rows.extend(rr)
                if done % 50 == 0 or done == len(jobs):
                    print(f"progress {done}/{len(jobs)} ({time.time() - t0:.0f} s)", flush=True)
        df = pd.DataFrame(rows)
        rt = time.time() - t0
        OUT.mkdir(exist_ok=True)
        df.to_csv(rows_path, index=False)
    df, piv, band = _build_frames(df)
    rows, overall, setting_medians, min_counts, max_counts = _summary_tables(df, piv, band)
    payload = _write_report(df, piv, band, rows, overall, setting_medians, min_counts, max_counts, rt,
                           rows_path, json_path)
    print(pd.DataFrame(rows)[["label", "all_off_q50_median", "low_q50_median", "high_q50_median",
                              "low_ratio_median", "high_ratio_median", "band_covered",
                              "covered90_all_off", "covered90_all_five_on"]].round(3).to_string(index=False))
    print("overall", {k: overall[k] for k in ("band_covered", "covered90_all_off", "covered90_all_five_on",
                                               "low_ratio_median", "high_ratio_median")})
    print(f"rows={len(df)} runtime_s={rt:.1f} wrote {OUT / (STEM + '.md')}")
    return df, payload


if __name__ == "__main__":
    main()
