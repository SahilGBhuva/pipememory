"""The Custom-investigation noise-scale checkbox: simulated coverage with the option off and on (L19 option 2).

Follow-up to `results/noise_scale_study.md`, which measured the engine flag `update(..., adaptive_sigma=True)`
on its own. The option is now wired into the app: Custom investigation has the checkbox "Estimate the lab noise
level from my results", the web API field `adaptive_sigma` (default false), and the service function
`custom_analyze(..., adaptive_sigma=True)`. This script measures the wired option through the app's OWN service
path (`webapp.service.custom_analyze`), with the same cases, truths, data, seed and 90% interval target as the
L19 study (`scripts/mismatch_coverage.py`):

  - seed 20261212, 100 in-prior truths per scenario, seven scenarios (well_specified, wall_thicker, sealed_outer,
    batch_exposure, flow_between, noise_2x, mismatch_all), each derived from the same truth k;
  - data: the initial 72-h test plus five evenly spaced 72-h tests over days 3-48 (detection limit 0.5 ug/L,
    non-detects censored); target: 72-h stagnation starting on day 57. In the L19 study the day-57 target is
    evaluated after the benchmark's extra day-51 24-h evaluation flush (`bm.EVALS`). To make the app's day-57
    forecast the SAME quantity, the app is given that flush as an executed but unsampled row (`sampled: false`);
    it adds no observation. One truth checked by hand gives identical quantiles and sigma through the app path
    and the engine call;
  - each truth is analysed with `custom_analyze(observations, budget=0, inner_radius_cm=1.028, wall_cm=0.308,
    forecast_day=57, seed=20261212, adaptive_sigma=off/on)`. `budget=0` keeps the sampling plan out of this
    measurement; the forecast and the diagnostics are the app's own. The custom-mode ensemble (Prior(),
    n_phys=300, n_conc=90) is the same one the L19 study built by hand.

The option (`on`): the fit starts at sigma = 0.15, estimates sigma as the sample SD of the residuals
log(value) - log(posterior median prediction) over the detected results (at least 3), raises sigma if it is
larger, and fits again; sigma is never lowered. **All truths simulated [SYN].**
"""
from __future__ import annotations

import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from mismatch_coverage import N_TRUTHS, SCENARIOS, SEED, make_truth  # noqa: E402
from src.inference.ensemble import Prior  # noqa: E402
from src.optimization.design import baseline_uniform  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402
from webapp import service as S  # noqa: E402

OPTIONS = (("off", False), ("on", True))
FOCUS = ("well_specified", "noise_2x", "flow_between")
KW = dict(units="ug/L", material="HDPE", inner_radius_cm=bm.GEOM_ASSUMED.inner_radius_cm,
          wall_cm=bm.GEOM_ASSUMED.wall_thickness_cm, forecast_day=57.0, flush_log_confirmed=True, budget=0,
          seed=SEED)


