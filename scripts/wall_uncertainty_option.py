"""How well does the app's opt-in uncertain-wall option handle a wrong wall thickness? (L17 follow-up)

This is NOT the structural mixture study. results/continuous_wall_0.25-3.00.md measured a 7/8-structure
mixture (CONTINUOUS_WALL_STRUCTURES: the 7 default structures plus one member with a log-uniform wall).
This script measures the SINGLE-ENSEMBLE option that Custom investigation offers with "My wall thickness is
uncertain" (`custom_analyze(..., wall_uncertain=True)`):

  fixed_nominal : the app's default ensemble, one model structure (held exposure, outer-wall sink), wall at
                  the nominal value (x1.0), wall_factor_range=None
  uncertain_wall: the same ensemble with the wall drawn log-uniformly over the app's current clamp
                  0.8-1.25 x nominal (build_ensemble(..., wall_factor_range=WALL_UNCERTAINTY_SPAN));
                  the earlier run used 0.25-3.0 x nominal

Method follows scripts/continuous_wall.py: same hidden truths and data (seed 20261214, 30 truths per wall
factor; wall scaled to 0.35, 0.5 or 2.5 x the measured wall, outside the fixed members, plus 1.0 as a
control), the same initial 72-h test plus five evenly spaced 72-h tests over days 3-48, the same day-57 72-h
target and the same forecast metrics. Ensemble size: n_phys=300, n_conc=90 (the app's custom-mode setting;
the L17 study used 60 draws per structure member). **All truths SIMULATED.**

Reported per wall factor and ensemble: 90% forecast coverage, interval width, mean |log error| of the
forecast median, warning flags, effective sample size, and how well the posterior over wall thickness recovers
the true wall (90% wall interval, median wall factor, median absolute log error, wall coverage).
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import WALL_UNCERTAINTY_SPAN, Prior, build_ensemble, update, weighted_quantiles  # noqa: E402
from src.optimization.design import baseline_uniform  # noqa: E402
from src.physics.pipe_wall import PipeGeometry  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402

SEED, N_TRUTHS = 20261214, 30
WALL_FACTORS = (0.35, 0.5, 1.0, 2.5)  # relative to the measured wall; 1.0 is the control (nominal wall)
LO, HI = WALL_UNCERTAINTY_SPAN
N_PHYS, N_CONC = 300, 90  # the app's custom-mode ensemble size
TAG = f"{LO:.2f}-{HI:.2f}"
ENSEMBLES = (("fixed_nominal", None), ("uncertain_wall", WALL_UNCERTAINTY_SPAN))


def run(args):
    wall, k = args
    rng = np.random.default_rng([SEED, k, int(round(wall * 100))])
    prior = Prior()  # same prior as the app's Custom investigation (service.FIELD_PRIOR = Prior())
    tr = bm.draw_truth(rng, "in_prior", prior)
    tr = replace(tr, geometry=PipeGeometry(tr.geometry.inner_radius_cm,
                                           tr.geometry.wall_thickness_cm * wall))
    cands = bm.candidate_tests(48.0)
    tests = [bm.INITIAL] + baseline_uniform(cands, 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    rows = []
    for name, span in ENSEMBLES:
        ens = build_ensemble(bm.GEOM_ASSUMED, prior, n_phys=N_PHYS, n_conc=N_CONC, seed=SEED,
                             wall_factor_range=span)
        d = update(ens, obs, bm.SIGMA)
        m = bm._posterior_metrics(ens, tests, chain)
        w = ens.weights()
        wp = w.sum(axis=1)
        wp = wp / wp.sum()
        q05, q50, q95 = (float(x) for x in weighted_quantiles(ens.wall_factor, wp, (0.05, 0.5, 0.95)))
        rows.append(dict(truth=k, wall=wall, ensemble=name, regime="in_prior",
                         mismatch_flag=d.mismatch,
                         range_flag=any("edge of the" in ww for ww in d.warnings),
                         any_flag=bool(d.mismatch or any("edge of the" in ww for ww in d.warnings)),
                         ess=float(d.ess),
                         wall_q05=q05, wall_q50=q50, wall_q95=q95,
                         wall_covered90=bool(q05 - 1e-12 <= wall <= q95 + 1e-12),
                         wall_abs_err_log=float(abs(np.log(q50 / wall))),
                         **m))
    return rows


def main():
    t0 = time.time()
    jobs = [(w, k) for w in WALL_FACTORS for k in range(N_TRUTHS)]
    rows = []
    with ProcessPoolExecutor(max_workers=6) as ex:
        for r in ex.map(run, jobs, chunksize=2):
            rows.extend(r)
    df = pd.DataFrame(rows)
    out = ROOT / "results"
    df.to_csv(out / f"wall_uncertainty_option_{TAG}_rows.csv", index=False)
    agg = df.groupby(["wall", "ensemble"]).agg(
        n=("truth", "size"), coverage90=("covered90", "mean"), mean_width90_log=("width90_log", "mean"),
        mean_abs_err_log_qoi=("abs_err_log_qoi", "mean"), any_flag=("any_flag", "mean"),
        mismatch_flag=("mismatch_flag", "mean"), mean_ess=("ess", "mean")).reset_index()
    rec = df.groupby(["wall", "ensemble"]).agg(
        n=("truth", "size"), wall_covered90=("wall_covered90", "mean"),
        mean_wall_q05=("wall_q05", "mean"), median_wall_q50=("wall_q50", "median"),
        mean_wall_q95=("wall_q95", "mean"), mean_wall_abs_err_log=("wall_abs_err_log", "mean")).reset_index()
    rt = time.time() - t0
    (out / f"wall_uncertainty_option_{TAG}.json").write_text(json.dumps(
        dict(aggregate=agg.to_dict(orient="records"), wall_recovery=rec.to_dict(orient="records"),
             runtime_s=rt, seed=SEED, n_truths=N_TRUTHS, wall_factors=list(WALL_FACTORS),
             wall_span=[LO, HI], n_phys=N_PHYS, n_conc=N_CONC, note="single-ensemble app option; NOT the structural mixture"),
        indent=1, default=float))
    base = agg[agg.ensemble == "fixed_nominal"].set_index("wall")
    unc = agg[agg.ensemble == "uncertain_wall"].set_index("wall")
    L = ["# The app's uncertain-wall option: simulated coverage and wall-thickness recovery (L17 follow-up)", "",
         f"Generated by `scripts/wall_uncertainty_option.py` (seed {SEED}, {N_TRUTHS} truths per wall thickness, "
         f"runtime {rt:.0f} s). **All truths simulated [SYN].**", "",
         "## What this is and is not", "",
         "- **This is the single-ensemble option** offered in Custom investigation by the checkbox \"My wall "
         "thickness is uncertain\" (`custom_analyze(..., wall_uncertain=True)`): one model structure (held "
         "exposure, outer-wall sink) with the wall drawn log-uniformly from 0.8 to 1.25 times the entered wall "
         "(`build_ensemble(..., wall_factor_range=WALL_UNCERTAINTY_SPAN)`), compared with the same ensemble at the fixed "
         "nominal wall (the app default, option off).",
         "- **Change from the earlier run:** the earlier study used 0.25 to 3 times the entered wall. This run "
         "uses the app's current 0.8-1.25x clamp. The `fixed_nominal` rows use the same seeds and are unchanged. "
         "True walls 0.35, 0.5 and 2.5 lie outside the new clamp, so the option cannot reach them; this is the "
         "expected result of keeping the draw close to the entered wall.",
         "- **What changed vs the earlier 0.25-3x run (same seeds):** at wall x0.5 forecast coverage fell from "
         "1.000 to 0.533 and mean log width from 0.630 to 0.358; at x0.35 coverage fell from 0.933 to 0.400 "
         "(width 0.538 to 0.318); at x1.0 coverage went 0.933 to 0.900 (width 0.540 to 0.361); at x2.5 coverage "
         "stayed 0.867 (width 0.536 to 0.371). Mismatch flags now equal the fixed-nominal baseline (0.267, 0.133, "
         "0, 0). Wall recovery changed from wide intervals (at x0.5, q05/q50/q95 0.315/0.614/2.009) to a tight "
         "interval near the entered wall (at x0.5, 0.822/1.005/1.224; at x1.0, 0.819/0.993/1.220); true walls "
         "outside 0.8-1.25 are not covered. The earlier wide-range gains came from intervals that could reach "
         "walls far from the entered value and are gone by design.",
         "- **This is NOT the structural mixture result.** `results/continuous_wall_0.25-3.00.md` measured the "
         "7-structure default mixture against an 8-structure mixture with one continuous-wall member "
         "(`CONTINUOUS_WALL_STRUCTURES`). Those numbers (for example coverage 0.67 -> 0.90 at wall x0.5) "
         "describe that mixture, not this option, and are not repeated here.",
         "- Same method as the L17 study: the benchmark's hidden truths simulated by its independent solver, "
         "the wall scaled to 0.35, 0.5 or 2.5 x the measured wall (all outside the fixed members) plus 1.0 as "
         "a control, data = the initial 72-h test plus five evenly spaced 72-h tests over days 3-48, target = "
         "72-h stagnation on day 57, 30 truths per wall, seed 20261214.",
         f"- Ensemble size n_phys={N_PHYS}, n_conc={N_CONC}, the app's custom-mode setting; the L17 study used 60 "
         "draws per structure member.", "",
         "| ensemble | wall treatment |", "|---|---|",
         "| `fixed_nominal` | wall fixed at x1.0 (the app default; option off) |",
         f"| `uncertain_wall` | wall log-uniform {LO:g}-{HI:g} x the entered wall (option on) |", "",
         "## Forecast coverage", "", agg.round(3).to_markdown(index=False), "",
         "## Change from the fixed nominal wall", "",
         pd.DataFrame({"coverage90_fixed": base.coverage90, "coverage90_uncertain": unc.coverage90,
                       "delta_coverage": unc.coverage90 - base.coverage90,
                       "width_fixed": base.mean_width90_log, "width_uncertain": unc.mean_width90_log,
                       "abs_err_fixed": base.mean_abs_err_log_qoi, "abs_err_uncertain": unc.mean_abs_err_log_qoi,
                       "flag_fixed": base.any_flag, "flag_uncertain": unc.any_flag}).round(3).to_markdown(), "",
         "## Wall-thickness recovery (posterior over the wall factor)", "",
         "Weighted 5th / 50th / 95th percentiles of the wall factor (relative to the entered wall) under the "
         "posterior; `wall_covered90` is the fraction of truths whose true wall factor lies inside that 90% "
         "interval. For `fixed_nominal` the wall is treated as known, so the interval is the single value 1.0 "
         "and it contains the true wall only in the x1.0 control. For `uncertain_wall` the prior spans "
         f"{LO:g}-{HI:g}; a posterior that stays near the prior means the data did not pin the wall down. "
         "True walls outside that span (0.35, 0.5 and 2.5 here) cannot be covered by this option.", "",
         rec.round(3).to_markdown(index=False), "",
         "**How to read:** the option changes only the wall thickness in one structure; it adds no structure "
         "mixture, no batch exposure and no flowing use. All numbers are simulated, not field or lab evidence.", ""]
    (out / f"wall_uncertainty_option_{TAG}.md").write_text("\n".join(L) + "\n")
    print(agg.round(3).to_string())
    print(rec.round(3).to_string())
    print(f"done in {rt:.0f} s")


if __name__ == "__main__":
    main()
