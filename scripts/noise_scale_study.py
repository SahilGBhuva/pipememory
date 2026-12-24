"""Does estimating the noise scale, or heavier tails, fix the L19 2x-noise under-coverage?

Experiment for option 2 of the L19 write-up (results/mismatch_coverage.md): under 2x lab noise (true
log-noise SD 0.30 while the fit assumes 0.15) the default 90% interval covers 0.63 instead of 0.90.
This script compares small candidates on the SAME cases, truths, data and seed as the L19 study
(`scripts/mismatch_coverage.py`: seed 20261212, 100 in-prior truths per scenario, initial 72-h test plus five
evenly spaced 72-h tests over days 3-48, target = 72-h stagnation on day 57) using the default ensemble
(one structure, n_phys=300, n_conc=90, the app's model). **All truths SIMULATED [SYN].**

Versions (all behind flags; the engine default is unchanged):
  default                   : normal likelihood, sigma = 0.15 (current engine)
  residual_sigma            : normal likelihood, sigma estimated from the residuals of a first fit and refit
                              (`update(..., adaptive_sigma=True)`)
  student_t4                : Student-t likelihood, df=4, scale sigma = 0.15 (`update(..., likelihood="student_t")`)
  student_t4_residual_sigma : Student-t df=4 with the residual-estimated sigma
  sigma_x1.5, sigma_x2      : reference only: normal likelihood with sigma inflated 1.5x / 2x

Reported: coverage of the 90% interval (plus 50/80/95% and width), mean sigma used, warning rate, and run time
per analysis. All seven L19 scenarios are run; the report highlights well_specified (control), noise_2x and
flow_between.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from mismatch_coverage import N_TRUTHS, SCENARIOS, SEED, interval_coverage, make_truth  # noqa: E402
from src.inference.ensemble import Prior, build_ensemble, update  # noqa: E402
from src.optimization.design import baseline_uniform  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402

VERSIONS = ("default", "residual_sigma", "student_t4", "student_t4_residual_sigma", "sigma_x1.5", "sigma_x2")
FOCUS = ("well_specified", "noise_2x", "flow_between")
_ENS: dict = {}


def _default_ensemble():
    if not _ENS:
        _ENS["default"] = build_ensemble(bm.GEOM_ASSUMED, Prior(), n_phys=300, n_conc=90, seed=SEED)
    return _ENS["default"]


def fit(version: str, ens, obs):
    """Run one version of the fit. Only the noise model / sigma differs; the ensemble and data are shared."""
    if version == "default":
        return update(ens, obs, bm.SIGMA)
    if version == "residual_sigma":
        return update(ens, obs, bm.SIGMA, adaptive_sigma=True)
    if version == "student_t4":
        return update(ens, obs, bm.SIGMA, likelihood="student_t", df=4.0)
    if version == "student_t4_residual_sigma":
        return update(ens, obs, bm.SIGMA, likelihood="student_t", df=4.0, adaptive_sigma=True)
    if version == "sigma_x1.5":
        return update(ens, obs, bm.SIGMA * 1.5)
    if version == "sigma_x2":
        return update(ens, obs, bm.SIGMA * 2.0)
    raise ValueError(version)


def _fresh(base):
    from copy import copy
    e = copy(base)
    e.log_w = np.zeros_like(base.log_w)
    e.observations = []
    return e


def run(args):
    k, scenario = args
    prior = Prior()
    rng = np.random.default_rng([SEED, k, 0])
    tr = make_truth(bm.draw_truth(rng, "in_prior", prior), scenario)
    tests = [bm.INITIAL] + baseline_uniform(bm.candidate_tests(48.0), 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    base = _default_ensemble()
    rows = []
    for version in VERSIONS:
        ens = _fresh(base)
        t0 = time.perf_counter()
        d = fit(version, ens, obs)
        m = interval_coverage(ens, tests, chain)
        dt = time.perf_counter() - t0
        rows.append(dict(truth=k, scenario=scenario, version=version, sigma_used=float(d.sigma_used),
                         mismatch_flag=d.mismatch, ess=float(d.ess),
                         fit_plus_eval_s=float(dt), **m))
    return rows


def benchmark_runtime(reps: int = 5) -> dict:
    """Clean single-process timing (ms per fit + interval evaluation) on one noise_2x truth."""
    prior = Prior()
    tr = make_truth(bm.draw_truth(np.random.default_rng([SEED, 0, 0]), "in_prior", prior), "noise_2x")
    tests = [bm.INITIAL] + baseline_uniform(bm.candidate_tests(48.0), 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, 0, 99])
    obs = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    base = _default_ensemble()
    out = {}
    for version in VERSIONS:
        times = []
        for _ in range(reps):
            ens = _fresh(base)
            t0 = time.perf_counter()
            fit(version, ens, obs)
            interval_coverage(ens, tests, chain)
            times.append(time.perf_counter() - t0)
        out[version] = 1000.0 * float(np.median(times))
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
    df.to_csv(out / "noise_scale_study_rows.csv", index=False)
    agg = df.groupby(["scenario", "version"]).agg(
        n=("truth", "size"), covered50=("covered50", "mean"), covered80=("covered80", "mean"),
        covered90=("covered90", "mean"), covered95=("covered95", "mean"),
        mean_width90_log=("width90_log", "mean"), mean_sigma_used=("sigma_used", "mean"),
        mismatch_flag=("mismatch_flag", "mean"), mean_ess=("ess", "mean"),
        mean_abs_err_log_qoi=("abs_err_log_qoi", "mean")).reset_index()
    rt = time.time() - t0
    (out / "noise_scale_study.json").write_text(json.dumps(
        dict(aggregate=agg.to_dict(orient="records"), runtime_s=rt, seed=SEED,
             n_truths=N_TRUTHS, versions=list(VERSIONS), focus=list(FOCUS), scenarios=SCENARIOS,
             runtime_ms_per_version=runtime), indent=1, default=float))
    key = agg[agg.scenario.isin(FOCUS)].pivot(index="version", columns="scenario", values="covered90").reindex(VERSIONS)
    w = agg[agg.scenario.isin(FOCUS)].pivot(index="version", columns="scenario", values="mean_width90_log").reindex(VERSIONS)
    sig = agg[agg.scenario.isin(FOCUS)].pivot(index="version", columns="scenario", values="mean_sigma_used").reindex(VERSIONS)
    main_tbl = pd.DataFrame({
        "version": VERSIONS,
        "control_cov90": key["well_specified"].values, "noise_cov90": key["noise_2x"].values,
        "flow_cov90": key["flow_between"].values,
        "control_width90_log": w["well_specified"].values, "noise_width90_log": w["noise_2x"].values,
        "flow_width90_log": w["flow_between"].values,
        "mean_sigma_noise": sig["noise_2x"].values, "ms_per_analysis": [runtime[v] for v in VERSIONS],
    })
    L = ["# Noise scale and heavier tails: does option 2 of L19 fix the 2x-noise under-coverage?", "",
         f"Generated by `scripts/noise_scale_study.py` (seed {SEED}, {N_TRUTHS} truths per scenario, runtime "
         f"{rt:.0f} s). **All truths simulated [SYN].**", "",
         "> **Adaptive sigma note:** this is the earlier engine-level experiment. Its `residual_sigma` and "
         "`student_t4_residual_sigma` rows use the in-sample residual SD (2x noise 0.63 -> 0.78). The current "
         "wired `adaptive_sigma` option uses leave-one-out residuals (`results/noise_case_study.md`); final "
         "matrix coverage (`results/summary_matrix.json`): control 0.88 -> 0.90, 2x noise 0.63 -> 0.85, "
         "flowing use 0.27 -> 0.76, all five 0.37 -> 0.78. The `default` rows match the final matrix defaults.", "",
         "## What this measures", "",
         "Follow-up to `results/mismatch_coverage.md` (L19). The default model assumes a log-noise SD of 0.15, "
         "so when the 2x lab noise is real (SD 0.30) its 90% interval covers only 0.63 instead of 0.90. This is "
         "an experiment: every candidate runs behind an engine flag (`update(..., likelihood=..., "
         "adaptive_sigma=...)`); the engine default is unchanged. Same cases, truths, data and seed as the L19 "
         "study, default ensemble (one structure, n_phys=300, n_conc=90).", "",
         "| version | what it does |", "|---|---|",
         "| `default` | normal likelihood, sigma = 0.15 (the current engine) |",
         "| `residual_sigma` | normal likelihood; sigma estimated as the sample SD of the residuals of a first fit (detected results only, at least 3) and the fit repeated; never below 0.15 |",
         "| `student_t4` | Student-t likelihood, df=4, scale sigma = 0.15 |",
         "| `student_t4_residual_sigma` | Student-t df=4 with the residual-estimated sigma |",
         "| `sigma_x1.5`, `sigma_x2` | reference only: normal likelihood with sigma inflated 1.5x / 2x |", "",
         "## The three focus cases", "",
         "Empirical coverage of the 90% forecast interval and mean log width of that interval; "
         "`ms_per_analysis` is a clean single-process timing of one fit + interval evaluation on a noise_2x "
         "truth (median of 5).", "", main_tbl.round(3).to_markdown(index=False), "",
         "## All scenarios", "", agg.round(3).to_markdown(index=False), "",
         "## How to read", "",
         "- The control case (`well_specified`), the `noise_2x` case and `flow_between` are rows of the same "
         "100 paired truths per scenario as `results/mismatch_coverage.md`.",
         "- A candidate that fixes the noise case must not lower the control case's coverage; watch its width "
         "and sigma there too.",
         "- The residual sigma is estimated from at most 6 observations, so it is noisy, and it can only raise "
         "sigma (never lower it). Fewer than 3 detected results leave the assumed sigma unchanged.",
         "- `student_t4` changes the likelihood shape only; the `sigma_x1.5`/`sigma_x2` rows show what a plain "
         "inflation of the assumed sigma would do to the control case as a reference.",
         "- All numbers are simulated, not lab or field evidence.", ""]
    (out / "noise_scale_study.md").write_text("\n".join(L) + "\n")
    print(main_tbl.round(3).to_string())
    print(agg.round(3).to_string())
    print(f"done in {rt:.0f} s")


if __name__ == "__main__":
    main()
