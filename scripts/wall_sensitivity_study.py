"""Wall-check study: quick forecasts at wall 0.8x, 1x and 1.25x the entered wall.

Runs only when the Custom investigation wall option (`wall_uncertain=True`) is on. For each case the app
refits quickly at wall 0.8x, 1.0x and 1.25x the entered wall (same observations and model options, no
sampling plan; quick 300x90 ensembles), reports the three QOI forecast medians and reports their spread
as (highest - lowest) / median_at_1.0x, as a percent. There is no cut-off, no warning and no banner.

Tests:
  - all 120 simulated wall-study cases (4 true-wall factors x 30 truths, seed 20261214; same truths, data and
    schedules as scripts/wall_uncertainty_option.py): nominal wall (1.0x), half wall (0.5x), third wall (0.35x)
    and 2.5x wall (2.5x);
  - both real lab cases (EPA Fig2b and Huang 2018 HDPE);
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

from src.inference.ensemble import (WALL_SENSITIVITY_FACTORS, Prior, StagnationTest,  # noqa: E402
                                    wall_check_result)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.physics.pipe_wall import PipeGeometry  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402
from webapp import service as S  # noqa: E402

SEED, N_TRUTHS = 20261214, 30
WALL_FACTORS = (1.0, 0.5, 0.35, 2.5)
WALL_LABELS = {1.0: "Nominal wall (1.0x)", 0.5: "Half wall (0.5x)", 0.35: "Third wall (0.35x)",
               2.5: "2.5 times wall (2.5x)"}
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
    wc = wall_check_result(m08, m10, m125)
    return dict(wall=wall, truth=k, m08=m08, m10=m10, m125=m125,
                spread_percent=wc["spread_percent"], line=wc["line"], truth_qoi=float(chain[bm.QOI]))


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
    wc = wall_check_result(m08, m10, m125)
    result = S.custom_analyze(rows, **kw, wall_uncertain=True)
    app_wc = result["diagnostics"].get("wall_check") or {}
    app_matches = (app_wc.get("status") == "done" and app_wc.get("line") == wc["line"]
                   and abs(float(app_wc.get("spread_percent", -1)) - wc["spread_percent"]) < 1e-9)
    return dict(case=name, m08=m08, m10=m10, m125=m125, spread_percent=wc["spread_percent"],
                line=wc["line"], app_matches=app_matches)


def timing():
    out = {}
    for name, flags in (("wall_off", {}), ("wall_on", dict(wall_uncertain=True))):
        rec = {}
        for budget in (0, 3):
            S._custom_ensemble.cache_clear()
            S.clear_wall_check_cache()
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
    spread_by_wall = []
    for wall in WALL_FACTORS:
        s = df[df.wall == wall]["spread_percent"]
        spread_by_wall.append(dict(wall=wall, label=WALL_LABELS[wall], n=int(len(s)),
                                   median_spread_percent=float(s.median()),
                                   min_spread_percent=float(s.min()),
                                   max_spread_percent=float(s.max())))
    real = [real_case("EPA Fig2b", epa_rows(), EPA_KW),
            real_case("Huang 2018 HDPE", huang_rows(), HUANG_KW)]
    ex_row = df[(df.wall == 2.5) & (df.truth == 16)]
    example_line = ex_row.iloc[0]["line"] if len(ex_row) else df.iloc[int(df["spread_percent"].idxmax())]["line"]
    costs = timing()
    payload = dict(seed=SEED, n_truths=N_TRUTHS, wall_factors=list(WALL_FACTORS),
                   factors=list(WALL_SENSITIVITY_FACTORS), spread_by_wall=spread_by_wall,
                   real_lab=real, timing_ms=costs, example_line=example_line,
                   runtime_s=time.time() - t0,
                   note="simulated wall study + retrospective real lab; informational wall check only when "
                        "wall option is on; no threshold and no warning")
    (out / f"{TAG}.json").write_text(json.dumps(payload, indent=1, default=float) + "\n")
    L = ["# Wall check: simulated wall study, real lab cases and cost", "",
         f"Generated by `scripts/wall_sensitivity_study.py` (seed {SEED}, {N_TRUTHS} truths per wall, "
         f"runtime {payload['runtime_s']:.0f} s). **The 120 wall-study rows are simulated [SYN].** Real lab cases "
         "are retrospective lab data, not field data.", "",
         "## Rule", "",
         "Only when the wall option is on: fit quickly at the wall fixed at 0.8x, 1.0x and 1.25x the entered "
         "wall (same observations and model options, no sampling plan, quick 300x90 ensembles). Report the "
         "three QOI forecast medians and their spread, `(highest - lowest) / median at 1.0x`, as a percent. "
         "There is no cut-off, no warning and no banner. Step 3 Diagnostics shows one line and the export "
         "shows one field with the three answers and the spread; if the check is slow, Diagnostics first "
         "shows a short `checking` note and then fills in the line.", "",
         "## Spread by case", "",
         "Wall study (simulated [SYN], 30 truths per true wall):", "",
         "| True wall | n | Median spread | Spread range (min-max) |", "|---|---:|---:|---:|",
         *[f"| {r['label']} | {r['n']} | {r['median_spread_percent']:.2f}% | "
           f"{r['min_spread_percent']:.2f}%-{r['max_spread_percent']:.2f}% |" for r in spread_by_wall], "",
         "Real lab cases (retrospective lab data):", "",
         "| Case | Answer at 0.8x (ug/L) | As entered (ug/L) | 25% thicker (ug/L) | Spread | App line matches |",
         "|---|---:|---:|---:|---:|---|",
         *[f"| {r['case']} | {r['m08']:.3g} | {r['m10']:.3g} | {r['m125']:.3g} | "
           f"{r['spread_percent']:.2f}% | {'yes' if r['app_matches'] else 'no'} |" for r in real], "",
         "The spread is a plain number. It is not a pass/fail test and it does not say the wall is right or "
         "wrong.", "",
         "## Cost", "",
         "Custom example (same rows and geometry as `scripts/summary_speed.py`), wall option off vs on. "
         "The wall check runs only when the switch is on; the check result and fixed-wall ensembles are cached.",
         "",
         "| Budget | Off cold (ms) | On cold (ms) | Extra cold (ms) | Off warm (ms) | On warm (ms) | Extra warm (ms) |",
         "|---:|---:|---:|---:|---:|---:|---:|",
         *[f"| {b} | {costs['wall_off'][f'budget{b}_cold_ms']} | {costs['wall_on'][f'budget{b}_cold_ms']} | "
           f"{costs['extra_ms'][f'budget{b}_cold']} | {costs['wall_off'][f'budget{b}_warm_ms']} | "
           f"{costs['wall_on'][f'budget{b}_warm_ms']} | {costs['extra_ms'][f'budget{b}_warm']} |"
           for b in (0, 3)], "",
         "Cold cost is the first run for an input set; warm runs reuse the cached wall-check result and "
         "ensembles. The three quick fits use the 300x90 setting even when the larger ensemble is requested.",
         "", "## Exact line words", "",
         "Template (answers in ug/L):", "",
         "> WALL CHECK: with the wall 20% thinner the answer is X ug/L, as entered it is Y ug/L, 25% thicker "
         "it is Z ug/L. The spread is N% of the entered answer.", "",
         "The wall at 0.8x the entered value is 20% thinner; the wall at 1.25x is 25% thicker. X, Y and Z "
         "are the answers at 0.8x, 1.0x and 1.25x, and N is the spread as a percent of the entered answer.",
         "", f"Simulated example (2.5x wall, truth 16): `{example_line}`", "",
         *[f"{r['case']}: `{r['line']}`\n" for r in real]]
    (out / f"{TAG}.md").write_text("\n".join(L) + "\n")
    print(json.dumps({k: payload[k] for k in ("spread_by_wall", "real_lab", "timing_ms",
                                               "example_line", "runtime_s")}, indent=1, default=float))


if __name__ == "__main__":
    main()