def _data(k, scenario):
    """The same truth k, tests, noise draws and censoring as the L19 study, as rows for custom_analyze."""
    prior = Prior()
    rng = np.random.default_rng([SEED, k, 0])
    tr = make_truth(bm.draw_truth(rng, "in_prior", prior), scenario)
    tests = [bm.INITIAL] + baseline_uniform(bm.candidate_tests(48.0), 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    rows = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        rows.append(dict(t_start=float(t.t_start), tau=float(t.tau), value=None if y < bm.DL else float(y), dl=bm.DL))
    # The benchmark's day-51 24-h evaluation flush (bm.EVALS[0]) is chained before the day-57 target in the truth
    # chain. Pass it as an executed but unsampled flush so the app's day-57 72-h forecast is the same quantity.
    rows.append(dict(t_start=51.0, tau=1.0, value=None, dl=None, sampled=False))
    return rows, chain


def run(args):
    k, scenario = args
    rows, chain = _data(k, scenario)
    tq = float(chain[bm.QOI])
    lg = lambda x: math.log(max(float(x), bm.QOI_FLOOR))  # noqa: E731
    out = []
    for name, flag in OPTIONS:
        t0 = time.perf_counter()
        r = S.custom_analyze(rows, **{**KW, "adaptive_sigma": flag})
        dt = time.perf_counter() - t0
        q, d = r["qoi"]["quantiles"], r["diagnostics"]
        out.append(dict(truth=k, scenario=scenario, option=name,
                        covered50=bool(q["q25"] <= tq <= q["q75"]),
                        covered90=bool(q["q05"] <= tq <= q["q95"]),
                        width90_log=float(lg(q["q95"]) - lg(q["q05"])),
                        abs_err_log_qoi=float(abs(lg(q["q50"]) - lg(tq))),
                        signed_log_err=float(lg(q["q50"]) - lg(tq)),
                        sigma_used=float(d["sigma"]),
                        sigma_raised=any("Noise level estimated" in w for w in d["warnings"]),
                        option_reported=bool(r["adaptive_sigma"]),
                        mismatch_flag=bool(d["mismatch"]), ess=float(d["ess"]), analysis_s=float(dt)))
    return out


def benchmark_runtime():
    """Clean single-process timing (ms per analysis) on one noise_2x truth: forecast only (budget 0) and with
    the default sampling plan (budget 3), option off and on. Median of 5 (budget 0) or 3 (budget 3) calls."""
    rows, _ = _data(0, "noise_2x")
    out = {}
    for budget, reps in ((0, 5), (3, 3)):
        for name, flag in OPTIONS:
            times = []
            for _ in range(reps):
                t0 = time.perf_counter()
                S.custom_analyze(rows, **{**KW, "budget": budget, "adaptive_sigma": flag})
                times.append(time.perf_counter() - t0)
            out[f"{name}_budget{budget}_ms"] = 1000.0 * float(np.median(times))
    return out


def main():
    t0 = time.time()
    jobs = [(k, sc) for sc in SCENARIOS for k in range(N_TRUTHS)]
    rows = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run, jobs, chunksize=8):
            rows.extend(r)
    df = pd.DataFrame(rows)
    runtime = benchmark_runtime()
    out = ROOT / "results"
    df.to_csv(out / "adaptive_sigma_option_rows.csv", index=False)
    agg = df.groupby(["scenario", "option"]).agg(
        n=("truth", "size"), covered50=("covered50", "mean"), covered90=("covered90", "mean"),
        mean_width90_log=("width90_log", "mean"), mean_abs_err_log_qoi=("abs_err_log_qoi", "mean"),
        mean_sigma_used=("sigma_used", "mean"), sigma_raised=("sigma_raised", "mean"),
        mismatch_flag=("mismatch_flag", "mean"), mean_ess=("ess", "mean"),
        mean_analysis_ms=("analysis_s", lambda s: 1000.0 * s.mean())).reset_index()
    off = agg[agg.option == "off"].set_index("scenario").reindex(list(SCENARIOS))
    on = agg[agg.option == "on"].set_index("scenario").reindex(list(SCENARIOS))
    cmp = pd.DataFrame({
        "covered50_off": off.covered50, "covered50_on": on.covered50,
        "covered90_off": off.covered90, "covered90_on": on.covered90,
        "delta_covered90": on.covered90 - off.covered90,
        "width90_log_off": off.mean_width90_log, "width90_log_on": on.mean_width90_log,
        "sigma_used_off": off.mean_sigma_used, "sigma_used_on": on.mean_sigma_used,
        "raised_frac_on": on.sigma_raised, "mismatch_off": off.mismatch_flag, "mismatch_on": on.mismatch_flag,
        "abs_err_log_off": off.mean_abs_err_log_qoi, "abs_err_log_on": on.mean_abs_err_log_qoi,
    })
    pv = df.pivot(index=["scenario", "truth"], columns="option", values="covered90")
    paired = pd.DataFrame({
        "n": pv.groupby("scenario").size(),
        "both_covered": (pv["off"] & pv["on"]).groupby("scenario").sum(),
        "gained_with_option": ((~pv["off"]) & pv["on"]).groupby("scenario").sum(),
        "lost_with_option": (pv["off"] & (~pv["on"])).groupby("scenario").sum(),
        "neither_covered": ((~pv["off"]) & (~pv["on"])).groupby("scenario").sum(),
    }).reindex(list(SCENARIOS))
    rt = time.time() - t0
    (out / "adaptive_sigma_option.json").write_text(json.dumps(
        dict(aggregate=agg.to_dict(orient="records"), comparison=cmp.reset_index().to_dict(orient="records"),
             paired=paired.reset_index().to_dict(orient="records"), runtime_ms=runtime, runtime_s=rt, seed=SEED,
             n_truths=N_TRUTHS, options=[o for o, _ in OPTIONS], focus=list(FOCUS), scenarios=list(SCENARIOS)),
        indent=1, default=float))
    c_off, c_on = cmp.loc["well_specified", "covered90_off"], cmp.loc["well_specified", "covered90_on"]
    d_ctrl = cmp.loc["well_specified", "delta_covered90"]
    lost = int(paired.loc["well_specified", "lost_with_option"])
    gained = int(paired.loc["well_specified", "gained_with_option"])
    if d_ctrl < -1e-12:
        ctrl_txt = (f"**The control case drops**: 90% coverage {c_off:.2f} -> {c_on:.2f} "
                    f"(delta {d_ctrl:+.2f}; gained {gained}, lost {lost}).")
    else:
        ctrl_txt = (f"The control case does not drop: 90% coverage {c_off:.2f} -> {c_on:.2f} "
                    f"(delta {d_ctrl:+.2f}; gained {gained}, lost {lost}).")
    L = ["# The Custom-investigation noise-scale option: simulated coverage with the option off and on (L19 option 2)",
         "",
         f"Generated by `scripts/adaptive_sigma_option.py` (seed {SEED}, {N_TRUTHS} truths per scenario, "
         f"runtime {rt:.0f} s). **All truths simulated [SYN].**", "",
         "## What this measures", "",
         "- **This is the wired option in Custom investigation**: the checkbox \"Estimate the lab noise level "
         "from my results\" sends `adaptive_sigma=true` to `/api/custom/analyze` (default false) and calls "
         "`custom_analyze(..., adaptive_sigma=True)`. The fit starts at sigma = 0.15, estimates sigma as the "
         "sample SD of the residuals log(value) - log(posterior median prediction) over the detected results (at "
         "least 3), raises sigma if it is larger, and fits again. Sigma is never lowered. When it is raised, the "
         "diagnostics carry the warning \"Noise level estimated from the residuals: sigma raised from 0.15 to "
         "...\"; the result and the export note that the option is on.",
         "- **Same method as the L19 study**: same seven cases, same truths (seed 20261212, 100 per case), same "
         "data (initial 72-h test plus five evenly spaced 72-h tests over days 3-48, detection limit 0.5 ug/L, "
         "non-detects censored), same 90% interval target (72-h stagnation starting on day 57).",
         "- **The day-51 flush**: the L19 target is evaluated after the benchmark's extra day-51 24-h evaluation "
         "flush (`bm.EVALS`). The app receives that flush as an executed but unsampled row (`sampled: false`), so "
         "its day-57 forecast is the same quantity. It adds no observation. With that row, one truth checked by "
         "hand gives the same quantiles and sigma through the app path and through the engine call, and the "
         "`off` row below repeats the `default` row of `results/mismatch_coverage.md`. "
         "`results/noise_scale_study.md` (`residual_sigma` row) is the engine-level measurement of the same option.",
         "- **Through the app's own service path**: each truth is analysed with `webapp.service.custom_analyze` "
         "on the custom-mode ensemble (HDPE A 3/4in, 1.028/0.308 cm; `Prior()`; n_phys=300, n_conc=90; seed "
         f"{SEED}) with `budget=0`, so the forecast and the diagnostics are the app's own and the sampling plan "
         "is not part of this measurement. This is the same ensemble the L19 study built by hand.",
         "- **Not exposed**: the Student-t likelihood flag stays in the engine only.",
         "- The control row (`well_specified`) has no noise inflation and no model change; the option must not "
         "lower its coverage.", "",
         "| option | what it does |", "|---|---|",
         "| `off` | normal likelihood, sigma = 0.15 (the app default) |",
         "| `on` | normal likelihood, sigma estimated from the residuals of a first fit and refit (`adaptive_sigma=True`) |", "",
         "## The three focus cases", "",
         "Empirical coverage of the 90% forecast interval (and the 50% interval), mean log width of the 90% "
         "interval, mean sigma used, and the fraction of truths where the option raised sigma.", "",
         cmp.loc[list(FOCUS)].round(3).to_markdown(), "",
         ctrl_txt, "",
         "## Paired changes in the 90% interval", "",
         "Each truth is counted once, option off against option on. `gained_with_option` = not covered with the "
         "option off, covered with it on; `lost_with_option` = the reverse. This separates a real coverage gain "
         "from truths that cross the edge of the interval by chance.", "",
         paired.round(3).to_markdown(), "",
         "## All scenarios", "", cmp.round(3).to_markdown(), "",
         "## All seven scenarios by option (full metrics)", "", agg.round(3).to_markdown(index=False), "",
         "`mean_analysis_ms` is the mean `custom_analyze` call time inside the 4-process study run (contended, so "
         "use the clean timing table below for run time).", "",
         "## Run time", "",
         "Clean single-process timing of one `custom_analyze` call on a noise_2x truth (median): forecast only "
         "(`budget=0`) and with the default sampling plan (`budget=3`), option off and on.", "",
         pd.DataFrame([{"analysis": "forecast only (budget 0)", "off_ms": runtime["off_budget0_ms"], "on_ms": runtime["on_budget0_ms"]},
                       {"analysis": "forecast + sampling plan (budget 3)", "off_ms": runtime["off_budget3_ms"], "on_ms": runtime["on_budget3_ms"]}]).round(1).to_markdown(index=False), "",
         "## How to read", "",
         "- The option adds one extra fit pass (a first fit with sigma = 0.15, the residual estimate, then a fit "
         "with the raised sigma). It does not change the 300x90 scenario ensemble or the physics.",
         "- The estimate comes from at most 6 residuals, and censored (non-detect) results carry no residual. With "
         "fewer than 3 detected results the assumed sigma stays. It can only raise sigma.",
         "- The study design has one more flush before the forecast (the unsampled day-51 row) than the six "
         "tests; that is the benchmark's evaluation schedule, not an extra sample.",
         "- The sampling plan (`Designer`) still assumes the fixed sigma = 0.15; the option changes the forecast "
         "and the diagnostics, not how candidate tests are scored.",
         "- Raise rate on `well_specified` is not zero because a few scattered results can exceed the assumed "
         "noise by chance; sigma there averages just above 0.15 (see the table).",
         "- All numbers are simulated, not field or lab evidence.", ""]
    (out / "adaptive_sigma_option.md").write_text("\n".join(L) + "\n")
    print(cmp.round(3).to_string())
    print(paired.round(3).to_string())
    print(runtime)
    print(f"done in {rt:.0f} s")


if __name__ == "__main__":
    main()
