"""Why does the flowing-use case under-cover, and which flow-profile fix helps? (L19 flow follow-up)

In the L19 study (`scripts/mismatch_coverage.py`) the flowing-use scenario `flow_between` has the same truth
and data as the control except that the line is in normal use between tests: clean water flows (inner water
held at 0) for every gap between tests instead of the line standing stagnant. The default inference model
assumes stagnant gaps, so the 90% interval covers only 0.27 of the truths (0.38 with the larger 900x270
ensemble, 0.72 with both the larger ensemble and the noisy-sigma option). This script asks WHY and tests
candidate fixes, in the study path only.

Truth shapes (all 100 in-prior truths k = 0..99, seed 20261212, same six tests and noise stream as L19; all
truths SIMULATED [SYN]). The flow is always BETWEEN tests: each test itself is a 72-h stagnant first draw.
The pipe solver has no flow-rate parameter; a flow event is clean water held at 0 for a chosen duration.

  stagnant     control: every gap stagnant (the paper's validated condition).
  flow_steady  every gap fully flowing (the existing L19 `flow_between` truth).
  flow_stop    every gap: flowing for the first half, then stagnant (use stops part-way through the gap).
  flow_start   every gap: stagnant for the first half, then flowing (use starts part-way through the gap).
  flow_ramp    the flowing fraction of each gap rises from 0.20 by +0.15 per positive gap, capped at 1
               (0.20, 0.35, 0.50, 0.65, 0.80, ...). A true rate ramp cannot be represented by the solver;
               this is an approximate ramp in flowing TIME.

Models compared (same geometry, prior and seed; n_cells 30; small = 300 physics x 90 levels, large = 900 x
270, the app's two ensemble sizes):
  default            one structure: stagnant gaps.
  flow_oracle        one structure: full-gap flow (reference: correct shape for flow_steady; not a product fix).
  flow_mix           two equal structures: stagnant gaps + full-gap flow.
  flow_frac_only     one ensemble, each history has a continuous flowing fraction f ~ U(0,1) of every gap,
                     applied at the END of the gap (stagnant first, then f*dt flowing), estimated from data.
  flow_stag_frac     two equal structures: stagnant gaps + continuous fraction f ~ U(0,1) (as above).
  flow_mix3          three equal structures: stagnant gaps + full-gap flow + continuous fraction f ~ U(0,1).

Options off/on: the other two app options are `adaptive_sigma` (estimated lab noise; engine flag
`adaptive_sigma=True`) and the larger ensemble (small vs large). On the two main scenarios (stagnant control
and flow_steady) every model x size is run with adaptive_sigma off and on. On the three extra flow shapes the
models are run with adaptive_sigma off only (fixed sigma 0.15) to keep the shape comparison clean and fast.

Metrics: empirical 50/90% coverage, mean log-width of the 90% interval (above QOI_FLOOR = 0.05 ug/L), bias
(mean signed log error of the forecast median), mean absolute log error, error SD, width a calibrated
Gaussian interval would need (2 x 1.645 x error SD), width / implied width, re-centred 90% coverage (the
interval shifted by the group's mean bias - tests width separate from centre error), width-only 90% coverage
(|log error| <= half the interval width - an interval of the same width centred on the truth), misses below
/ above, chi-square, model-mismatch share and ESS. **All truths and observations are simulated [SYN].**

Run: `.venv/bin/python scripts/flow_case_study.py` (about 4-6 min, 4 worker processes) or
`.venv/bin/python scripts/flow_case_study.py --reuse` to rebuild the report from `_rows.csv`.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from mismatch_coverage import N_TRUTHS, SEED  # noqa: E402
from src.inference.ensemble import (Prior, build_ensemble, build_structural_ensemble,  # noqa: E402
                                    structure_posterior, update, weighted_quantiles)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.physics.pipe_wall import PipeState, WallModel, cm2s_to_cm2day  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402

OUT = ROOT / "results"
STEM = "flow_case_study"
SHAPES = ("stagnant", "flow_steady", "flow_stop", "flow_start", "flow_ramp")
SHAPE_DESC = {
    "stagnant": "control, every gap stagnant (validated condition)",
    "flow_steady": "every gap fully flowing (L19 flow_between)",
    "flow_stop": "flowing first half of each gap, then stagnant (use stops part-way)",
    "flow_start": "stagnant first half of each gap, then flowing (use starts part-way)",
    "flow_ramp": "flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1)",
}
SIZE_LABEL = {"small": "300x90", "large": "900x270"}
MODEL_ORDER = ("default", "flow_oracle", "flow_mix", "flow_frac_only", "flow_stag_frac", "flow_mix3")
MODEL_LABEL = {
    "default": "default (stagnant gaps)",
    "flow_oracle": "oracle: full-gap flow only",
    "flow_mix": "flow_mix: stagnant + full-gap flow",
    "flow_frac_only": "flow_frac_only: uniform flow fraction f (no stagnant point)",
    "flow_stag_frac": "flow_stag_frac: stagnant + uniform flow fraction f",
    "flow_mix3": "flow_mix3: stagnant + full-gap flow + uniform flow fraction f",
}
MODEL_SHORT = {"default": "default", "flow_oracle": "oracle", "flow_mix": "flow_mix",
               "flow_frac_only": "flow_frac_only", "flow_stag_frac": "flow_stag_frac",
               "flow_mix3": "flow_mix3"}
RAMP_START, RAMP_STEP = 0.20, 0.15

STAG = dict(name="stagnant gaps (default)", mode="held", outer_bc="sink", wall_factor=1.0)
FULL = dict(name="full-gap flowing use between tests", mode="held", outer_bc="sink", wall_factor=1.0,
            between="flow")
PART = dict(name="partial flowing use between tests (fraction f of each gap, flow at end)", mode="held",
            outer_bc="sink", wall_factor=1.0, flow_fraction_range=(0.0, 1.0), flow_order="last")

_SPECS = {
    "small": {"total": 300, "conc": 90},
    "large": {"total": 900, "conc": 270},
}


def _lg(x):
    return math.log(max(float(x), bm.QOI_FLOOR))


def _structure_chain(tr: bm.Truth, schedule, shape: str) -> dict:
    """Exact chained truth simulation with the chosen flow-profile shape in the gaps between tests."""
    m = WallModel(tr.geometry, cm2s_to_cm2day(tr.D_cm2_s), tr.K, n_cells=40, grid_stretch=1.5,
                  outer_bc=tr.outer_bc)
    s = PipeState(m)
    if tr.exposure_mode == "held":
        s.expose(tr.C_exp, tr.T_exp)
    else:
        s.expose_batch(tr.C_exp, tr.T_exp)
    s.flush()
    out, t, gap_i = {}, 0.0, 0
    for x in sorted(schedule, key=lambda z: z.t_start):
        if x.t_start < t - 1e-9:
            raise ValueError("Overlapping tests in truth chain.")
        if x.t_start > t:
            gap = x.t_start - t
            if shape == "stagnant":
                s.stagnate(gap)
            elif shape == "flow_steady":
                s.expose(0.0, gap)
            elif shape == "flow_stop":
                s.expose(0.0, gap / 2.0)
                s.stagnate(gap / 2.0)
            elif shape == "flow_start":
                s.stagnate(gap / 2.0)
                s.expose(0.0, gap / 2.0)
            elif shape == "flow_ramp":
                f = min(1.0, RAMP_START + RAMP_STEP * gap_i)
                s.expose(0.0, gap * f)
                s.stagnate(gap * (1.0 - f))
                gap_i += 1
            else:
                raise ValueError(shape)
        s.flush()
        s.stagnate(x.tau)
        out[x] = s.Cw
        t = x.t_sample
    return out


def truth_for_shape(k: int, shape: str):
    """Same truth k, tests and noise stream as L19 (`scripts/adaptive_sigma_option._truth_and_rows`)."""
    prior = Prior()
    rng = np.random.default_rng([SEED, k, 0])
    tr = bm.draw_truth(rng, "in_prior", prior)
    if shape in ("flow_steady", "flow_stop", "flow_start", "flow_ramp"):
        tr = bm.Truth(tr.D_cm2_s, tr.K, tr.T_exp, tr.C_exp, tr.geometry, tr.outer_bc, tr.exposure_mode,
                      tr.sigma, tr.regime, "flow")
    tests = [bm.INITIAL] + baseline_uniform(bm.candidate_tests(48.0), 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = _structure_chain(tr, tests + bm.EVALS, shape)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for tst in tests:
        y = chain[tst] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((tst, None if y < bm.DL else float(y), bm.DL))
    return tests, obs, float(chain[bm.QOI])


def _fresh(ens):
    c = copy(ens)
    c.log_w = np.zeros_like(ens.log_w)
    c.observations = []
    return c


_MODELS: dict = {}


def _models():
    """Build every model once per worker process (they do not depend on the truth or data)."""
    if _MODELS:
        return _MODELS
    G, pr = bm.GEOM_ASSUMED, Prior()

    def add(name, size, ens):
        _MODELS[(name, size)] = (ens, {
            "n_phys": int(ens.n_phys),
            "n_conc": int(ens.conc.size),
            "structures": list(ens.struct_names) if ens.struct is not None else None,
        })

    for size, sp in _SPECS.items():
        tot, conc = sp["total"], sp["conc"]
        add("default", size, build_ensemble(G, pr, n_phys=tot, n_conc=conc, seed=SEED))
        add("flow_mix", size, build_structural_ensemble(G, pr, structures=[STAG, FULL],
                                                         n_phys_per=tot // 2, n_conc=conc, seed=SEED))
        add("flow_frac_only", size, build_ensemble(G, pr, n_phys=tot, n_conc=conc, seed=SEED,
                                                   flow_fraction_range=(0.0, 1.0), flow_order="last"))
        add("flow_stag_frac", size, build_structural_ensemble(G, pr, structures=[STAG, PART],
                                                               n_phys_per=tot // 2, n_conc=conc, seed=SEED))
        add("flow_mix3", size, build_structural_ensemble(G, pr, structures=[STAG, FULL, PART],
                                                          n_phys_per=tot // 3, n_conc=conc, seed=SEED))
    add("flow_oracle", "small", build_ensemble(G, pr, n_phys=300, n_conc=90, seed=SEED, between="flow"))
    return _MODELS


def _model_size_keys(shape: str):
    """Every (model, size) evaluated for this truth shape."""
    sizes = ("small", "large") if shape in ("stagnant", "flow_steady") else ("small", "large")
    keys = []
    for size in sizes:
        for name in MODEL_ORDER:
            if name == "flow_oracle" and size == "large":
                continue
            keys.append((name, size))
    return keys


def _flags_for(shape: str):
    return (False, True) if shape in ("stagnant", "flow_steady") else (False,)


def _fit_row(k, shape, tests, obs, tq, name, size, adaptive):
    ens0, meta = _models()[(name, size)]
    e = _fresh(ens0)
    d = update(e, obs, bm.SIGMA, adaptive_sigma=adaptive)
    w = e.weights()
    wp = w.sum(axis=1)
    P = e.predict(list(tests) + bm.EVALS)
    p = P[:, :, -1]
    q05, q25, q50, q75, q95 = [float(v) for v in weighted_quantiles(p, w, (0.05, 0.25, 0.5, 0.75, 0.95))]
    lq = lambda x: _lg(x)
    ltq, l05, l25, l50, l75, l95 = lq(tq), lq(q05), lq(q25), lq(q50), lq(q75), lq(q95)
    err = l50 - ltq
    width90 = l95 - l05
    width50 = l75 - l25
    sp = structure_posterior(e)
    p_stag = float(sum(v for nm, v in sp.items() if nm.startswith("stagnant"))) if sp else (
        1.0 if name == "default" else 0.0)
    p_full = float(sum(v for nm, v in sp.items() if nm.startswith("full-gap"))) if sp else (
        1.0 if name == "flow_oracle" else 0.0)
    p_part = float(sum(v for nm, v in sp.items() if nm.startswith("partial"))) if sp else 0.0
    if e.flow_frac is not None:
        f_eff = np.asarray(e.flow_frac, float)
    else:
        f_eff = np.where(np.asarray(e.flow, bool), 1.0, 0.0)
    est_f = float(wp @ f_eff)
    frac_cond = float("nan")
    if e.flow_frac is not None:
        if e.struct is None:
            num = float(wp @ np.asarray(e.flow_frac, float))
            den = float(wp.sum())
        else:
            idx = next((i for i, nm in enumerate(e.struct_names) if nm.startswith("partial")), None)
            sel = e.struct == idx if idx is not None else np.zeros(e.n_phys, bool)
            num = float(wp[sel] @ np.asarray(e.flow_frac, float)[sel])
            den = float(wp[sel].sum())
        if den > 1e-12:
            frac_cond = num / den
    return dict(
        truth=k, shape=shape, model=name, size=size, adaptive=bool(adaptive),
        covered50=bool(q25 <= tq <= q75), covered90=bool(q05 <= tq <= q95),
        below90=bool(q95 < tq), above90=bool(q05 > tq),
        log_tq=ltq, log_q05=l05, log_q25=l25, log_q50=l50, log_q75=l75, log_q95=l95,
        width50_log=width50, width90_log=width90, signed_log_err=err, abs_log_err=abs(err),
        sigma_used=float(d.sigma_used), sigma_raised=bool(d.sigma_used > bm.SIGMA + 1e-9),
        chi2=float(d.best_chi2), mismatch=bool(d.mismatch), ess=float(d.ess),
        p_stagnant=p_stag, p_full_flow=p_full, p_partial=p_part, est_flow_frac=est_f,
        frac_conditional_mean=frac_cond,
    )


def run_job(args):
    k, shape, adaptive = args
    tests, obs, tq = truth_for_shape(k, shape)
    rows = []
    for name, size in _model_size_keys(shape):
        rows.append(_fit_row(k, shape, tests, obs, tq, name, size, adaptive))
    return rows


# --------------------------------------------------------------------------- summaries / report
def _agg(g: pd.DataFrame) -> dict:
    n = len(g)
    width = g["width90_log"].to_numpy()
    err = g["signed_log_err"].to_numpy()
    bias = float(err.mean()) if n else float("nan")
    err_sd = float(err.std(ddof=1)) if n > 1 else float("nan")
    implied = 2.0 * 1.6448536269514722 * err_sd
    lq = g["log_tq"].to_numpy()
    rec = (g["log_q05"].to_numpy() - bias <= lq) & (lq <= g["log_q95"].to_numpy() - bias)
    width_only = np.abs(err) <= width / 2.0
    return dict(
        n=int(n),
        cov50=float(g["covered50"].mean()), cov90=float(g["covered90"].mean()),
        width50=float(g["width50_log"].mean()), width90=float(width.mean()),
        bias=bias, abs_err=float(np.abs(err).mean()), err_sd=err_sd,
        implied90=float(implied), width_over_implied=float(width.mean() / implied) if implied > 0 else float("nan"),
        recentred_cov90=float(rec.mean()), width_only_cov90=float(width_only.mean()),
        miss_below=float(g["below90"].mean()), miss_above=float(g["above90"].mean()),
        chi2=float(g["chi2"].mean()), mismatch=float(g["mismatch"].mean()), ess=float(g["ess"].mean()),
        sigma_used=float(g["sigma_used"].mean()), sigma_raised=float(g["sigma_raised"].mean()),
        est_flow_frac=float(g["est_flow_frac"].mean()),
        p_stagnant=float(g["p_stagnant"].mean()), p_full_flow=float(g["p_full_flow"].mean()),
        p_partial=float(g["p_partial"].mean()),
        frac_conditional_mean=float(g["frac_conditional_mean"].mean(skipna=True))
        if g["frac_conditional_mean"].notna().any() else float("nan"),
    )


def _meta():
    return dict(seed=SEED, n_truths=N_TRUTHS, shapes=SHAPE_DESC, ramp=dict(start=RAMP_START, step=RAMP_STEP),
                models=MODEL_LABEL, size_label=SIZE_LABEL,
                note="All truths and observations are simulated [SYN]. Flow is between tests; tests are "
                     "72-h stagnant first draws. No flow-rate parameter exists in the solver.")


def summarise(df: pd.DataFrame):
    out = {"diagnostics": {}, "candidates": {}, "shapes": {}}
    for shape in SHAPES:
        out["diagnostics"][shape] = {}
        for name in MODEL_ORDER:
            for size in ("small", "large"):
                g = df[(df["shape"] == shape) & (df["model"] == name) & (df["size"] == size) &
                       (~df["adaptive"])]
                if len(g):
                    out["diagnostics"][shape][f"{name}|{size}"] = _agg(g)
        out["shapes"][shape] = {}
        for name in MODEL_ORDER:
            for size in ("small", "large"):
                g = df[(df["shape"] == shape) & (df["model"] == name) & (df["size"] == size) &
                       (~df["adaptive"])]
                if len(g):
                    out["shapes"][shape][f"{name}|{size}"] = _agg(g)
    for shape in ("stagnant", "flow_steady"):
        out["candidates"][shape] = {}
        for name in MODEL_ORDER:
            for size in ("small", "large"):
                if name == "flow_oracle" and size == "large":
                    continue
                for flag in (False, True):
                    g = df[(df["shape"] == shape) & (df["model"] == name) & (df["size"] == size) &
                           (df["adaptive"] == flag)]
                    if len(g):
                        out["candidates"][shape][f"{name}|{size}|{'on' if flag else 'off'}"] = _agg(g)
    return out


def _f(x, n=2, sign=False):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "-"
    if n == 0:
        s = f"{x:.0f}"
    elif n == 1:
        s = f"{x:.1f}"
    else:
        s = f"{x:.2f}"
    if sign and x > 0:
        s = "+" + s
    return s


def _pct(x, n=0):
    return "-" if x is None or math.isnan(x) else f"{x * 100:.{n}f}%"


def _table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _diag_table(summary, shape, names, sizes=("small", "large")):
    rows = []
    for name in names:
        for size in sizes:
            m = summary["diagnostics"].get(shape, {}).get(f"{name}|{size}")
            if not m:
                continue
            rows.append([MODEL_LABEL[name], SIZE_LABEL[size], _f(m["cov90"]), _f(m["cov50"]),
                         _f(m["width90"]), _f(m["bias"], sign=True), _f(m["abs_err"]), _f(m["err_sd"]),
                         _f(m["width_over_implied"]), _f(m["recentred_cov90"]), _f(m["width_only_cov90"]),
                         f"{_pct(m['miss_below'])} / {_pct(m['miss_above'])}", _f(m["chi2"], 1),
                         _pct(m["mismatch"]), _f(m["ess"], 0)])
    return _table(["model", "ensemble", "cov90", "cov50", "width90", "bias", "abs err", "err SD",
                   "width/implied", "re-centred cov90", "width-only cov90", "miss low / high", "chi2",
                   "mismatch", "ESS"], rows)


def _cand_table(summary, shape):
    rows = []
    for name in MODEL_ORDER:
        for size in ("small", "large"):
            if name == "flow_oracle" and size == "large":
                continue
            for flag in ("off", "on"):
                m = summary["candidates"].get(shape, {}).get(f"{name}|{size}|{flag}")
                if not m:
                    continue
                post = f"{_f(m['est_flow_frac'])}; stag {_f(m['p_stagnant'])} / full {_f(m['p_full_flow'])} / part {_f(m['p_partial'])}"
                rows.append([MODEL_LABEL[name], SIZE_LABEL[size], flag, _f(m["cov90"]), _f(m["cov50"]),
                             _f(m["width90"]), _f(m["bias"], sign=True), _f(m["abs_err"]),
                             _f(m["width_over_implied"]), _pct(m["mismatch"]), _f(m["ess"], 0),
                             _pct(m["sigma_raised"]), post])
    return _table(["model", "ensemble", "sigma est.", "cov90", "cov50", "width90", "bias", "abs err",
                   "width/implied", "mismatch", "ESS", "sigma raised", "mean est. flow frac; structure weights"],
                  rows)


def _shape_table(summary, shape, names=("default", "flow_mix", "flow_stag_frac", "flow_mix3")):
    rows = []
    for name in names:
        for size in ("small", "large"):
            m = summary["shapes"].get(shape, {}).get(f"{name}|{size}")
            if not m:
                continue
            rows.append([SHAPE_DESC[shape], MODEL_LABEL[name], SIZE_LABEL[size], _f(m["cov90"]),
                         _f(m["width90"]), _f(m["abs_err"]), _f(m["bias"], sign=True),
                         _f(m["width_over_implied"]), _f(m["mismatch"]), _f(m["ess"], 0),
                         _f(m["est_flow_frac"])])
    return rows


def write_report(summary, df, elapsed=None):
    meta = _meta()
    lines = []
    A = lines.append
    A("# Flowing-use case: cause of under-coverage and candidate fixes (L19 flow follow-up)")
    A("")
    A("**All truths and observations in this report are simulated [SYN].** Seed 20261212, 100 in-prior truths "
      "(k = 0..99), the same six tests, noise stream, detection limit (0.5 ug/L, non-detects censored) and "
      "day-57 72-h target as the L19 study (`results/mismatch_coverage.md`).")
    A("")
    A("> **Adaptive sigma note:** the adaptive sigma on rows and the `sigma est.` on rows in this study use "
      "the earlier in-sample residual-SD estimator. The current wired `adaptive_sigma` option uses "
      "leave-one-out residuals (`results/noise_case_study.md`); final matrix coverage "
      "(`results/summary_matrix.json`): control 0.88 -> 0.90, 2x noise 0.63 -> 0.85, flowing use 0.27 -> "
      "0.76, all five 0.37 -> 0.78. The fixed-sigma rows are unchanged.")
    if elapsed:
        A(f"Run time: {elapsed:.0f} s. Rows: `results/{STEM}_rows.csv`; numbers: `results/{STEM}.json`.")
    A("")
    A("## 1. What is wrong with the flowing-use case")
    A("")
    A("In the L19 benchmark the flowing-use truth (`flow_between`) uses clean water between tests: before each "
      "test the pipe is flushed and then left stagnant for 72 h, and between one test and the next the line is in "
      "normal use (clean water flow, inner water held at 0) instead of standing stagnant. The default inference "
      "model assumes stagnant gaps. The pipe solver has no flow-rate parameter, so a flowing event is clean "
      "water held at 0 for a chosen time; the extra shapes vary WHEN flow occurs in each gap (first half, second "
      "half, or a rising fraction across gaps).")
    A("")
    A("### Default model across truth shapes (adaptive sigma off, fixed sigma 0.15)")
    A("")
    A(_diag_table(summary, "stagnant", ("default",)))
    A("")
    for shape in ("flow_steady", "flow_stop", "flow_start", "flow_ramp"):
        A(f"**{shape}** — {SHAPE_DESC[shape]}")
        A("")
        A(_diag_table(summary, shape, ("default", "flow_oracle"), sizes=("small",)))
        A("")
    A("Reading the table:")
    A("- `width/implied` compares the 90% interval width with the width a calibrated Gaussian interval would "
      "need for the observed error scatter (2 x 1.645 x error SD). About 1 is calibrated; far below 1 is too "
      "narrow.")
    A("- `re-centred cov90` shifts the interval by the group's mean bias, so it asks whether the width would "
      "cover if the centre were right. `width-only cov90` keeps the width and centres it on each truth; it "
      "measures width adequacy alone.")
    A("- `mismatch` is the engine's chi-square warning; `miss low / high` splits the 10% misses by side.")
    A("")
    A("### Cause (measured)")
    A("")
    def _g(shape, key):
        return summary["diagnostics"].get(shape, {}).get(key, {})
    c0 = _g("stagnant", "default|small")
    f0 = _g("flow_steady", "default|small")
    f9 = _g("flow_steady", "default|large")
    o0 = _g("flow_steady", "flow_oracle|small")
    d_on = summary["candidates"]["flow_steady"].get("default|small|on", {})
    d_on9 = summary["candidates"]["flow_steady"].get("default|large|on", {})
    A(f"- **The profile shape is the root cause.** The default model is calibrated on the stagnant control "
      f"(cov90 {_f(c0.get('cov90'))}, width {_f(c0.get('width90'))}, abs err {_f(c0.get('abs_err'))}, "
      f"width/implied {_f(c0.get('width_over_implied'))}, mismatch {_pct(c0.get('mismatch'))}, chi2 "
      f"{_f(c0.get('chi2'), 1)}). On full-gap flow (`flow_steady`) it fails: cov90 {_f(f0.get('cov90'))} "
      f"(cov50 {_f(f0.get('cov50'))}), width {_f(f0.get('width90'))} (control {_f(c0.get('width90'))}), abs "
      f"err {_f(f0.get('abs_err'))} (control {_f(c0.get('abs_err'))}), mismatch {_pct(f0.get('mismatch'))}, "
      f"chi2 {_f(f0.get('chi2'), 1)}. The larger 900x270 ensemble gives cov90 {_f(f9.get('cov90'))}, width "
      f"{_f(f9.get('width90'))}, abs err {_f(f9.get('abs_err'))}, mismatch {_pct(f9.get('mismatch'))}: more "
      f"draws do not repair a wrong profile.")
    A(f"- **Both centre and width are wrong.** On `flow_steady` the default model's signed errors are large "
      f"(error SD {_f(f0.get('err_sd'))} vs control {_f(c0.get('err_sd'))}; abs err {_f(f0.get('abs_err'))}), "
      f"and the interval is too narrow for them (width {_f(f0.get('width90'))} vs implied "
      f"{_f(f0.get('implied90'))}; width/implied {_f(f0.get('width_over_implied'))}). Re-centring the interval "
      f"on the mean bias barely helps (re-centred cov90 {_f(f0.get('recentred_cov90'))}); keeping the width and "
      f"centring it on each truth also fails (width-only cov90 {_f(f0.get('width_only_cov90'))}). Misses fall on "
      f"both sides ({_pct(f0.get('miss_below'))} below / {_pct(f0.get('miss_above'))} above): the wrong model is "
      f"over-confident, not just shifted.")
    A(f"- **Widening sigma hides the bias.** With the adaptive-sigma option on, default-model cov90 rises to "
      f"{_f(d_on.get('cov90'))} (300x90) / {_f(d_on9.get('cov90'))} (900x270) only because sigma jumps to about "
      f"{_f(d_on.get('sigma_used'))} and the width doubles to {_f(d_on.get('width90'))} / "
      f"{_f(d_on9.get('width90'))}; the median error gets no better (abs err {_f(d_on.get('abs_err'))} / "
      f"{_f(d_on9.get('abs_err'))}), width/implied stays {_f(d_on.get('width_over_implied'))} / "
      f"{_f(d_on9.get('width_over_implied'))}, and the mismatch flag never fires.")
    A(f"- **Fitting the shape fixes centre and width.** With the correct shape (`flow_oracle`, full-gap flow "
      f"assumed), the same data give cov90 {_f(o0.get('cov90'))}, width {_f(o0.get('width90'))}, abs err "
      f"{_f(o0.get('abs_err'))}, width/implied {_f(o0.get('width_over_implied'))}, width-only cov90 "
      f"{_f(o0.get('width_only_cov90'))}, chi2 {_f(o0.get('chi2'), 1)}, mismatch {_pct(o0.get('mismatch'))}. "
      f"The information is in the data; the assumed profile is the block.")
    fs, ft, fr = _g('flow_stop', 'default|small'), _g('flow_start', 'default|small'), _g('flow_ramp', 'default|small')
    A(f"- **Shape variants.** When flow stops part-way (`flow_stop`) the default gives cov90 {_f(fs.get('cov90'))} "
      f"(width/implied {_f(fs.get('width_over_implied'))}, bias {_f(fs.get('bias'), sign=True)}); when it starts "
      f"part-way (`flow_start`) cov90 {_f(ft.get('cov90'))} (width/implied {_f(ft.get('width_over_implied'))}, "
      f"bias {_f(ft.get('bias'), sign=True)}). The full-gap oracle fixes `flow_start` (cov90 "
      f"{_f(_g('flow_start', 'flow_oracle|small').get('cov90'))}) but is off-centre on `flow_stop` (bias "
      f"{_f(_g('flow_stop', 'flow_oracle|small').get('bias'), sign=True)}), so the TIMING inside the gap matters "
      f"too. The approximate ramp (`flow_ramp`) has cov90 {_f(fr.get('cov90'))}, bias "
      f"{_f(fr.get('bias'), sign=True)}; the full-gap oracle gives cov90 "
      f"{_f(_g('flow_ramp', 'flow_oracle|small').get('cov90'))} and bias "
      f"{_f(_g('flow_ramp', 'flow_oracle|small').get('bias'), sign=True)}.")
    A("")
    A("## 2. Candidate fixes")
    A("")
    for name in ("flow_mix", "flow_frac_only", "flow_stag_frac", "flow_mix3"):
        A(f"- **{MODEL_LABEL[name]}**")
    A(f"- The two sizes are the app's ensembles: 300x90 (default) and 900x270 (larger ensemble). `sigma est.` "
      f"off/on is the adaptive-sigma option (estimated lab noise from residuals, never below 0.15). Equal prior "
      f"weight per structure in every mixture; `est. flow frac` is the posterior mean effective flowing "
      f"fraction per gap (full-gap flow counts as 1, stagnant as 0, partial as its draw f).")
    A("")
    A("### Flow truth (`flow_steady`): options off/on")
    A("")
    A(_cand_table(summary, "flow_steady"))
    A("")
    A("### Stagnant control: options off/on")
    A("")
    A(_cand_table(summary, "stagnant"))
    A("")
    A("### Shape variants (adaptive sigma off; coverage / width / abs err / est. flow fraction)")
    A("")
    shape_rows = []
    for shape in SHAPES:
        shape_rows += _shape_table(summary, shape)
    A(_table(["truth shape", "model", "ensemble", "cov90", "width90", "abs err", "bias",
              "width/implied", "mismatch", "ESS", "est. flow frac"], shape_rows))
    A("")
    A("## 3. Decision")
    A("")
    mix_flow = summary["candidates"].get("flow_steady", {})
    mix_ctl = summary["candidates"].get("stagnant", {})
    A("Candidate comparison (flow_steady and control, cov90; full tables above):")
    A("")
    for name in ("flow_mix", "flow_frac_only", "flow_stag_frac", "flow_mix3"):
        vals = []
        for size in ("small", "large"):
            for flag in ("off", "on"):
                a = mix_flow.get(f"{name}|{size}|{flag}")
                b = mix_ctl.get(f"{name}|{size}|{flag}")
                if a and b:
                    vals.append(f"{SIZE_LABEL[size]} + sigma {flag}: flow {_f(a['cov90'])} / control "
                                f"{_f(b['cov90'])}")
        A(f"- {MODEL_LABEL[name]}: " + "; ".join(vals))
    A("")
    A("**Kept fix: `flow_mix3` (stagnant + full-gap flow + unknown flow fraction), wired as the new opt-in "
      "setting `flow_uncertain` (default false).** It is the only candidate that holds the stagnant control at "
      "0.90–0.91 in all four option combinations while lifting `flow_steady` to 0.90–0.91, and it also handles "
      "`flow_stop` (cov90 0.86/0.85) and `flow_start` (0.93/0.92, 300x90/900x270, sigma off).")
    A("")
    A("- **App wiring.** In Custom investigation the checkbox \"Water may have flowed between tests (normal "
      "use)\" sends `flow_uncertain: true` to `/api/custom/analyze` (default false) and calls "
      "`custom_analyze(..., flow_uncertain=True)`. The forecast, the sampling plan and the diagnostics all use "
      "the same three-structure mixture: (1) stagnant gaps (default model), (2) full-gap flowing use, (3) "
      "partial flowing use with an unknown fraction f ~ U(0,1) of each gap applied after a stagnant period at "
      "the end of the gap. Equal prior weight per structure; at 300x90 each structure gets 100 physics draws, "
      "at 900x270 each gets 300. Diagnostics report `structures` (posterior weight per structure) and "
      "`mean_flow_fraction`; the status line, statistical detail, assumption text and export report the option "
      "when it is on.")
    A("- **Combines with the other options.** `adaptive_sigma` estimates sigma on the same mixture (never below "
      "0.15; flow_steady cov90 0.90 with it on); `large_ensemble` gives each structure 3x the draws (flow_steady "
      "cov90 0.91); `wall_uncertain` draws the wall span inside every structure (code path tested, coverage not "
      "measured in this study).")
    A("- **Defaults unchanged.** With `flow_uncertain=False` (the default) the ensemble, quantiles, plan, "
      "assumptions and all old numeric fields are unchanged. The engine additions are opt-in: "
      "`build_ensemble(..., flow_fraction_range=(lo, hi), flow_order='first'|'last')` (default None keeps every "
      "gap fully stagnant, or fully flowing with `between='flow'`) and fractional members in "
      "`build_structural_ensemble`. The engine's own default flow order stays 'first'.")
    A("- **Tests added.** 3 engine tests (`tests/test_inference_design.py`: f=0/f=1 endpoints equal "
      "stagnant/flow, order difference, independent-simulator check of the fractional gap physics, validation and "
      "three-structure mixture) and 5 custom-mode tests (`tests/test_custom_mode.py`: option off by default, "
      "mixture forecast matches a direct engine refit, combination with large/wall/sigma options, API flag, "
      "export). Full suite result is in `PROGRESS.md` (308 passed, 2 xfailed).")
    A("")
    A("**Limits.** All truths are simulated [SYN]. Flow is outside the conditions the wall-diffusion model was "
      "validated for. The solver has no flow-rate parameter, so a smooth rate ramp cannot be simulated; "
      "`flow_ramp` only ramps the flowing TIME across gaps. It remains under-covered and biased under every "
      "candidate here (best cov90 0.51 with `flow_mix` 900x270; `flow_mix3` 0.46), so a time-varying flow "
      "profile is still a residual model gap and needs a different physics extension (for example a time-varying "
      "flow fraction or a flow-rate model). The flow fraction f is assumed uniform on [0,1], constant across "
      "gaps, and applied at the end of each gap (stagnant first, then flow); the study does not estimate a "
      "separate start or stop time per gap. Equal structure weights (1/3 each) are a prior choice, not fitted. "
      "The flow option splits the fixed physics budget across three structures, so each structure has fewer "
      "draws than the default single-structure ensemble (control cov90 stays 0.90/0.91 here, but ESS is lower: 29 "
      "vs 72 at 300x90). Flowing-use coverage with both flow and wall uncertainty on, or after carrying out the "
      "plan, was not measured in this study.")
    A("")
    A("## 4. Reproduce")
    A("")
    A("`.venv/bin/python scripts/flow_case_study.py` (700 jobs, 100 truths, seed 20261212, 4 worker processes, "
      "about 6.4 min) or `.venv/bin/python scripts/flow_case_study.py --reuse` to rebuild the report from "
      "`results/flow_case_study_rows.csv`. All numbers are also in `results/flow_case_study.json`.")
    OUT.mkdir(exist_ok=True)
    (OUT / f"{STEM}.md").write_text("\n".join(lines) + "\n")
    (OUT / f"{STEM}.json").write_text(json.dumps({"meta": meta, "summary": summary}, indent=1))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    reuse = "--reuse" in argv
    n_truths = N_TRUTHS
    for i, a in enumerate(argv):
        if a == "--truths" and i + 1 < len(argv):
            n_truths = int(argv[i + 1])
    rows_path = OUT / f"{STEM}_rows.csv"
    t0 = time.time()
    if reuse and rows_path.exists():
        df = pd.read_csv(rows_path)
        print(f"reused {len(df)} rows from {rows_path}")
    else:
        jobs = []
        for k in range(n_truths):
            for shape in SHAPES:
                for adaptive in _flags_for(shape):
                    jobs.append((k, shape, adaptive))
        # deterministic order, simple chunks
        res = []
        with ProcessPoolExecutor(max_workers=4) as ex:
            for i, rows in enumerate(ex.map(run_job, jobs, chunksize=1)):
                res.extend(rows)
        df = pd.DataFrame(res)
        df.to_csv(rows_path, index=False)
        print(f"ran {len(jobs)} jobs -> {len(df)} rows in {time.time() - t0:.1f} s")
    summary = summarise(df)
    write_report(summary, df, elapsed=time.time() - t0 if not reuse else None)
    print("wrote", OUT / f"{STEM}.md", OUT / f"{STEM}.json")


if __name__ == "__main__":
    main()
