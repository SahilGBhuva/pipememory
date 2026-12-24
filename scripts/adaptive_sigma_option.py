"""The Custom-investigation noise-scale checkbox: coverage, plans and run time with the option off and on (L19 option 2).

Follow-up to `results/noise_scale_study.md`, which measured the engine flag `update(..., adaptive_sigma=True)`
on its own. The option is wired into the app: Custom investigation has the checkbox "Estimate the lab noise
level from my results", the web API field `adaptive_sigma` (default false), and the service function
`custom_analyze(..., adaptive_sigma=True)`. When the option is on, the estimated sigma is used for the forecast
AND for scoring candidate tests in the sampling plan (`Designer`); with the flag off both use the fixed
sigma = 0.15. **This report measures the earlier in-sample residual-SD version of the option; the current
wired option uses leave-one-out residuals (`scripts/noise_case_study.py`).** This script measures the option
through the app's OWN service path
(`webapp.service.custom_analyze`), with the same cases, truths, data, seed and 90% interval target as the L19
study (`scripts/mismatch_coverage.py`):

  - seed 20261212, 100 in-prior truths per scenario, seven scenarios (well_specified, wall_thicker, sealed_outer,
    batch_exposure, flow_between, noise_2x, mismatch_all), each derived from the same truth k;
  - data: the initial 72-h test plus five evenly spaced 72-h tests over days 3-48 (detection limit 0.5 ug/L,
    non-detects censored); target: 72-h stagnation starting on day 57.

Three measurements, each option off vs on:

  A. Forecast coverage (budget=0). In the L19 study the day-57 target is evaluated after the benchmark's extra
     day-51 24-h evaluation flush (`bm.EVALS`). To make the app's day-57 forecast the SAME quantity, the app is
     given that flush as an executed but unsampled row (`sampled: false`); it adds no observation.
  B. The sampling plan (budget=3) on the six L19 tests: which tests are picked, how many, the expected
     objective reduction and the sigma the plan is scored with. Here the app plans from day 48 to day 54
     (3 days before the day-57 target): candidates start on days 48 and 51 with 8/24/48/72-h stagnation.
     The day-51 evaluation flush is NOT part of this input (it is the benchmark's evaluation schedule, not data).
  C. Coverage after carrying out the plan: the planned tests are executed on the same truth (results simulated
     with log-normal noise, seed stream [SEED, k, 77]), the app is run again with those results (budget=0) and
     the 90% interval is checked against the day-57 72-h value after the six tests and the planned tests (the
     app's own forecast target; no day-51 evaluation flush). A second run with the planned flushes but no lab
     results (`flushes_only`) shows what the measurements add.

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
from src.inference.ensemble import Prior, StagnationTest  # noqa: E402
from src.optimization.design import baseline_uniform  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402
from webapp import service as S  # noqa: E402

OPTIONS = (("off", False), ("on", True))
FOCUS = ("well_specified", "noise_2x", "flow_between")
KW = dict(units="ug/L", material="HDPE", inner_radius_cm=bm.GEOM_ASSUMED.inner_radius_cm,
          wall_cm=bm.GEOM_ASSUMED.wall_thickness_cm, forecast_day=57.0, flush_log_confirmed=True, seed=SEED)
DAY51 = dict(t_start=51.0, tau=1.0, value=None, dl=None, sampled=False)
PLAN_STARTS = (48.0, 51.0)
PLAN_TAUS = (1 / 3, 1.0, 2.0, 3.0)  # 8, 24, 48, 72 h
PLAN_LABELS = [(a, b, f"day {a:g} / {b * 24:.0f} h", f"{a:g}/{b * 24:.0f}") for a in PLAN_STARTS for b in PLAN_TAUS]


def _truth_and_rows(k, scenario):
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
    return tr, tests, rows, chain


def _lg(x):
    return math.log(max(float(x), bm.QOI_FLOOR))


# --------------------------------------------------------------------------- A. forecast coverage
def run_forecast(args):
    k, scenario = args
    tr, tests, rows, chain = _truth_and_rows(k, scenario)
    tq = float(chain[bm.QOI])
    rows = rows + [DAY51]  # the benchmark's day-51 evaluation flush, executed but not sampled
    out = []
    for name, flag in OPTIONS:
        t0 = time.perf_counter()
        r = S.custom_analyze(rows, **{**KW, "budget": 0, "adaptive_sigma": flag})
        dt = time.perf_counter() - t0
        q, d = r["qoi"]["quantiles"], r["diagnostics"]
        out.append(dict(truth=k, scenario=scenario, option=name,
                        covered50=bool(q["q25"] <= tq <= q["q75"]),
                        covered90=bool(q["q05"] <= tq <= q["q95"]),
                        width90_log=float(_lg(q["q95"]) - _lg(q["q05"])),
                        abs_err_log_qoi=float(abs(_lg(q["q50"]) - _lg(tq))),
                        signed_log_err=float(_lg(q["q50"]) - _lg(tq)),
                        sigma_used=float(d["sigma"]),
                        sigma_raised=any("Noise level estimated" in w for w in d["warnings"]),
                        option_reported=bool(r["adaptive_sigma"]),
                        mismatch_flag=bool(d["mismatch"]), ess=float(d["ess"]), analysis_s=float(dt)))
    return out


# --------------------------------------------------------------------------- B + C. plan and after-plan coverage
def run_plan(args):
    k, scenario = args
    tr, tests, rows, _ = _truth_and_rows(k, scenario)
    plan_rows, after_rows, plans = [], [], {}
    for name, flag in OPTIONS:
        t0 = time.perf_counter()
        r = S.custom_analyze(rows, **{**KW, "budget": 3, "adaptive_sigma": flag})
        dt = time.perf_counter() - t0
        d, steps = r["diagnostics"], r["plan"]
        cur = float(r["current_objective"])
        final = float(steps[-1]["expected_objective_after"]) if steps else cur
        picked = sorted((float(p["t_start"]), float(p["tau"])) for p in steps)
        plans[name] = picked
        meta = r.get("plan_meta") or {}
        plan_rows.append(dict(truth=k, scenario=scenario, option=name, n_steps=len(steps),
                              picked=";".join(f"{a:g}/{b * 24:.0f}" for a, b in picked),
                              unspent=float(meta.get("unspent") or 0.0), stop_reason=meta.get("stop_reason", ""),
                              current_objective=cur, final_objective=final, expected_reduction=cur - final,
                              sigma_used=float(d["sigma"]), plan_sigma=float(d["plan_sigma"]),
                              sigma_raised=any("Noise level estimated" in w for w in d["warnings"]),
                              mismatch_flag=bool(d["mismatch"]), plan_time_s=float(dt)))
        # C: carry out the plan on the same truth
        plan_tests = [StagnationTest(a, b) for a, b in picked]
        chain2 = bm.truth_chain(tr, tests + plan_tests + [bm.QOI])
        tq = float(chain2[bm.QOI])
        prng = np.random.default_rng([SEED, k, 77])
        sim, flush = [], []
        for t in plan_tests:
            y = chain2[t] * np.exp(tr.sigma * prng.standard_normal())
            sim.append(dict(t_start=float(t.t_start), tau=float(t.tau), value=None if y < bm.DL else float(y), dl=bm.DL))
            flush.append(dict(t_start=float(t.t_start), tau=float(t.tau), value=None, dl=None, sampled=False))
        for variant, extra in (("with_results", sim), ("flushes_only", flush)):
            t0 = time.perf_counter()
            rr = S.custom_analyze(rows + extra, **{**KW, "budget": 0, "adaptive_sigma": flag})
            dt2 = time.perf_counter() - t0
            q, dd = rr["qoi"]["quantiles"], rr["diagnostics"]
            after_rows.append(dict(truth=k, scenario=scenario, option=name, variant=variant, n_plan=len(plan_tests),
                                   covered90=bool(q["q05"] <= tq <= q["q95"]),
                                   covered50=bool(q["q25"] <= tq <= q["q75"]),
                                   width90_log=float(_lg(q["q95"]) - _lg(q["q05"])),
                                   abs_err_log_qoi=float(abs(_lg(q["q50"]) - _lg(tq))),
                                   sigma_used=float(dd["sigma"]),
                                   sigma_raised=any("Noise level estimated" in w for w in dd["warnings"]),
                                   mismatch_flag=bool(dd["mismatch"]), refit_time_s=float(dt2)))
    same = plans["off"] == plans["on"]
    for rec in plan_rows + after_rows:
        rec["same_plan_as_other"] = bool(same)
    return plan_rows, after_rows


def benchmark_runtime():
    """Clean single-process timing (ms per analysis) on one noise_2x truth (the six L19 tests): forecast only
    (budget 0) and with the default sampling plan (budget 3), option off and on. Median of 5 or 3 calls."""
    _, _, rows, _ = _truth_and_rows(0, "noise_2x")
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


def _paired(df, value="covered90"):
    pv = df.pivot(index=["scenario", "truth"], columns="option", values=value)
    return pd.DataFrame({
        "n": pv.groupby("scenario").size(),
        "both_covered": (pv["off"] & pv["on"]).groupby("scenario").sum(),
        "gained_with_option": ((~pv["off"]) & pv["on"]).groupby("scenario").sum(),
        "lost_with_option": (pv["off"] & (~pv["on"])).groupby("scenario").sum(),
        "neither_covered": ((~pv["off"]) & (~pv["on"])).groupby("scenario").sum(),
    }).reindex(list(SCENARIOS))


def main():
    t0 = time.time()
    jobs = [(k, sc) for sc in SCENARIOS for k in range(N_TRUTHS)]
    frows = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run_forecast, jobs, chunksize=8):
            frows.extend(r)
    t_forecast = time.time() - t0
    t1 = time.time()
    prows, arows = [], []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for pr, ar in ex.map(run_plan, jobs, chunksize=4):
            prows.extend(pr)
            arows.extend(ar)
    t_plan = time.time() - t1
    df = pd.DataFrame(frows)
    pdf = pd.DataFrame(prows)
    adf = pd.DataFrame(arows)
    runtime = benchmark_runtime()
    out = ROOT / "results"
    df.to_csv(out / "adaptive_sigma_option_rows.csv", index=False)
    pdf.to_csv(out / "adaptive_sigma_option_plan_rows.csv", index=False)
    adf.to_csv(out / "adaptive_sigma_option_after_plan_rows.csv", index=False)

    # ---- A. forecast coverage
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
    paired = _paired(df)

    # ---- B. sampling plan
    pdf["picked_list"] = pdf["picked"].fillna("").map(lambda s: s.split(";") if s else [])
    p_agg = pdf.groupby(["scenario", "option"]).agg(
        n=("truth", "size"), mean_steps=("n_steps", "mean"), mean_unspent=("unspent", "mean"),
        same_plan_frac=("same_plan_as_other", "mean"),
        mean_current_objective=("current_objective", "mean"), mean_final_objective=("final_objective", "mean"),
        mean_expected_reduction=("expected_reduction", "mean"),
        mean_sigma_used=("sigma_used", "mean"), mean_plan_sigma=("plan_sigma", "mean"),
        sigma_raised=("sigma_raised", "mean"), mean_plan_time_ms=("plan_time_s", lambda s: 1000.0 * s.mean())
    ).reset_index()
    p_off = p_agg[p_agg.option == "off"].set_index("scenario").reindex(list(SCENARIOS))
    p_on = p_agg[p_agg.option == "on"].set_index("scenario").reindex(list(SCENARIOS))
    p_cmp = pd.DataFrame({
        "same_plan_frac": p_on.same_plan_frac,
        "mean_steps_off": p_off.mean_steps, "mean_steps_on": p_on.mean_steps,
        "mean_plan_sigma_off": p_off.mean_plan_sigma, "mean_plan_sigma_on": p_on.mean_plan_sigma,
        "mean_current_objective_off": p_off.mean_current_objective, "mean_current_objective_on": p_on.mean_current_objective,
        "mean_expected_reduction_off": p_off.mean_expected_reduction,
        "mean_expected_reduction_on": p_on.mean_expected_reduction,
    })
    share = {}
    for sc in FOCUS:
        for opt in ("off", "on"):
            sub = pdf[(pdf.scenario == sc) & (pdf.option == opt)]
            for _, _, label, tok in PLAN_LABELS:
                share[(sc, opt, label)] = float(sub["picked_list"].map(lambda L: tok in L).mean())
    choice = pd.DataFrame({"test": [label for _, _, label, _ in PLAN_LABELS]} |
                          {f"{sc}_{opt}": [share[(sc, opt, label)] for _, _, label, _ in PLAN_LABELS]
                           for sc in FOCUS for opt in ("off", "on")})

    # ---- C. coverage after the plan
    a_agg = adf.groupby(["scenario", "option", "variant"]).agg(
        n=("truth", "size"), covered90=("covered90", "mean"), covered50=("covered50", "mean"),
        mean_width90_log=("width90_log", "mean"), mean_abs_err_log_qoi=("abs_err_log_qoi", "mean"),
        mean_sigma_used=("sigma_used", "mean"), sigma_raised=("sigma_raised", "mean"),
        mismatch_flag=("mismatch_flag", "mean")).reset_index()
    sel = lambda opt, var: a_agg[(a_agg.option == opt) & (a_agg.variant == var)].set_index("scenario").reindex(list(SCENARIOS))
    w_off, w_on, n_off, n_on = sel("off", "with_results"), sel("on", "with_results"), sel("off", "flushes_only"), sel("on", "flushes_only")
    after = pd.DataFrame({
        "covered90_with_results_off": w_off.covered90, "covered90_with_results_on": w_on.covered90,
        "delta_covered90": w_on.covered90 - w_off.covered90,
        "covered90_flushes_only_off": n_off.covered90, "covered90_flushes_only_on": n_on.covered90,
        "width90_log_with_results_off": w_off.mean_width90_log, "width90_log_with_results_on": w_on.mean_width90_log,
        "width90_log_flushes_only_off": n_off.mean_width90_log, "width90_log_flushes_only_on": n_on.mean_width90_log,
        "sigma_used_after_off": w_off.mean_sigma_used, "sigma_used_after_on": w_on.mean_sigma_used,
    })
    a_paired = _paired(adf[adf.variant == "with_results"])

    rt = time.time() - t0
    (out / "adaptive_sigma_option.json").write_text(json.dumps(
        dict(aggregate=agg.to_dict(orient="records"), comparison=cmp.reset_index().to_dict(orient="records"),
             paired=paired.reset_index().to_dict(orient="records"),
             plan_aggregate=p_agg.to_dict(orient="records"), plan_comparison=p_cmp.reset_index().to_dict(orient="records"),
             plan_choice_shares=choice.to_dict(orient="records"),
             after_plan_aggregate=a_agg.to_dict(orient="records"),
             after_plan_comparison=after.reset_index().to_dict(orient="records"),
             after_plan_paired=a_paired.reset_index().to_dict(orient="records"),
             runtime_ms=runtime, runtime_s=rt, runtime_forecast_s=t_forecast, runtime_plan_s=t_plan, seed=SEED,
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
    wc = after.loc["well_specified"]
    ctrl_plan_txt = (f"In the control case, after the planned tests are carried out, the 90% interval covers "
                     f"{wc['covered90_with_results_off']:.2f} of the truths with the option off and "
                     f"{wc['covered90_with_results_on']:.2f} with it on (stated level 0.90; {N_TRUTHS} truths). "
                     f"With the planned flushes but no lab results it covers "
                     f"{wc['covered90_flushes_only_off']:.2f} (off) and {wc['covered90_flushes_only_on']:.2f} (on).")
    same3 = ", ".join(f"{sc} {p_cmp.loc[sc, 'same_plan_frac']:.2f}" for sc in FOCUS)
    mins = lambda k: runtime[k]
    L = ["# The Custom-investigation noise-scale option: simulated coverage, plans and run time with the option off and on (L19 option 2)",
         "",
         f"Generated by `scripts/adaptive_sigma_option.py` (seed {SEED}, {N_TRUTHS} truths per scenario, "
         f"runtime {rt:.0f} s: forecast study {t_forecast:.0f} s, plan study {t_plan:.0f} s). **All truths simulated [SYN].**", "",
         "> **Superseded for current coverage numbers.** This report measures the earlier in-sample residual-SD "
         "version of `adaptive_sigma` (the estimator used in this study). The current wired option uses "
         "leave-one-out residuals (`scripts/noise_case_study.py`, `results/noise_case_study.md`). Final matrix "
         "coverage (`results/summary_matrix.json`): control 0.88 -> 0.90, 2x lab noise 0.63 -> 0.85, flowing "
         "use 0.27 -> 0.76, all five 0.37 -> 0.78. The tables below are kept as the earlier study record; they "
         "are not the current option's numbers.", "",
         "## What this measures", "",
         "- **Earlier in-sample version (superseded)**: the checkbox \"Estimate the lab noise level "
         "from my results\" sends `adaptive_sigma=true` to `/api/custom/analyze` (default false) and calls "
         "`custom_analyze(..., adaptive_sigma=True)`. The estimator tested in this report starts at sigma = 0.15, "
         "estimates sigma as the sample SD of the residuals log(value) - log(posterior median prediction) over "
         "the detected results (at least 3), raises sigma if it is larger, and fits again. Sigma is never "
         "lowered. When it is raised, the diagnostics carry the warning \"Noise level estimated from the "
         "residuals: sigma raised from 0.15 to ...\"; the result and the export note that the option is on. "
         "The current option replaces the in-sample SD with leave-one-out residuals and does not show that "
         "warning.",
         "- **The same sigma scores the plan**: `diagnostics[\"plan_sigma\"]` is the sigma the sampling plan "
         "(`Designer`) uses to score candidate tests. With the option on it equals the fitted `sigma`; with the "
         "option off both stay at 0.15. The strategies' expected objectives use the same sigma.",
         "- **Same method as the L19 study**: same seven cases, same truths (seed 20261212, 100 per case), same "
         "data (initial 72-h test plus five evenly spaced 72-h tests over days 3-48, detection limit 0.5 ug/L, "
         "non-detects censored), same 90% interval target (72-h stagnation starting on day 57).",
         "- **The day-51 flush**: the L19 target is evaluated after the benchmark's extra day-51 24-h evaluation "
         "flush (`bm.EVALS`). For the forecast study (part A) the app receives that flush as an executed but "
         "unsampled row (`sampled: false`), so its day-57 forecast is the same quantity. It adds no observation. "
         "With that row, one truth checked by hand gives the same quantiles and sigma through the app path and "
         "through the engine call, and the `off` row of part A repeats the `default` row of "
         "`results/mismatch_coverage.md`. `results/noise_scale_study.md` (`residual_sigma` row) is the "
         "engine-level measurement of the same option.",
         "- **Through the app's own service path**: each truth is analysed with `webapp.service.custom_analyze` "
         "on the custom-mode ensemble (HDPE A 3/4in, 1.028/0.308 cm; `Prior()`; n_phys=300, n_conc=90; seed "
         f"{SEED}). This is the same ensemble the L19 study built by hand.",
         "- **Not exposed**: the Student-t likelihood flag stays in the engine only.", "",
         "| option | what it does |", "|---|---|",
         "| `off` | normal likelihood, sigma = 0.15 for the fit and for scoring the plan (the app default) |",
         "| `on` | normal likelihood, sigma estimated from the residuals of a first fit (`adaptive_sigma=True`); the fit and the plan both use it |", "",
         "## A. Forecast coverage (budget 0 on the day-57 forecast)",
         "",
         "Empirical coverage of the 90% forecast interval (and the 50% interval), mean log width of the 90% "
         "interval, mean sigma used, and the fraction of truths where the option raised sigma. The control row "
         "(`well_specified`) has no noise inflation and no model change.", "",
         cmp.loc[list(FOCUS)].round(3).to_markdown(), "", ctrl_txt, "",
         "## Paired changes in the 90% forecast interval", "",
         "Each truth is counted once, option off against option on. `gained_with_option` = not covered with the "
         "option off, covered with it on; `lost_with_option` = the reverse.", "",
         paired.round(3).to_markdown(), "",
         "## All forecast scenarios", "", cmp.round(3).to_markdown(), "",
         "## A. All seven scenarios by option (full forecast metrics)", "", agg.round(3).to_markdown(index=False), "",
         "`mean_analysis_ms` is the mean `custom_analyze` call time inside the 4-process study run (contended, so "
         "use the clean timing table below for run time).", "",
         "## B. Plan effect: does the option change the tests it picks?", "",
         "The plan is run with `budget=3` on the six L19 tests (no day-51 row here). The app plans from day 48 to "
         "day 54, 3 days before the day-57 target: candidates start on days 48 and 51 with 8, 24, 48 or 72-h "
         "stagnation, and at most two can fit without overlap. `same_plan_frac` is the fraction of truths where "
         "the picked tests are identical with the option off and on. `mean_current_objective` is the plan's "
         "expected forecast variance (qoi_var, log scale) before any new test; `mean_expected_reduction` is what "
         "the picked tests are expected to remove. Both are model quantities scored with `plan_sigma`.", "",
         p_cmp.round(3).to_markdown(), "",
         "Share of truths (0-1) whose plan includes each candidate test, for the three focus cases:", "",
         choice.round(3).to_markdown(index=False), "",
         "## C. Coverage after carrying out the plan", "",
         "The planned tests are executed on the same truth (log-normal noise with the truth's sigma, seed stream "
         "[SEED, k, 77]); the app is run again with those results (budget 0). `with_results` = the planned "
         "measurements are used; `flushes_only` = the same flushes happen but are not sampled. The target is the "
         "day-57 72-h value after the six tests and the planned tests (the app's own forecast target).", "",
         after.round(3).to_markdown(), "", ctrl_plan_txt, "",
         "Paired 90% coverage after the plan (`with_results`), option off against option on:", "",
         a_paired.round(3).to_markdown(), "",
         "## C. All after-plan rows", "", a_agg.round(3).to_markdown(index=False), "",
         "## Run time", "",
         "Clean single-process timing of one `custom_analyze` call on a noise_2x truth (the six L19 tests; "
         "median of 5 calls at budget 0, 3 calls at budget 3), option off and on.", "",
         pd.DataFrame([
             {"analysis": "forecast only (budget 0)", "off_ms": mins("off_budget0_ms"), "on_ms": mins("on_budget0_ms")},
             {"analysis": "forecast + sampling plan (budget 3)", "off_ms": mins("off_budget3_ms"), "on_ms": mins("on_budget3_ms")},
         ]).round(1).to_markdown(index=False), "",
         "## How to read", "",
         "- The option adds one extra fit pass (a first fit with sigma = 0.15, the residual estimate, then a fit "
         "with the raised sigma). It does not change the 300x90 scenario ensemble or the physics.",
         "- The estimate comes from at most 6 residuals, and censored (non-detect) results carry no residual. With "
         "fewer than 3 detected results the assumed sigma stays. It can only raise sigma.",
         "- The plan change depends on how much the data raise sigma: in the control case sigma usually stays at "
         "0.15 (same plan fraction: " + same3 + "), so the picked tests mostly do not change; when lab noise or "
         "model mismatch raises sigma, the expected gain of each candidate is scored under the higher noise, and "
         "the picked tests can change.",
         "- Higher sigma raises the plan's expected remaining forecast variance (`mean_current_objective`) and "
         "changes the expected reduction. That is the plan being honest about the noise; it does not by itself "
         "make a test more or less informative in the real world.",
         "- After the plan, the target value is the day-57 72-h first draw after the six tests and the planned "
         "tests; the planned results are fresh simulated draws, so some truths gain or lose coverage by chance.",
         "- The small control drop after the plan (flushes only 0.90 -> 0.84 with results at 100 truths) is mostly "
         "sampling noise and the resolution of the fixed 300x90 ensemble: with 500 control truths and the flag off, "
         "90% coverage is 0.890 (flushes only) -> 0.856 (results), and 900x270 / 1800x540 ensembles on the same "
         "data give 0.874 / 0.872. The target, the expected-variance objective, one-test-only plans (0.895) and "
         "8-h tests are not the cause (`results/plan_control_drop.md`).",
         "- All numbers are simulated, not field or lab evidence.", ""]
    (out / "adaptive_sigma_option.md").write_text("\n".join(L) + "\n")
    print(cmp.round(3).to_string())
    print(paired.round(3).to_string())
    print(p_cmp.round(3).to_string())
    print(choice.round(3).to_string())
    print(after.round(3).to_string())
    print(runtime)
    print(f"done in {rt:.0f} s")


if __name__ == "__main__":
    main()
