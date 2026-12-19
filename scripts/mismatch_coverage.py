"""Where do the forecast intervals under-cover when the model is wrong? (limitation L19)

Benchmark v2 measured 90% coverage 0.84-0.92 in-prior but 0.00-0.23 per strategy under its mismatch
regime (results/benchmark_v2_analysis.md). That regime changes five things at once: wall 0.5 cm instead of
the 0.308 cm assumed, a sealed outer wall, batch exposure, flowing clean water between tests, and 2x the
log-noise. This script decomposes it, using the method of scripts/structural_uncertainty.py (same seed,
100 simulated truths per scenario, same data: the initial 72-h test plus five evenly spaced 72-h tests over
days 3-48; target = 72-h stagnation on day 57).

Each scenario starts from the SAME in-prior truth (truth k of the benchmark, rng seed [SEED, k, 0]) and
changes one thing:

  well_specified   control: no change
  wall_thicker     pipe wall 0.5 cm (x1.62 the 0.308 cm assumed wall)
  sealed_outer     outer wall sealed (noflux) instead of the paper's outer sink
  batch_exposure   wall loaded by a batch soak instead of water held at the exposure concentration
  flow_between     clean water flows between tests instead of the line staying stagnant
  noise_2x         observed log-noise 2x (sigma 0.30) while the fit still assumes 0.15
  mismatch_all     all five together (the benchmark's mismatch regime)

Two ensembles see the same data:
  default    : one structure (held exposure, outer sink, nominal wall), n_phys=300  [what the app uses]
  structural : equal-weight mixture of the 7 default structures (DEFAULT_STRUCTURES), 150 draws each
               [an existing engine option, not the app default]

Reported: empirical coverage of the 50/80/90/95% forecast intervals (the stated level), mean width,
bias and absolute log error of the forecast median, and warning flags. **All truths SIMULATED [SYN].**
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import (Prior, build_ensemble, build_structural_ensemble,  # noqa: E402
                                    update, weighted_quantiles)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.physics.pipe_wall import PipeGeometry  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402

SEED, N_TRUTHS = 20261212, 100
LEVELS = (0.50, 0.80, 0.90, 0.95)
SCENARIOS = {
    "well_specified": "control: no change",
    "wall_thicker": "pipe wall 0.5 cm (x1.62 the assumed 0.308 cm)",
    "sealed_outer": "outer wall sealed (noflux), not the paper's sink",
    "batch_exposure": "batch soak, not exposure held at C_exp",
    "flow_between": "clean water flows between tests, not stagnant",
    "noise_2x": "log-noise sigma 0.30, fit still assumes 0.15",
    "mismatch_all": "all five changes (the benchmark's mismatch regime)",
}
_ENS: dict = {}


def _ensembles() -> dict:
    """Build the two ensembles once per worker process (they do not depend on the truth or data)."""
    if not _ENS:
        prior = Prior()
        _ENS["default"] = build_ensemble(bm.GEOM_ASSUMED, prior, n_phys=300, n_conc=90, seed=SEED)
        _ENS["structural"] = build_structural_ensemble(bm.GEOM_ASSUMED, prior, n_phys_per=150, n_conc=90,
                                                       seed=SEED)
    return _ENS


def _fresh(ens):
    e = copy(ens)
    e.log_w = np.zeros_like(ens.log_w)
    e.observations = []
    return e


def make_truth(tr: bm.Truth, scenario: str) -> bm.Truth:
    if scenario == "well_specified":
        return tr
    if scenario == "wall_thicker":
        return replace(tr, geometry=PipeGeometry(tr.geometry.inner_radius_cm, 0.5))
    if scenario == "sealed_outer":
        return replace(tr, outer_bc="noflux")
    if scenario == "batch_exposure":
        return replace(tr, exposure_mode="batch")
    if scenario == "flow_between":
        return replace(tr, between="flow")
    if scenario == "noise_2x":
        return replace(tr, sigma=2 * bm.SIGMA)
    if scenario == "mismatch_all":
        return replace(tr, geometry=PipeGeometry(tr.geometry.inner_radius_cm, 0.5), outer_bc="noflux",
                       exposure_mode="batch", sigma=2 * bm.SIGMA, between="flow")
    raise ValueError(scenario)


def interval_coverage(ens, tests, chain) -> dict:
    """Empirical coverage of the 50/80/90/95% forecast intervals and the error of the forecast median."""
    w = ens.weights()
    p = ens.predict(list(tests) + bm.EVALS)[:, :, -1]
    tq = chain[bm.QOI]
    lg = lambda x: np.log(max(float(x), bm.QOI_FLOOR))
    out = {}
    for lvl in LEVELS:
        a = (1.0 - lvl) / 2.0
        lo, hi = weighted_quantiles(p, w, (a, 1.0 - a))
        out[f"covered{int(round(lvl * 100))}"] = bool(lo <= tq <= hi)
        if lvl == 0.90:
            out["width90_log"] = float(lg(hi) - lg(lo))
    q50 = float(weighted_quantiles(p, w, [0.5])[0])
    out["abs_err_log_qoi"] = float(abs(lg(q50) - lg(tq)))
    out["signed_log_err"] = float(lg(q50) - lg(tq))
    return out


def run(args):
    k, scenario = args
    prior = Prior()
    rng = np.random.default_rng([SEED, k, 0])  # truth k of the in-prior benchmark set, shared by all scenarios
    tr = make_truth(bm.draw_truth(rng, "in_prior", prior), scenario)
    cands = bm.candidate_tests(48.0)
    tests = [bm.INITIAL] + baseline_uniform(cands, 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    rows = []
    for name, base in _ensembles().items():
        ens = _fresh(base)
        d = update(ens, obs, bm.SIGMA)
        r = dict(truth=k, scenario=scenario, ensemble=name, mismatch_flag=d.mismatch,
                 structure_flag=any(w.startswith("STRUCTURE") for w in d.warnings),
                 range_flag=any("edge of the" in w for w in d.warnings), ess=float(d.ess))
        r["any_flag"] = r["mismatch_flag"] or r["structure_flag"] or r["range_flag"]
        r.update(interval_coverage(ens, tests, chain))
        rows.append(r)
    return rows


def main():
    t0 = time.time()
    jobs = [(k, sc) for sc in SCENARIOS for k in range(N_TRUTHS)]
    rows = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run, jobs, chunksize=8):
            rows.extend(r)
    df = pd.DataFrame(rows)
    out = ROOT / "results"
    df.to_csv(out / "mismatch_coverage_rows.csv", index=False)
    order = ["scenario", "ensemble"]
    agg = df.groupby(order).agg(
        n=("truth", "size"), covered50=("covered50", "mean"), covered80=("covered80", "mean"),
        covered90=("covered90", "mean"), covered95=("covered95", "mean"),
        mean_width90_log=("width90_log", "mean"), mean_signed_log_err=("signed_log_err", "mean"),
        mean_abs_err_log_qoi=("abs_err_log_qoi", "mean"), mismatch_flag=("mismatch_flag", "mean"),
        structure_flag=("structure_flag", "mean"), any_flag=("any_flag", "mean"),
        mean_ess=("ess", "mean")).reset_index()
    cal = df.groupby(order + ["any_flag"]).agg(n=("truth", "size"), covered90=("covered90", "mean")).reset_index()
    rt = time.time() - t0
    (out / "mismatch_coverage.json").write_text(json.dumps(
        dict(aggregate=agg.to_dict(orient="records"), coverage_by_flag=cal.to_dict(orient="records"),
             runtime_s=rt, seed=SEED, n_truths=N_TRUTHS, scenarios=SCENARIOS), indent=1, default=float))
    levels = pd.DataFrame({
        "scenario": agg.scenario, "ensemble": agg.ensemble,
        "stated_50": 0.50, "got_50": agg.covered50, "stated_80": 0.80, "got_80": agg.covered80,
        "stated_90": 0.90, "got_90": agg.covered90, "stated_95": 0.95, "got_95": agg.covered95,
    })
    gap = pd.DataFrame({
        "scenario": agg.scenario, "ensemble": agg.ensemble,
        "gap_50": agg.covered50 - 0.50, "gap_80": agg.covered80 - 0.80,
        "gap_90": agg.covered90 - 0.90, "gap_95": agg.covered95 - 0.95,
        "width90_log": agg.mean_width90_log, "bias_log": agg.mean_signed_log_err,
        "abs_err_log": agg.mean_abs_err_log_qoi, "mismatch_flag": agg.mismatch_flag,
        "any_flag": agg.any_flag,
    })
    L = ["# Where the forecast intervals under-cover when the model is wrong (L19)", "",
         f"Generated by `scripts/mismatch_coverage.py` (seed {SEED}, {N_TRUTHS} truths per scenario, runtime "
         f"{rt:.0f} s). **All truths simulated [SYN].**", "",
         "## What this measures", "",
         "Benchmark v2 measured 90% coverage of 0.84-0.92 when the model is right, but 0.00-0.23 per strategy "
         "under its mismatch regime (`results/benchmark_v2_analysis.md`). That regime changes five things at "
         "once, so this study changes **one thing at a time**, starting from the same in-prior truth for each "
         "truth index k. Same method and seed as `results/structural_uncertainty.md`: 100 simulated truths per "
         "scenario; data = initial 72-h test plus five evenly spaced 72-h tests over days 3-48; target = 72-h "
         "stagnation on day 57. Two ensembles see the same data:", "",
         "| ensemble | what it is |", "|---|---|",
         "| `default` | one structure (held exposure, outer sink, nominal wall), n_phys=300. **This is what the app uses.** |",
         "| `structural` | equal-weight mixture of the 7 default structures (`DEFAULT_STRUCTURES`: batch, sealed outer wall, wall x0.6 and x1.6, combined, flowing use), 150 draws each. **An existing engine option, not the app default.** |", "",
         "| scenario | change from the well-specified control |", "|---|---|"]
    L += [f"| `{k}` | {v} |" for k, v in SCENARIOS.items()]
    L += ["", "## Coverage at the stated level", "",
          "Empirical coverage of the 50/80/90/95% forecast intervals (nominal level = the stated level) and "
          "the gap (got minus stated) at 90%. `width90_log` is the mean log width of the 90% interval; "
          "`bias_log` is the mean signed log error of the forecast median (positive = the forecast is too "
          "high); `mismatch_flag` / `any_flag` are the fraction of truths where the warning fired.", "",
          levels.merge(gap[["scenario", "ensemble", "gap_90"]], on=order).round(3).to_markdown(index=False), "",
          "## Gaps and errors by scenario", "", gap.round(3).to_markdown(index=False), "",
          "## Coverage when a warning fired vs when none fired", "",
          "`any_flag` = mismatch, structure or out-of-range warning. A high coverage in a flagged group "
          "means the warning was raised; it does not mean the forecast was usable.", "",
          cal.round(3).to_markdown(index=False), "",
          "## How to read", "",
          "- Every scenario starts from the same in-prior truth, so the differences from `well_specified` "
          "come from the one change named in the scenario.",
          "- `mismatch_all` applies the five changes together, like the benchmark's mismatch regime, but it is "
          "drawn with the in-prior truth stream (`rng [SEED, k, 0]`) so the rows are paired; the benchmark's "
          "own mismatch-regime rows use a different truth stream and are in `results/benchmark_rows.csv`.",
          "- The `structural` ensemble contains structures close to `sealed_outer`, `batch_exposure`, "
          "`flow_between` and `wall_thicker` (x1.62 is near the x1.6 member). Any gain of `structural` on those "
          "rows is partly an in-set result; `noise_2x` has no matching structure.",
          "- All numbers are simulated, not field or lab evidence.", ""]
    (out / "mismatch_coverage.md").write_text("\n".join(L) + "\n")
    print(agg.round(3).to_string())
    print(cal.round(3).to_string())
    print(f"done in {rt:.0f} s")


if __name__ == "__main__":
    main()
