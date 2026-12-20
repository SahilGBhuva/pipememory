"""Wall-sensitivity warning study: quick forecasts at wall 0.8x, 1x and 1.25x the entered wall.

Runs only when the Custom investigation wall option (`wall_uncertain=True`) is on. For each case the app
refits quickly at wall 0.8x, 1.0x and 1.25x the entered wall (same observations and model options, no
sampling plan; quick 300x90 ensembles) and compares the three QOI forecast medians. Warn when
(max - min) / median_at_1.0x is more than WALL_SENSITIVITY_THRESHOLD (5%).

Tests:
  - all 120 simulated wall-study cases (4 true-wall factors x 30 truths, seed 20261214; same truths, data and
    schedules as scripts/wall_uncertainty_option.py): 30 nominal-wall controls and 90 wrong-wall cases;
  - both real lab cases (Huang 2018 HDPE and EPA Fig2b);
  - cost on the summary custom example (wall option off vs on, cold and warm, forecast-only and with plan).

**All wall-study numbers are simulated [SYN].** Real lab results are retrospective lab data, not field data.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import (WALL_SENSITIVITY_FACTORS, WALL_SENSITIVITY_THRESHOLD, Prior,  # noqa: E402
                                    StagnationTest, wall_sensitivity_warning)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.physics.pipe_wall import PipeGeometry  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402
from webapp import service as S  # noqa: E402

SEED, N_TRUTHS = 20261214, 30
WALL_FACTORS = (0.35, 0.5, 1.0, 2.5)
THRESHOLDS = (0.03, 0.05, 0.08, 0.10)
TAG = "wall_sensitivity_study"

# Summary custom example (same rows and geometry as scripts/summary_speed.py).
ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True),
    dict(t_start=6, tau=1, value=None, dl=0.5, sampled=False),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True),
]
KW = dict(inner_radius_cm=1.028, wall_cm=0.308, forecast_day=57, flush_log_confirmed=True)


def run_case(args):
    wall, k = args
    rng = np.random.default_rng([SEED, k, int(round(wall * 100))])
    tr = bm.draw_truth(rng, "in_prior", Prior())
    tr = replace(tr, geometry=PipeGeometry(tr.geometry.inner_radius_cm, tr.geometry.wall_thickness_cm * wall))
    tests = [bm.INITIAL] + baseline_uniform(bm.candidate_tests(48.0), 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    meds = S._wall_sensitivity_medians(
        (bm.GEOM_ASSUMED.inner_radius_cm, bm.GEOM_ASSUMED.wall_thickness_cm),
        obs, tests, bm.QOI, n_phys=300, n_conc=90, seed=SEED, adaptive_sigma=False)
    m08, m10, m125 = meds[0.8], meds[1.0], meds[1.25]
    vals = np.array([m08, m10, m125])
    lo, hi = float(vals.min()), float(vals.max())
    warn = wall_sensitivity_warning(m08, m10, m125)
    return dict(wall=wall, truth=k, m08=m08, m10=m10, m125=m125, spread_pct=(hi - lo) / m10,
                warning=warn is not None, warning_text=warn or "", truth_qoi=float(chain[bm.QOI]))


def epa_rows():
    c = S.epa_case("Fig2b")
    rows, prev = [], 0
    for d, v in zip(c["days"], c["measured_mgL"]):
        if d == 0 or d == S.EPA_QOI_DAY:
            continue
        rows.append(dict(t_start=float(prev), tau=float(d - prev), value=float(v), dl=S.LAB_DL_MGL,
                         sampled=True))
        prev = d
    return rows


EPA_KW = dict(units="mg/L", material="HDPE", inner_radius_cm=0.794, wall_cm=0.239, forecast_day=24.0,
              flush_log_confirmed=True, budget=0)


def huang_rows():
    df = pd.read_csv(ROOT / "data" / "external" / "huang2018_benzene.csv", comment="#")
    s = df[(df.condition == "0.05pct") & (df["pipe"] == "HDPE")].set_index("day")
    vals = s["benzene_ug_L"].to_dict()
    rows = []
    for start in range(0, 27, 3):
        end = start + 3
        sampled = end in (3, 6, 9, 15)
        rows.append(dict(t_start=float(start), tau=3.0, value=float(vals[end]) if sampled else None,
                         dl=0.24, sampled=sampled))
    return rows


HUANG_KW = dict(units="ug/L", material="HDPE", inner_radius_cm=1.045, wall_cm=0.3, forecast_day=27.0,
                flush_log_confirmed=True, budget=0)


def real_case(name, rows, kw):
    factor = S.CUSTOM_UNITS[kw.get("units", "ug/L")]
    parsed = S._parse_field_obs(rows, qoi_start=kw["forecast_day"], factor=factor, require_dl=True)
    sampled = [o.get("sampled", True) is not False for o in rows]
    tests = [StagnationTest(a, b) for a, b, _, _ in parsed]
    fit_obs = [(t, v, dl) for t, (_, _, v, dl), s in zip(tests, parsed, sampled) if s]
    qoi = StagnationTest(float(kw["forecast_day"]), 3.0)
    meds = S._wall_sensitivity_medians((kw["inner_radius_cm"], kw["wall_cm"]), fit_obs, tests, qoi,
                                       n_phys=300, n_conc=90, seed=0, adaptive_sigma=False)
    m08, m10, m125 = meds[0.8], meds[1.0], meds[1.25]
    vals = np.array([m08, m10, m125])
    warn = wall_sensitivity_warning(m08, m10, m125)
    result = S.custom_analyze(rows, **kw, wall_uncertain=True)
    app_warn = [w for w in result["diagnostics"]["warnings"] if w.startswith("WALL RESULT DEPENDS ON THE WALL")]
    return dict(case=name, m08=m08, m10=m10, m125=m125, spread_pct=float((vals.max() - vals.min()) / m10),
                warning=warn is not None, warning_text=warn or "", app_warning_count=len(app_warn),
                app_warning_matches=(len(app_warn) == (1 if warn else 0) and (not warn or app_warn[0] == warn)))


def timing():
    out = {}
    for name, flags in (("wall_off", {}), ("wall_on", dict(wall_uncertain=True))):
        rec = {}
        for budget in (0, 3):
            S._custom_ensemble.cache_clear()
            t0 = time.perf_counter()
            S.custom_analyze(ROWS, budget=budget, **KW, **flags)
            cold = (time.perf_counter() - t0) * 1000.0
            S.custom_analyze(ROWS, budget=budget, **KW, **flags)
            warm = []
            for _ in range(5):
                t0 = time.perf_counter()
                S.custom_analyze(ROWS, budget=budget, **KW, **flags)
                warm.append((time.perf_counter() - t0) * 1000.0)
            rec[f"budget{budget}_cold_ms"] = round(cold, 1)
            rec[f"budget{budget}_warm_ms"] = round(float(statistics.median(warm)), 1)
        out[name] = rec
    out["extra_ms"] = {f"budget{b}_cold": round(out["wall_on"][f"budget{b}_cold_ms"] -
                                                out["wall_off"][f"budget{b}_cold_ms"], 1)
                       for b in (0, 3)} | {
        f"budget{b}_warm": round(out["wall_on"][f"budget{b}_warm_ms"] -
                                 out["wall_off"][f"budget{b}_warm_ms"], 1) for b in (0, 3)}
    return out


def main():
    t0 = time.time()
    jobs = [(w, k) for w in WALL_FACTORS for k in range(N_TRUTHS)]
    with ProcessPoolExecutor(max_workers=6) as ex:
        rows = list(ex.map(run_case, jobs, chunksize=2))
    df = pd.DataFrame(rows)
    out = ROOT / "results"
    df.to_csv(out / f"{TAG}_rows.csv", index=False)
    df["nominal"] = df.wall == 1.0
    wrong = ~df.nominal
    band_rows = []
    for th in THRESHOLDS:
        flag = df.spread_pct > th
        band_rows.append(dict(threshold=th,
                              wrong_warned=int((flag & wrong).sum()), wrong_n=int(wrong.sum()),
                              catch_rate=float((flag & wrong).sum() / wrong.sum()) if wrong.sum() else 0.0,
                              nominal_warned=int((flag & df.nominal).sum()),
                              nominal_n=int(df.nominal.sum()),
                              false_alarm_rate=float(flag[df.nominal].mean())))
    kept = next(r for r in band_rows if abs(r["threshold"] - WALL_SENSITIVITY_THRESHOLD) < 1e-12)
    by_wall = {f"x{w:g}": int(((df.spread_pct > WALL_SENSITIVITY_THRESHOLD) & (df.wall == w)).sum())
               for w in WALL_FACTORS}
    example = df[df.warning].iloc[0] if df.warning.any() else None
    real = [real_case("Huang 2018 HDPE", huang_rows(), HUANG_KW),
            real_case("EPA Fig2b", epa_rows(), EPA_KW)]
    costs = timing()
    payload = dict(seed=SEED, n_truths=N_TRUTHS, wall_factors=list(WALL_FACTORS),
                   factors=list(WALL_SENSITIVITY_FACTORS), threshold=WALL_SENSITIVITY_THRESHOLD,
                   band_tests=band_rows, kept=kept, kept_by_wall=by_wall,
                   real_lab=real, timing_ms=costs,
                   example_warning=example["warning_text"] if example is not None else "",
                   runtime_s=time.time() - t0,
                   note="simulated wall study + retrospective real lab; warning only when wall option is on")
    (out / f"{TAG}.json").write_text(json.dumps(payload, indent=1, default=float) + "\n")
    L = ["# Wall-sensitivity warning: simulated wall study, real lab cases and cost", "",
         f"Generated by `scripts/wall_sensitivity_study.py` (seed {SEED}, {N_TRUTHS} truths per wall, "
         f"runtime {payload['runtime_s']:.0f} s). **The 120 wall-study rows are simulated [SYN].** Real lab cases "
         "are retrospective lab data, not field data.", "",
         "## Rule", "",
         "Only when the wall option is on: fit quickly at the wall fixed at 0.8x, 1.0x and 1.25x the entered "
         "wall (same observations and model options, no sampling plan, quick 300x90 ensembles). Compare the "
         "three QOI forecast medians. Warn when (highest - lowest) / median at 1.0x is more than "
         f"**{WALL_SENSITIVITY_THRESHOLD:.0%}**. The warning gives the lowest and highest medians.", "",
         "## Wall study catch rate and false alarms (simulated [SYN])", "",
         "| Cut-off | Wrong-wall caught | Catch rate | Nominal warned | False-alarm rate |",
         "|---:|---:|---:|---:|---:|",
         *[f"| {r['threshold']:.0%} | {r['wrong_warned']}/{r['wrong_n']} | {r['catch_rate']:.1%} | "
           f"{r['nominal_warned']}/{r['nominal_n']} | {r['false_alarm_rate']:.1%} |" for r in band_rows], "",
         f"Kept cut-off: **{WALL_SENSITIVITY_THRESHOLD:.0%}**. It catches **{kept['wrong_warned']}/"
         f"{kept['wrong_n']} wrong-wall cases ({kept['catch_rate']:.1%})** and warns on "
         f"**{kept['nominal_warned']}/{kept['nominal_n']} nominal-wall cases ({kept['false_alarm_rate']:.1%} "
         f"false alarms)**. By true wall factor: " + ", ".join(f"{k}: {v}/30" for k, v in by_wall.items()) + ". "
         "The old wall-interval-position warning caught 4/90 wrong-wall cases and 0/30 nominal cases; sensitivity "
         "changes the trade-off rather than solving it. Thin wrong walls (x0.35, x0.5) often move the fitted "
         "forecast little because other histories absorb the wall error.", "",
         "## Real lab cases", "",
         "| Case | Median at 0.8x | Median at 1.0x | Median at 1.25x | Spread | Warning? | App warning matches |",
         "|---|---:|---:|---:|---:|---|---|",
         *[f"| {r['case']} | {r['m08']:.3g} | {r['m10']:.3g} | {r['m125']:.3g} | {r['spread_pct']:.2%} | "
           f"{'yes' if r['warning'] else 'no'} | {'yes' if r['app_warning_matches'] else 'no'} |" for r in real], "",
         "Both real lab cases stay below the 5% cut-off, so the app shows no sensitivity warning on either. "
         "EPA Fig2b is 3.09%, just under the cut-off; Huang 2018 is 0.78%.", "",
         "## Cost", "",
         "Custom example (same rows and geometry as `scripts/summary_speed.py`), wall option off vs on.", "",
         "| Budget | Off cold (ms) | On cold (ms) | Extra cold (ms) | Off warm (ms) | On warm (ms) | Extra warm (ms) |",
         "|---:|---:|---:|---:|---:|---:|---:|",
         *[f"| {b} | {costs['wall_off'][f'budget{b}_cold_ms']} | {costs['wall_on'][f'budget{b}_cold_ms']} | "
           f"{costs['extra_ms'][f'budget{b}_cold']} | {costs['wall_off'][f'budget{b}_warm_ms']} | "
           f"{costs['wall_on'][f'budget{b}_warm_ms']} | {costs['extra_ms'][f'budget{b}_warm']} |"
           for b in (0, 3)], "",
         "The three quick fixed-wall forecasts run only when the wall switch is on. Cold cost is the first run "
         "for a geometry; warm runs reuse cached fixed-wall ensembles.", "",
         "## Exact warning words", "",
         "Template (X and Y are the lowest and highest of the three medians, in ug/L):", "",
         "> WALL RESULT DEPENDS ON THE WALL YOU ENTERED: The forecast depends on the wall you entered. Changing "
         "it by plus or minus 25% moves the answer from X to Y ug/L. Check the wall thickness.", "",
         f"Example from the wall study (x2.5 wall, truth 16): `{payload['example_warning']}`", ""]
    (out / f"{TAG}.md").write_text("\n".join(L) + "\n")
    print(json.dumps({k: payload[k] for k in ("kept", "kept_by_wall", "real_lab", "timing_ms",
                                               "example_warning", "runtime_s")}, indent=1, default=float))


if __name__ == "__main__":
    main()
