"""Application service layer for the PIPEMEMORY web app.

Thin orchestration over the scientific modules (src/physics, src/inference,
src/optimization). Every number returned here is computed by those modules at
request time; nothing is hard-coded except documented inputs (EPA data, Table 1
parameters, measured SI Table S1 geometry, stated assumptions).

Two modes:
  * "epa"   : [EXP] RETROSPECTIVE LAB evidence. Real measured EPA benzene extraction
              data (Haupert et al. 2023; doi:10.23719/1528322). Measured values are
              reported as 100*C/C0; we convert to mg/L with the paper's Table 1
              (fitted) C0. Initial observations = days 0-3 (day 0 = soak water); the
              optimizer chooses which further extractions of the fixed changeout
              schedule to analyse; the target is the day-27 rebound, held out.
  * "field" : SIMULATED post-wildfire service line (same conventions as the [SYN]
              benchmark). A hidden synthetic truth generates 'measurements'.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from functools import lru_cache
from pathlib import Path

import csv

import numpy as np

from src.inference.ensemble import (SOAK, WALL_CHECK_PENDING, WALL_SENSITIVITY_FACTORS, WALL_UNCERTAINTY_SPAN, Prior,
                                    StagnationTest, build_ensemble, build_structural_ensemble, check_schedule,
                                    lab_chain_tests, parameter_marginals, structure_posterior, update,
                                    wall_check_result, weighted_quantiles)
from src.optimization import design as D_
from src.optimization.design import Designer
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day

REPO = Path(__file__).resolve().parents[1]
FIG2_CSV = REPO / "data" / "processed" / "epa_fig2_long.csv"
RESULTS = REPO / "results"

APP_VERSION = "0.4"
SIGMA = 0.15  # log-residual SD; the engine floors it at 0.142 (Fig1 measured-vs-model scatter)
LAB_DL_MGL = 0.24  # ASSUMPTION: paper's metal-control extracts were < 0.24 mg/L
BENZENE_SOLUBILITY_UGL = 1.79e6  # about 1.79 g/L in water at 25 C; a larger value cannot be dissolved benzene
MIN_DL_UGL = 1e-6  # 0.001 ng/L: no realistic laboratory reporting limit for benzene is smaller
FIELD_DL_UGL = 0.5  # ASSUMPTION: no source states an EPA 524.2 reporting limit for these events
MCL_FED_UGL = 5.0
MCL_CA_UGL = 1.0
N_CELLS = 30
N_CONC = 90  # concentration levels per physics draw in the default custom ensemble (300 x 90 = 27,000 scenarios)
LARGE_ENSEMBLE = (900, 270)  # opt-in finer prior ensemble (900 physics draws x 270 levels = 243,000 scenarios)
QUANTS = (0.05, 0.25, 0.5, 0.75, 0.95)
QKEYS = ["q05", "q25", "q50", "q75", "q95"]
WIDE_RANGE_EXTRA_PER_DAY = 1.4
WIDE_RANGE_MAX_MULTIPLIER = 5.0


def _wide_range_cap_hit(days_after):
    return (days_after > 0 and
            (1.0 + WIDE_RANGE_EXTRA_PER_DAY * float(days_after)) > WIDE_RANGE_MAX_MULTIPLIER)

def _wide_range_bounds(median, lo, hi, days_after):
    """Widen a range for days far from the last measured point, with a cap."""
    if days_after <= 0 or hi <= lo or median <= 0:
        return lo, hi
    half = math.log(hi / lo) / 2.0
    multiplier = min(1.0 + WIDE_RANGE_EXTRA_PER_DAY * float(days_after),
                     WIDE_RANGE_MAX_MULTIPLIER)
    new_half = half * multiplier
    return median / math.exp(new_half), median * math.exp(new_half)
SAMPLE_WAIT_LABEL = "How long the water stands before you take the sample"
SAMPLE_WAIT_DEFAULT_HOURS = 72
SAMPLE_WAIT_LIMITS = (1, 2000)
SAMPLE_WAIT_WARN_ABOVE_HOURS = 168
SAMPLE_WAIT_CHECK_UP_TO_HOURS = 2000
SAMPLE_WAIT_RULE = f"{SAMPLE_WAIT_LABEL} must be a whole number of hours from 1 to 2000."
SAMPLE_WAIT_WARNING = ("Past 168 hours the middle can sit low in one run. It is not low on average. "
                       "Treat the range as the answer.")
SAMPLE_WAIT_MODEL_LIMIT = (
    "Sample wait: checked against the plain finite-difference check at 24, 72, 168, 336, 720 and 2000 hours "
    "on thin-wall, thick-wall, thin-wide and thick-narrow synthetic cases, plus short-exposure (5-day) and "
    "long-stagnation cases. The app physics at the true values matched the plain answer within 0.30% at every "
    "wait (0.03% at 2000 hours). Across 50 seeds the 2000-hour median was not low: +7.1% thin wall, +1.8% "
    "thick wall, +11.1% thin wide, +0.3% thick narrow. The default seed 0 is one random draw and gave -18.1% "
    "at 2000 hours on the thin wall. Waits above 168 hours show a warning; the off-by-default larger history "
    "ensemble option gives a steadier middle.")

# Measured geometry, Haupert et al. 2023 SI Table S1: (inner radius cm, wall cm)
GEOMETRY_PRESETS = {
    "HDPE A 1/2in": (0.794, 0.239), "HDPE A 3/4in": (1.028, 0.308), "HDPE A 1in": (1.300, 0.239),
    "HDPE B 1/2in": (0.794, 0.160), "HDPE C 1/2in SDR-13.5": (0.913, 0.218), "field HDPE": (1.072, 0.318),
    "PEX-b 1/2in CTS": (0.603, 0.190), "PEX-b 1in CTS": (1.082, 0.337),
}

# Table 1 (Haupert et al. 2023): fitted C0 (mg/L), K, D (cm2/s), soak days.
EPA_CASES = {
    "Fig2a": dict(label='HDPE A ¾" · 2-week soak', material="HDPE", geom="HDPE A 3/4in", K=26.0, D=2.35e-9,
                  C0=272.0, soak_days=14, row=4),
    "Fig2b": dict(label='HDPE A ½" · 8-week soak', material="HDPE", geom="HDPE A 1/2in", K=23.0, D=1.48e-9,
                  C0=268.0, soak_days=56, row=1),
    "Fig2c": dict(label='PEX-b ½" · 2-week soak', material="PEX-b", geom="PEX-b 1/2in CTS", K=25.0, D=1.84e-9,
                  C0=233.0, soak_days=14, row=9),
    "Fig2d": dict(label="Field-aged HDPE · 2-week soak", material="HDPE", geom="field HDPE", K=23.0, D=3.26e-9,
                  C0=296.0, soak_days=14, row=8),
}
EPA_QOI_DAY = 27
EPA_INITIAL_DAYS = (0, 1, 2, 3)
EPA_PRIOR = Prior(D_cm2_s=(0.2e-9, 6.0e-9), K=(21.0, 27.0), T_exp_days=(1.0, 90.0), C_exp=(10.0, 3000.0),
                  exposure_mode="batch")

STRATEGIES = [
    ("optimizer", "PIPEMEMORY optimizer", "Greedy Bayesian design: largest expected reduction in forecast uncertainty per sample."),
    ("conventional", "Conventional 72-h", "72-h (or longer) stagnation samples, earliest first (OHA 2020 / EPA 2021 practice)."),
    ("uniform", "Uniform spacing", "Evenly spaced across the remaining schedule."),
    ("random", "Random", "Uniformly random feasible samples (averaged over 20 seeds)."),
    ("max_variance", "Max-variance heuristic", "Largest current predictive spread, no look-ahead."),
    ("max_conc", "Max-concentration strawman", "Sample where the predicted concentration is highest."),
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
DEBUG_TIMING_ENV = "PIPEMEMORY_DEBUG_TIMING"
DEBUG_TIMING_STAGES = ("data check", "fit", "forecasts", "strategies", "chart data", "writing the answer")


def debug_timing_on() -> bool:
    """True only when the server setting PIPEMEMORY_DEBUG_TIMING is 1, true, yes or on."""
    return os.environ.get(DEBUG_TIMING_ENV, "").strip().lower() in ("1", "true", "yes", "on")


def _debug_timing_line(timing: dict, total: float) -> str:
    parts = [f"{name} {float(timing.get(name, 0.0)):.3f}" for name in DEBUG_TIMING_STAGES]
    return "Stage times (s): " + "; ".join(parts) + f"; total {total:.3f}."


def _r(x, n=4):
    if x is None:
        return None
    x = float(x)
    if not math.isfinite(x):
        return None
    if x == 0:
        return 0.0
    return float(f"{x:.{n}g}")


def _rl(a, n=4):
    return [_r(v, n) for v in np.asarray(a).ravel()]


def _qd(vals):
    return dict(zip(QKEYS, _rl(vals)))


def _geo(name_or_tuple) -> PipeGeometry:
    ra, w = GEOMETRY_PRESETS[name_or_tuple] if isinstance(name_or_tuple, str) else name_or_tuple
    return PipeGeometry(ra, w)


@lru_cache(maxsize=1)
def epa_table() -> list[dict]:
    """Rows of data/processed/epa_fig2_long.csv (standard library only, so the deployed function needs no pandas)."""
    with open(FIG2_CSV, newline="") as f:
        return [dict(r, day=int(r["day"]), c_over_c0_pct_measured=float(r["c_over_c0_pct_measured"]),
                     c_over_c0_pct_papermodel=float(r["c_over_c0_pct_papermodel"])) for r in csv.DictReader(f)]


def epa_case(sheet: str) -> dict:
    if sheet not in EPA_CASES:
        raise ValueError(f"Unknown EPA case {sheet!r}.")
    c = EPA_CASES[sheet]
    d = sorted((r for r in epa_table() if r["sheet"] == sheet), key=lambda r: r["day"])
    days = [r["day"] for r in d]
    ra, w = GEOMETRY_PRESETS[c["geom"]]
    return dict(sheet=sheet, **c, inner_radius_cm=ra, wall_cm=w, days=days,
                measured_mgL=np.array([r["c_over_c0_pct_measured"] for r in d]) / 100.0 * c["C0"],
                paper_model_mgL=np.array([r["c_over_c0_pct_papermodel"] for r in d]) / 100.0 * c["C0"])


def _epa_specs(days):
    """day 0 -> SOAK (the soak water); day d -> the chain test whose first draw is day d."""
    tests = lab_chain_tests(days)
    return [SOAK] + tests, tests


@lru_cache(maxsize=8)
def _epa_ensemble(sheet: str, n_phys: int, seed: int):
    case = epa_case(sheet)
    return build_ensemble(_geo(case["geom"]), EPA_PRIOR, n_phys=n_phys, n_conc=90, seed=seed, n_cells=N_CELLS)


def _copy_ens(ens):
    e = copy(ens)
    e.log_w = np.zeros_like(ens.log_w)
    e.observations = []
    return e


def _bands_from(P, w):
    """P: (P, C, J) predictions; returns weighted quantile bands per column."""
    out = {k: [] for k in QKEYS}
    for j in range(P.shape[2]):
        for k, v in zip(QKEYS, weighted_quantiles(P[:, :, j], w, QUANTS)):
            out[k].append(_r(v))
    return out


def _obs_fit_bands(Uobs, conc, w):
    """Weighted quantile bands for each observation column, one column at a time.

    Same numbers as _bands_from(Uobs[:, None, :] * conc[None, :, None], w) but it never
    builds the (P, C, J) tensor (which for 20,000 rows would be about 4 GB) and reuses the flat
    weights and buffers for every column. Long records split the independent columns
    across a few standard-library worker threads (NumPy releases the GIL in these calls);
    every column still gets exactly the same arithmetic.
    """
    J = Uobs.shape[1]
    out = {k: [0.0] * J for k in QKEYS}
    wf = np.asarray(w).ravel()
    total = wf.sum()
    n = wf.size

    very_long = J > 5000  # 20,000-row long records use the faster stable radix sort

    def fill(cols):
        ws = np.empty(n)
        cw = np.empty(n)
        vo = np.empty(n)
        for j in cols:
            v = (Uobs[:, j][:, None] * conc[None, :]).ravel()
            if very_long:
                # Positive float64 values sort in the same order as their uint64 bits;
                # stable radix sort on those bits is faster than quicksort over 27,000 rows.
                o = np.argsort(v.view(np.uint64), kind="stable")
            else:
                o = np.argsort(v)
            np.take(wf, o, out=ws)
            np.cumsum(ws, out=cw)
            cw -= 0.5 * ws
            cw /= total
            np.take(v, o, out=vo)
            q = np.interp(QUANTS, cw, vo)
            for k, val in zip(QKEYS, q):
                out[k][j] = _r(val)

    workers = min(4, os.cpu_count() or 1) if J >= 256 else 1
    if workers > 1:
        n_chunks = min(J, workers * 4)
        edges = [(J * k) // n_chunks for k in range(n_chunks + 1)]
        chunks = [range(edges[k], edges[k + 1]) for k in range(n_chunks)]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for _ in pool.map(fill, chunks):
                pass
    else:
        fill(range(J))
    return out


def _uniform(ens):
    return np.full(ens.log_w.shape, 1.0 / ens.log_w.size)


def _histories(ens, U, n_show: int = 4) -> list[dict]:
    """Distinct high-posterior histories: best-weighted scenario within each exposure-duration quantile bin.
    U: (P, J) unit predictions on the display schedule."""
    w = ens.weights()
    flat = w.ravel()
    top = np.argsort(flat)[::-1][:4000]
    top = top[flat[top] > flat[top[0]] * 1e-3]
    p_idx, c_idx = np.unravel_index(top, w.shape)
    lt = np.log(ens.phys[p_idx, 2])
    if len(top) <= n_show:
        picks = list(range(len(top)))
    else:
        picks = []
        edges = np.quantile(lt, np.linspace(0, 1, n_show + 1))
        for b in range(n_show):
            sel = [s for s in np.where((lt >= edges[b]) & (lt <= edges[b + 1]))[0] if s not in picks]
            if sel:
                picks.append(max(sel, key=lambda s: flat[top[s]]))
    picks = sorted(set(picks), key=lambda s: ens.phys[p_idx[s], 2])
    out = []
    for k, s in enumerate(picks):
        p, c = int(p_idx[s]), int(c_idx[s])
        out.append(dict(id=k, p=p, c=c, weight=_r(flat[top[s]]), rel_weight=_r(flat[top[s]] / flat[top[0]]),
                        D_cm2_s=_r(ens.phys[p, 0]), K=_r(ens.phys[p, 1]), T_exp_days=_r(ens.phys[p, 2]),
                        C_exp=_r(ens.conc[c]), curve=_rl(U[p] * ens.conc[c])))
    return out


def _marginal_hists(ens, bins=24) -> dict:
    w = ens.weights()
    wp, wc = w.sum(axis=1), w.sum(axis=0)
    pr = ens.prior
    out = {}
    for name, vals, ww, lo, hi, log in (
            ("D_cm2_s", ens.phys[:, 0], wp, *pr.D_cm2_s, True),
            ("K", ens.phys[:, 1], wp, *pr.K, False),
            ("T_exp_days", ens.phys[:, 2], wp, *pr.T_exp_days, True),
            ("C_exp", ens.conc, wc, *pr.C_exp, True)):
        e = np.linspace(np.log(lo), np.log(hi), bins + 1) if log else np.linspace(lo, hi, bins + 1)
        x = np.log(vals) if log else vals
        h, _ = np.histogram(x, e, weights=ww)
        h0, _ = np.histogram(x, e)
        h0 = h0 / max(h0.sum(), 1)
        out[name] = dict(edges=_rl(np.exp(e) if log else e), post=_rl(h), prior=_rl(h0), log=log)
    return out


def _diag(diag, ens, dl, plan_sigma=None):
    n_conc = len(ens.conc)
    out = dict(n_obs=diag.n_obs, ess=_r(diag.ess), ess_grid=_r(diag.ess_grid), n_scenarios=ens.n_scenarios,
               n_phys=ens.n_phys, n_conc=n_conc, ensemble=f"{ens.n_phys}x{n_conc}",
               best_chi2=_r(diag.best_chi2), chi2_threshold=_r(diag.chi2_threshold),
               mismatch=diag.mismatch, warnings=list(diag.warnings), sigma=_r(diag.sigma_used),
               plan_sigma=_r(diag.sigma_used if plan_sigma is None else plan_sigma), dl=dl)
    if ens.struct is not None:
        sp = structure_posterior(ens)
        wp = ens.weights().sum(axis=1)
        f_eff = (np.asarray(ens.flow_frac, float) if ens.flow_frac is not None
                 else np.where(np.asarray(ens.flow, bool), 1.0, 0.0))
        out["structures"] = {nm: _r(v) for nm, v in sp.items()}
        out["mean_flow_fraction"] = _r(float(wp @ f_eff))
        if ens.flow_slope is not None:
            out["mean_flow_slope"] = _r(float(wp @ np.asarray(ens.flow_slope, float)))
    return out


def _plan_meta(plan):
    return dict(unspent=_r(plan.unspent), stop_reason=plan.stop_reason)


# ---------------------------------------------------------------------------
# EPA mode
# ---------------------------------------------------------------------------
def epa_cases_meta() -> list[dict]:
    out = []
    for s in EPA_CASES:
        c = epa_case(s)
        out.append(dict(sheet=s, label=c["label"], material=c["material"], geometry=c["geom"],
                        inner_radius_cm=c["inner_radius_cm"], wall_cm=c["wall_cm"], K=c["K"], D_cm2_s=c["D"],
                        C0_mgL=c["C0"], soak_days=c["soak_days"], table1_row=c["row"], days=c["days"]))
    return out


def _lab_pick(name, des: Designer, cand, budget, seed=0, conv=()):
    """Baselines over lab-chain candidate tests (fixed changeout schedule, choose which to analyse)."""
    n = len(cand)
    budget = int(min(budget, n))
    if budget <= 0:
        return []
    if name == "optimizer":
        return [s.test for s in des.greedy(cand, budget, now=0.0).steps]
    if name == "conventional":
        pref = [c for c in cand if c.tau >= 3 - 1e-9]
        return (pref + [c for c in cand if c not in pref])[:budget]
    if name == "uniform":
        out = []
        for t in np.linspace(0, n - 1, budget):
            out.append(min((i for i in range(n) if i not in out), key=lambda i: abs(i - t)))
        return [cand[i] for i in out]
    if name == "random":
        return [cand[int(i)] for i in np.random.default_rng(seed).permutation(n)[:budget]]
    if name == "max_variance":
        lv = np.array([des.predictive_log_var(c) for c in cand])
        return [cand[int(i)] for i in np.argsort(-lv, kind="stable")[:budget]]
    if name == "max_conc":
        med = np.array([des.predictive_median(c) for c in cand])
        return [cand[int(i)] for i in np.argsort(-med, kind="stable")[:budget]]
    raise ValueError(name)


def _epa_setup(sheet, observed_days, n_phys, seed):
    case = epa_case(sheet)
    days = case["days"]
    specs, tests = _epa_specs(days)
    ens = _copy_ens(_epa_ensemble(sheet, n_phys, seed))
    meas = case["measured_mgL"]
    obs = [(specs[days.index(d)], float(meas[days.index(d)]), LAB_DL_MGL) for d in observed_days]
    diag = update(ens, obs, SIGMA, executed=tests)
    return case, days, specs, tests, ens, meas, diag


def epa_analyze(sheet: str = "Fig2a", observed_days=None, budget: int = 3, n_phys: int = 300, seed: int = 0,
                reveal_target: bool = False, slow_path: bool = False, wide_range: bool = False) -> dict:
    """Deterministic (fixed seeds), so results are memoised by arguments; a deep copy is returned."""
    od = None if observed_days is None else tuple(sorted(set(int(d) for d in observed_days)))
    return json.loads(_epa_analyze_cached(sheet, od, int(budget), n_phys, seed, bool(reveal_target), bool(slow_path),
                                         bool(wide_range)))


@lru_cache(maxsize=256)
def _epa_analyze_cached(sheet, observed_days, budget, n_phys, seed, reveal_target, slow_path, wide_range) -> str:
    return json.dumps(_epa_analyze(sheet, observed_days, budget, n_phys, seed, reveal_target, slow_path=slow_path,
                                   wide_range=wide_range))


def _epa_analyze(sheet: str = "Fig2a", observed_days=None, budget: int = 3, n_phys: int = 300, seed: int = 0,
                 reveal_target: bool = False, slow_path: bool = False, wide_range: bool = False) -> dict:
    t0 = time.perf_counter()
    case = epa_case(sheet)
    days = case["days"]
    observed_days = sorted(set(int(d) for d in (observed_days if observed_days is not None else EPA_INITIAL_DAYS)))
    bad = [d for d in observed_days if d not in days]
    if bad:
        raise ValueError(f"Days {bad} are not extraction days of {sheet}.")
    if EPA_QOI_DAY in observed_days:
        raise ValueError("Day 27 is the held-out forecast target; it cannot be used for calibration.")
    if not observed_days:
        raise ValueError("Select at least one measured day.")
    if not (0 <= int(budget) <= 10):
        raise ValueError("Budget must be between 0 and 10 lab analyses.")
    budget = int(budget)
    case, days, specs, tests, ens, meas, diag = _epa_setup(sheet, observed_days, n_phys, seed)
    U = ens.unit_predict(specs)  # (P, J) whole fixed schedule
    P = U[:, None, :] * ens.conc[None, :, None]
    w = ens.weights()
    qj = days.index(EPA_QOI_DAY)
    query = specs[qj]

    cand = [specs[days.index(d)] for d in days if d not in observed_days and d not in (0, EPA_QOI_DAY)]
    des = Designer(ens, query, SIGMA, LAB_DL_MGL, n_particles=1000, n_futures=150, seed=seed, fixed_schedule=tests,
                   slow_path=slow_path)
    candidates, plan_out, strategies, plan_meta = [], [], [], {}
    day_of = lambda t: int(round(t.t_sample))
    if cand and budget > 0:
        plan = des.greedy(cand, min(budget, len(cand)), now=0.0)
        plan_meta = _plan_meta(plan)
        chosen = set(plan.tests)
        _, lq = des._forward([])  # particle log-forecasts (no analyses)
        for c in cand:
            F, _ = des._forward([c])
            candidates.append(dict(day=day_of(c), stagnation_days=_r(c.tau), reduction=_r(plan.candidate_scores.get(c)),
                                   eig_bits=_r(plan.candidate_eig_bits.get(c)), pred_median=_r(np.median(F[:, 0])),
                                   chosen=c in chosen))
        for k, s in enumerate(plan.steps):
            F, _ = des._forward([s.test])
            lf = np.log(np.maximum(F[:, 0], 1e-12))
            corr = float(np.corrcoef(lf, lq)[0, 1]) if lf.std() > 0 and lq.std() > 0 else 0.0
            plan_out.append(dict(rank=k + 1, day=day_of(s.test), expected_var_after=_r(s.expected_objective),
                                 reduction=_r(s.reduction), eig_bits=_r(s.eig_bits), corr_with_target=_r(corr, 3),
                                 why=_explain_lab(day_of(s.test), s.test.tau, k, s, corr)))
        for key, name, desc in STRATEGIES:
            if key == "random":
                ev = float(np.mean([des.expected_objective(_lab_pick(key, des, cand, budget, seed=s)) for s in range(20)]))
                picks = _lab_pick(key, des, cand, budget, seed=0)
            else:
                picks = plan.tests if key == "optimizer" else _lab_pick(key, des, cand, budget)
                ev = des.expected_objective(picks)
            strategies.append(dict(key=key, name=name, desc=desc, days=sorted(day_of(t) for t in picks),
                                   expected_var=_r(ev), expected_sd_factor=_r(math.exp(math.sqrt(max(ev, 0))))))
    points = [dict(day=d, value=_r(meas[i]), paper_model=_r(case["paper_model_mgL"][i]),
                   stagnation_days=(None if i == 0 else d - days[i - 1]),
                   role=("observed" if d in observed_days else ("target" if d == EPA_QOI_DAY else "holdout")))
              for i, d in enumerate(days)]
    diagnostics = _diag(diag, ens, LAB_DL_MGL)
    diagnostics["warnings"] = diagnostics["warnings"] + [MODEL_LIMIT_LINE]
    out = dict(
        mode="epa", evidence="EXP", kind="RETROSPECTIVE LAB DATA (EPA, public domain)", sheet=sheet,
        case=_case_public(case), units="mg/L", days=days, observed_days=observed_days, points=points,
        bands=_bands_from(P, w), prior_bands=_bands_from(P, _uniform(ens)),
        qoi=dict(day=EPA_QOI_DAY, label="Day-27 extraction after a 3-day stagnation (held-out forecast target)",
                 quantiles=_qd(weighted_quantiles(P[:, :, qj], w, QUANTS)),
                 prior_quantiles=_qd(weighted_quantiles(P[:, :, qj], _uniform(ens), QUANTS)),
                 measured=_r(meas[qj]) if reveal_target else None),
        diagnostics=diagnostics,
        marginals=parameter_marginals(ens), marginal_hists=_marginal_hists(ens),
        truth_protocol=dict(C0_mgL_fitted=case["C0"], soak_days=case["soak_days"], D_cm2_s=case["D"], K=case["K"],
                            note="Table 1 values (C0 and D were fitted by the paper); shown only for comparison."),
        histories=_histories(ens, U),
        candidates=candidates, plan=plan_out, plan_meta=plan_meta, budget=budget, strategies=strategies,
        holdout_eval=_holdout_eval(P, w, days, meas, observed_days, wide_range=wide_range),
        runtime_s=_r(time.perf_counter() - t0, 3),
    )
    if wide_range:
        last_observed = max(observed_days) if observed_days else 0
        delta = EPA_QOI_DAY - last_observed
        if delta > 0:
            q = out["qoi"]["quantiles"]
            q["q05"], q["q95"] = _wide_range_bounds(q["q50"], q["q05"], q["q95"], delta)
        if delta > 0:
            out["qoi"]["wide_range_capped"] = _wide_range_cap_hit(delta)
    out["answer_rests_on"] = _build_answer_rests_on(out)
    out["what_this_means"] = _plain_meaning(out)
    return out


def _case_public(case):
    return {k: (_rl(v) if isinstance(v, np.ndarray) else v) for k, v in case.items()}


def _explain_lab(day, tau, k, step, corr):
    s = (f"The day-{day} extraction follows a {tau:g}-day stagnation. Across the plausible histories its "
         f"log-concentration correlates {corr:+.2f} with the day-27 forecast, and it is expected to carry "
         f"{step.eig_bits:.2f} bits about which history is true. ")
    s += ("It gives the largest expected reduction in forecast variance of any single analysis."
          if k == 0 else "Given the earlier picks, it adds the most remaining expected information.")
    return s


def _holdout_eval(P, w, days, meas, observed_days, wide_range: bool = False):
    rows = []
    last_observed = max(observed_days) if observed_days else 0
    for i, d in enumerate(days):
        if d in observed_days:
            continue
        q = weighted_quantiles(P[:, :, i], w, (0.05, 0.5, 0.95))
        lo, hi = q[0], q[2]
        if wide_range:
            lo, hi = _wide_range_bounds(q[1], lo, hi, d - last_observed)
        rows.append(dict(day=d, measured=_r(meas[i]), median=_r(q[1]), lo90=_r(lo), hi90=_r(hi),
                         log_err=_r(math.log(q[1] / meas[i])), covered=bool(lo <= meas[i] <= hi)))
    if not rows:
        return dict(rows=[], rms_log=None, coverage90=None, n=0)
    le = np.array([r["log_err"] for r in rows])
    return dict(rows=rows, rms_log=_r(float(np.sqrt(np.mean(le ** 2)))),
                coverage90=_r(float(np.mean([r["covered"] for r in rows]))), n=len(rows))


@lru_cache(maxsize=32)
def epa_benchmark(budget: int = 2, n_phys: int = 300, seed: int = 0) -> dict:
    """[EXP] Real-data retrospective benchmark: every strategy gets days 0-3, picks `budget`
    further extractions (excluding day 27), receives their REAL measured values, and
    forecasts the held-out day-27 measurement. Same ensemble, candidates and budget."""
    if not (1 <= budget <= 8):
        raise ValueError("Benchmark budget must be 1-8.")
    t0 = time.perf_counter()
    rows, base_rows = [], []
    for sheet in EPA_CASES:
        base = list(EPA_INITIAL_DAYS)
        case, days, specs, tests, ens, meas, _ = _epa_setup(sheet, base, n_phys, seed)
        qj = days.index(EPA_QOI_DAY)
        truth = float(meas[qj])
        U = ens.unit_predict(specs)
        Pq = U[:, qj][:, None] * ens.conc[None, :]

        def score(e):
            q = weighted_quantiles(Pq, e.weights(), (0.05, 0.5, 0.95))
            return abs(math.log(q[1] / truth)), math.log(q[2] / q[0]), q[0] <= truth <= q[2]

        a, b_, c_ = score(ens)
        base_rows.append(dict(abs_log_err=a, log_width90=b_, covered=c_))
        cand = [specs[days.index(d)] for d in days if d not in base and d != EPA_QOI_DAY]
        des = Designer(ens, specs[qj], SIGMA, LAB_DL_MGL, n_particles=1000, n_futures=150, seed=seed,
                       fixed_schedule=tests)
        for key, name, _ in STRATEGIES:
            errs, widths, cov = [], [], []
            for s in (range(20) if key == "random" else [0]):
                picks = _lab_pick(key, des, cand, budget, seed=s)
                chosen = base + [int(round(t.t_sample)) for t in picks]
                e2 = _copy_ens(ens)
                update(e2, [(specs[days.index(d)], float(meas[days.index(d)]), LAB_DL_MGL) for d in chosen], SIGMA,
                       executed=tests)
                a, b_, c_ = score(e2)
                errs.append(a); widths.append(b_); cov.append(c_)
            pick0 = _lab_pick(key, des, cand, budget, seed=0)
            rows.append(dict(sheet=sheet, strategy=key, name=name, days=sorted(int(round(t.t_sample)) for t in pick0),
                             abs_log_err=_r(np.mean(errs)), log_width90=_r(np.mean(widths)),
                             coverage90=_r(np.mean(cov)), truth=_r(truth)))
    pooled = []
    for key, name, desc in STRATEGIES:
        r = [x for x in rows if x["strategy"] == key]
        pooled.append(dict(strategy=key, name=name, desc=desc,
                           mean_abs_log_err=_r(np.mean([x["abs_log_err"] for x in r])),
                           mean_log_width90=_r(np.mean([x["log_width90"] for x in r])),
                           coverage90=_r(np.mean([x["coverage90"] for x in r]))))
    return dict(evidence="EXP", kind="RETROSPECTIVE LAB DATA · 4 EPA pipe experiments (small n; not field validation)",
                budget=budget, rows=rows, pooled=pooled,
                no_extra=dict(mean_abs_log_err=_r(np.mean([b["abs_log_err"] for b in base_rows])),
                              mean_log_width90=_r(np.mean([b["log_width90"] for b in base_rows])),
                              coverage90=_r(np.mean([b["covered"] for b in base_rows]))),
                n_cases=len(EPA_CASES), runtime_s=_r(time.perf_counter() - t0, 3),
                caveat="Four lab curves only; differences of this size between strategies are not statistically "
                       "established. See the [SYN] benchmark for many hidden-truth cases.")


# ---------------------------------------------------------------------------
# [SYN] synthetic benchmark (executed by scripts/run_benchmark.py; read-only here)
# ---------------------------------------------------------------------------
def synthetic_benchmark() -> dict | None:
    # Current results live at results/benchmark_summary.json; the superseded v1 run is archived
    # under results/benchmark_v1/. Serve the current one when present, else v1 labelled superseded.
    p, version = RESULTS / "benchmark_summary.json", "current"
    if not p.exists():
        p, version = RESULTS / "benchmark_v1" / "benchmark_summary.json", "v1, superseded"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    # v2 verdict tally across all configurations (scripts/analyze_benchmark_v2.py); shown instead of one slice.
    an_p = RESULTS / "benchmark_v2_analysis.json"
    analysis = None
    if version == "current" and an_p.exists():
        an = json.loads(an_p.read_text())
        analysis = dict(tally=an.get("tally", []), source=str(an_p.relative_to(RESULTS.parent)))
    return dict(evidence="SYN", analysis=analysis, kind="SIMULATED benchmark (hidden synthetic truths; not field data)", version=version,
                config=d.get("config", {}), aggregate=d.get("aggregate", []), paired=d.get("paired", []),
                source=str(p.relative_to(RESULTS.parent)), mtime=time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime)))


# ---------------------------------------------------------------------------
# Forward simulation for the 3D cutaway (solver-driven frames)
# ---------------------------------------------------------------------------
def simulate_frames(inner_radius_cm: float, wall_cm: float, D_cm2_s: float, K: float, ops: list, n_frames: int = 170,
                    n_cells: int = N_CELLS) -> dict:
    """Run an operation list and return wall/water states at frames for animation.

    ops: [{"op": "expose_batch"|"expose"|"flush"|"fill"|"stagnate"|"flow", "C", "days", "label", "sample",
           "flush_after"}]
    A 'sample' op records Cw at its end; if flush_after (lab changeout) the water is then replaced.
    """
    if not (0.05 < inner_radius_cm < 30 and 0.01 < wall_cm < 10):
        raise ValueError("Pipe inner radius or wall thickness (cm) out of range.")
    if not (1e-12 < D_cm2_s < 1e-6 and 0 < K < 1e4):
        raise ValueError("D or K out of range.")
    if not ops or len(ops) > 400:
        raise ValueError("Operation list must have 1-400 entries.")
    geo = PipeGeometry(inner_radius_cm, wall_cm)
    m = WallModel(geo, cm2s_to_cm2day(D_cm2_s), K, n_cells=n_cells, grid_stretch=1.5, outer_bc="sink")
    s = PipeState(m)
    total = sum(float(o.get("days", 0) or 0) for o in ops)
    if not (0 < total <= 3650):
        raise ValueError("Total duration must be between 0 and 3650 days.")
    # frames are allotted by sqrt(duration) so short stagnations (where rebound happens) stay visible
    wsum = sum(math.sqrt(max(float(o.get("days", 0) or 0), 0)) for o in ops) or 1.0
    frames, segments, samples = [], [], []
    t = 0.0
    max_ledger = 0.0

    def snap(phase):
        frames.append(dict(t=_r(t, 6), phase=phase, Cw=_r(s.Cw), Cp=_rl(s.Cp, 4),
                           wall_mass=_r(s.wall_mass()), water_mass=_r(s.water_mass())))

    snap("start")
    for o in ops:
        kind = o.get("op")
        days = float(o.get("days", 0) or 0)
        C = float(o.get("C", 0) or 0)
        if C < 0 or not math.isfinite(C):
            raise ValueError("Concentrations must be non-negative.")
        label = o.get("label", kind)
        t_start = t
        if kind in ("flush", "fill"):
            s.fill(C if kind == "fill" else 0.0)
            snap(kind)
            segments.append(dict(kind=kind, t0=_r(t, 6), t1=_r(t, 6), label=label))
            continue
        if kind not in ("expose_batch", "expose", "stagnate", "flow"):
            raise ValueError(f"Unknown operation {kind!r}.")
        if days <= 0:
            raise ValueError("Durations must be positive.")
        if kind == "expose_batch":
            s.fill(C)
        nsub = max(6, int(round(n_frames * math.sqrt(days) / wsum)))
        dt = days / nsub
        for _ in range(nsub):
            if kind == "expose":
                s.expose(C, dt)
            elif kind == "flow":
                s.expose(0.0, dt)
            else:
                s.stagnate(dt)
            t += dt
            max_ledger = max(max_ledger, abs(s.ledger_error()) / max(s.mass_added, 1e-30))
            snap(o.get("phase", kind))
        segments.append(dict(kind=o.get("phase", kind), t0=_r(t_start, 6), t1=_r(t, 6), label=label, C=_r(C)))
        if o.get("sample"):
            samples.append(dict(t=_r(t, 6), Cw=_r(s.Cw), label=label))
            if o.get("flush_after", True):
                s.flush()
                snap("flush")
    d = s.d
    return dict(r_faces=_rl(d.faces, 6), r_centres=_rl(d.centres, 6), inner_radius_cm=_r(geo.inner_radius_cm),
                outer_radius_cm=_r(geo.outer_radius_cm), K=K, D_cm2_s=D_cm2_s, frames=frames, segments=segments,
                samples=samples, max_rel_ledger_error=_r(max_ledger, 3), total_days=_r(total),
                kind="SIMULATED (solver output)")


def epa_scenario_frames(sheet: str, D_cm2_s: float, K: float, C_exp: float, T_exp_days: float,
                        upto_day: int = 27) -> dict:
    case = epa_case(sheet)
    days = [d for d in case["days"] if d <= upto_day]
    ops = [dict(op="expose_batch", C=C_exp, days=T_exp_days, label="Contaminated soak (water depletes)", sample=True)]
    for a, b in zip(days, days[1:]):
        ops.append(dict(op="stagnate", days=b - a, label=f"Stagnation to day {b}", sample=True))
    out = simulate_frames(case["inner_radius_cm"], case["wall_cm"], D_cm2_s, K, ops)
    out["t_offset"] = -T_exp_days  # schedule day 0 = end of soak
    return out


# ---------------------------------------------------------------------------
# Field mode (SIMULATED site; conventions match the [SYN] benchmark)
# ---------------------------------------------------------------------------
FIELD_TAUS = (1 / 3, 1.0, 2.0, 3.0)  # 8, 24, 48, 72 h (EPA 2021 durations)
FIELD_WINDOW_END = 54.0  # candidate tests must finish before the target test starts
FIELD_STARTS = tuple(range(3, 54, 3))
FIELD_QOI = StagnationTest(57.0, 3.0, "72-h stagnation first draw, days 57-60")
FIELD_TRUTH = dict(C_exp=30.0, T_exp_days=21.0, D_cm2_s=2.3e-9, K=24.0)  # SYNTHETIC hidden truth
FIELD_GEOMETRY = "HDPE A 3/4in"
FIELD_PRIOR = Prior()  # engine defaults: D 0.2-6e-9, K 21-27, T 1-60 d, C 0.01-1e5 ug/L, held exposure
FIELD_DEFAULT_TESTS = [(0.0, 3.0)]  # same initial 72-h test at day 0 as the benchmark
FIELD_FILE_DEFAULT_HOURS = 72.0
FIELD_FILE_MIN_POINTS = 6
FIELD_FILE_GAP_DAYS = 60.0
FIELD_FILE_MAX_ROWS = 20000
FIELD_FILE_MAX_CHARS = 900_000
FIELD_FILE_MAX_BYTES = 900_000


@lru_cache(maxsize=4)
def _field_ensemble(geom: str, n_phys: int, seed: int):
    return build_ensemble(_geo(geom), FIELD_PRIOR, n_phys=n_phys, n_conc=90, seed=seed, n_cells=N_CELLS)


def _truth_model(geom):
    tr = FIELD_TRUTH
    return WallModel(_geo(geom), cm2s_to_cm2day(tr["D_cm2_s"]), tr["K"], n_cells=40, grid_stretch=1.5)


def field_truth_values(tests, geom: str = FIELD_GEOMETRY, noise=True) -> list[float]:
    """SIMULATED first draws from the hidden synthetic truth for an executed schedule (stagnant between
    flushes, as in the engine), with log-normal lab noise keyed by the test (sigma = SIGMA)."""
    ts = check_schedule([StagnationTest(a, b) for a, b in tests])
    s = PipeState(_truth_model(geom))
    s.expose(FIELD_TRUTH["C_exp"], FIELD_TRUTH["T_exp_days"])
    s.flush()
    t, out = 0.0, {}
    for x in ts:
        if x.t_start > t:
            s.stagnate(x.t_start - t)
        s.flush()
        s.stagnate(x.tau)
        y = s.Cw
        if noise:
            rng = np.random.default_rng([20261213, int(round(x.t_start * 1000)), int(round(x.tau * 1000))])
            y *= math.exp(SIGMA * rng.standard_normal())
        out[(x.t_start, x.tau)] = float(y)
        t = x.t_sample
    return [out[(float(a), float(b))] for a, b in tests]


def field_default_observations(geom: str = FIELD_GEOMETRY):
    vals = field_truth_values(FIELD_DEFAULT_TESTS, geom)
    return [dict(t_start=a, tau=b, value=_r(v, 3) if v >= FIELD_DL_UGL else None, dl=FIELD_DL_UGL, source="simulated")
            for (a, b), v in zip(FIELD_DEFAULT_TESTS, vals)]


def _parse_field_obs(observations, qoi_start: float = FIELD_QOI.t_start, factor: float = 1.0,
                     require_dl: bool = False, max_rows: int = 40, dl_multiplier: float = 1.0):
    """Validate measurements. `factor` converts entered values and detection limits to ug/L (1 for ug/L,
    1000 for mg/L). With require_dl, every sampled row must state its own detection limit (custom mode)."""
    obs = []
    for i, o in enumerate(observations):
        n = i + 1
        try:
            a, b = float(o["t_start"]), float(o["tau"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"Row {n}: test start and stagnation must be numbers in days.")
        if not math.isfinite(a) or not 0 <= a <= 365:
            raise ValueError(f"Row {n}: test start must be between 0 and 365 days.")
        if not math.isfinite(b) or not 0 < b <= 30:
            raise ValueError(f"Row {n}: stagnation must be more than 0 and at most 30 days (0-720 hours).")
        raw_v = o.get("value")
        if raw_v in (None, "", "ND", "nd"):
            v = None
        else:
            try:
                v = float(raw_v)
            except (TypeError, ValueError):
                raise ValueError(f"Row {n}: measured value must be a number, blank or 'ND'.")
        raw_dl = o.get("dl")
        sampled = o.get("sampled", True) is not False
        if require_dl and sampled and raw_dl in (None, ""):
            raise ValueError(f"Row {n}: enter the laboratory detection limit for every sampled measurement.")
        if raw_dl in (None, ""):
            dl = FIELD_DL_UGL / factor
        else:
            try:
                dl = float(raw_dl)
            except (TypeError, ValueError):
                raise ValueError(f"Row {n}: detection limit must be a number (for example 0.5).")
        if v is not None and (not math.isfinite(v) or v < 0):
            raise ValueError(f"Row {n}: measured value must be a non-negative number (blank or 'ND' for a non-detect).")
        if not math.isfinite(dl) or dl <= 0:
            raise ValueError(f"Row {n}: the detection limit must be a positive number (for example 0.5).")
        v = None if v is None else v * factor
        dl = dl * factor * dl_multiplier
        if v is not None and not math.isfinite(v):
            raise ValueError(f"Row {n}: measured value is too large. Check the units.")
        if not math.isfinite(dl):
            raise ValueError(f"Row {n}: detection limit is too large. Check the units.")
        if v is not None and v > BENZENE_SOLUBILITY_UGL:
            raise ValueError(f"Row {n}: measured value {v:g} ug/L is above the solubility of benzene in water "
                             f"(about {BENZENE_SOLUBILITY_UGL:g} ug/L). Check the units.")
        if dl > BENZENE_SOLUBILITY_UGL:
            raise ValueError(f"Row {n}: detection limit {dl:g} ug/L is above the solubility of benzene in water "
                             f"(about {BENZENE_SOLUBILITY_UGL:g} ug/L). Check the units.")
        if dl < MIN_DL_UGL:
            raise ValueError(f"Row {n}: detection limit {dl:g} ug/L is below the supported minimum "
                             f"({MIN_DL_UGL:g} ug/L). Check the units.")
        obs.append((a, b, v, dl))
    if len(obs) > max_rows:
        raise ValueError(f"At most {max_rows} measurements.")
    check_schedule([StagnationTest(a, b) for a, b, _, _ in obs])
    if any(a + b > qoi_start + 1e-9 for a, b, _, _ in obs):
        raise ValueError(f"Tests must finish by day {qoi_start:g}, when the forecast target test starts.")
    return obs


def _check_field_forecast_day(day) -> float:
    """Field forecast start day: a whole day from 1 to 365 (default 57)."""
    if isinstance(day, bool):
        raise ValueError("Forecast day must be a whole number of days from 1 to 365.")
    try:
        value = float(day)
    except (TypeError, ValueError):
        raise ValueError("Forecast day must be a whole number of days from 1 to 365.")
    if not math.isfinite(value) or abs(value - round(value)) > 1e-9 or not 1 <= value <= 365:
        raise ValueError("Forecast day must be a whole number of days from 1 to 365.")
    return float(int(round(value)))


def field_analyze(observations=None, budget: int = 3, objective: str = "qoi_var", threshold: float = MCL_FED_UGL,
                  geometry: str | None = None, forecast_stagnation_hours=SAMPLE_WAIT_DEFAULT_HOURS,
                  forecast_day: float = FIELD_QOI.t_start,
                  n_phys: int = 300, seed: int = 0, slow_path: bool = False, dl_multiplier: float = 1.0,
                  wide_range: bool = False) -> dict:
    t0 = time.perf_counter()
    timing = {} if debug_timing_on() else None
    geom = geometry or FIELD_GEOMETRY
    if geom not in GEOMETRY_PRESETS:
        raise ValueError(f"Unknown pipe geometry {geom!r}.")
    hours = _parse_sample_wait_hours(forecast_stagnation_hours)
    qday = _check_field_forecast_day(forecast_day)
    if observations is None:
        observations = field_default_observations(geom)
    obs = _parse_field_obs(observations, qoi_start=qday, max_rows=FIELD_FILE_MAX_ROWS, dl_multiplier=dl_multiplier)
    budget, threshold = _check_design_inputs(obs, objective, budget, threshold)
    qoi = _sample_wait_qoi(qday, hours)
    window_end = qday - 3.0
    starts = FIELD_STARTS if abs(qday - FIELD_QOI.t_start) < 1e-9 else tuple(range(3, int(math.floor(window_end)), 3))
    ens = _copy_ens(_field_ensemble(geom, n_phys, seed))
    if timing is not None:
        timing["data check"] = time.perf_counter() - t0
    out = _line_analyze(ens, obs, observations, budget, objective, threshold, qoi, window_end,
                        starts, FIELD_DL_UGL, seed, t0, slow_path=slow_path, timing=timing)
    if wide_range:
        last_measured = max(o[0] for o in obs)
        delta = qday - last_measured
        if delta > 0:
            q = out["qoi"]["quantiles"]
            q["q05"], q["q95"] = _wide_range_bounds(q["q50"], q["q05"], q["q95"], delta)
        if delta > 0:
            out["qoi"]["wide_range_capped"] = _wide_range_cap_hit(delta)
    if hours > SAMPLE_WAIT_WARN_ABOVE_HOURS:
        out["diagnostics"]["warnings"].append(_sample_wait_warning(hours))
    out["diagnostics"]["warnings"].append(MODEL_LIMIT_LINE)
    out.update(mode="field", evidence="SIM", forecast_stagnation_hours=hours,
               kind="SIMULATED SITE (synthetic hidden truth; values are not real measurements)", units="ug/L",
               geometry=dict(name=geom, inner_radius_cm=GEOMETRY_PRESETS[geom][0], wall_cm=GEOMETRY_PRESETS[geom][1]))
    out["answer_rests_on"] = _build_answer_rests_on(out)
    out["what_this_means"] = _plain_meaning(out)
    if timing is not None:
        total = time.perf_counter() - t0
        timing["writing the answer"] = time.perf_counter() - timing.pop("_answer_start", time.perf_counter())
        line = _debug_timing_line(timing, total)
        out["debug_timing"] = line
        print(line, flush=True)
    return out


def sample_wait_quantiles(scenario: str, clean_inputs: dict, clean_options: dict, waits: list[int]) -> list[dict]:
    """Forecast quantiles for several sample waits from one fit of the same case.

    This is the fast path for the sample wait check: it fits the ensemble weights once, then
    predicts the forecast target at each wait. The fit, ensemble and target are the same ones
    used by field_analyze / custom_analyze, so a single wait gives the same quantiles.
    """
    if scenario == "field":
        qday = _check_field_forecast_day(clean_inputs.get("forecast_day", FIELD_QOI.t_start))
        geom = clean_inputs["geometry"]
        if geom not in GEOMETRY_PRESETS:
            raise ValueError(f"Unknown pipe geometry {geom!r}.")
        obs = _parse_field_obs(clean_inputs["observations"], qoi_start=qday, max_rows=FIELD_FILE_MAX_ROWS)
        sampled = [o.get("sampled", True) is not False for o in clean_inputs["observations"]]
        if not any(sampled):
            raise ValueError("At least one test must have been sampled (a value or a non-detect).")
        ens = _copy_ens(_field_ensemble(geom, 300, 0))
        adaptive_sigma_used = False
        slow_path = bool(clean_options.get("slow_path"))
    elif scenario == "custom":
        qday = float(clean_inputs["forecast_day"])
        geom, _ = custom_geometry(clean_inputs["material"], clean_inputs.get("inner_radius_cm"),
                                  clean_inputs.get("wall_cm"))
        obs = _parse_field_obs(clean_inputs["observations"], qoi_start=qday,
                               factor=CUSTOM_UNITS[clean_inputs["units"]], require_dl=True)
        sampled = [o.get("sampled", True) is not False for o in clean_inputs["observations"]]
        if not any(sampled):
            raise ValueError("At least one test must have been sampled (a value or a non-detect).")
        flow_blocked = bool((clean_options.get("flow_ramp") or clean_options.get("flow_uncertain"))
                            and _looks_like_stagnant_lab_protocol(obs))
        flow_uncertain_used = bool(clean_options.get("flow_uncertain")) and not flow_blocked
        flow_ramp_used = bool(clean_options.get("flow_ramp")) and not flow_blocked
        n_detected = sum(1 for (_, _, v, _), sm in zip(obs, sampled) if sm and v is not None)
        wall_uncertain = bool(clean_options.get("wall_uncertain"))
        wall_blocked = bool(wall_uncertain and _wall_option_not_used(geom[1]) is not None)
        wall_uncertain_used = wall_uncertain and not wall_blocked
        adaptive_sigma = bool(clean_options.get("adaptive_sigma"))
        adaptive_sigma_used = adaptive_sigma and not bool(adaptive_sigma and n_detected < 3)
        large_ensemble = bool(clean_options.get("large_ensemble"))
        large_blocked = bool(large_ensemble and sum(sampled) < 3)
        large_ensemble_used = large_ensemble and not large_blocked
        n_phys, n_conc = LARGE_ENSEMBLE if large_ensemble_used else (300, N_CONC)
        ens = _copy_ens(_custom_ensemble(geom[0], geom[1], int(n_phys), 0, wall_uncertain_used, n_conc,
                                         flow_uncertain=flow_uncertain_used, flow_ramp=flow_ramp_used))
        slow_path = bool(clean_options.get("slow_path"))
    else:
        raise ValueError("Sample wait check is not available for this scenario.")
    tests_obs = [StagnationTest(a, b) for a, b, _, _ in obs]
    update(ens, [(t, v, dl) for t, (_, _, v, dl), sm in zip(tests_obs, obs, sampled) if sm], SIGMA,
           executed=tests_obs, adaptive_sigma=adaptive_sigma_used)
    w = ens.weights()
    executed = check_schedule(tests_obs)
    out = []
    if slow_path:
        for wait in waits:
            qoi = _sample_wait_qoi(qday, int(wait))
            uq = ens.unit_predict(executed + [qoi])[:, -1]
            pq = uq[:, None] * ens.conc[None, :]
            out.append(_qd(weighted_quantiles(pq, w, QUANTS)))
    else:
        state = ens.state_after(executed)
        for wait in waits:
            qoi = _sample_wait_qoi(qday, int(wait))
            uq = ens.unit_predict_from([qoi], state)[:, -1]
            pq = uq[:, None] * ens.conc[None, :]
            out.append(_qd(weighted_quantiles(pq, w, QUANTS)))
    return out


def _check_design_inputs(obs, objective, budget, threshold):
    if not obs:
        raise ValueError("Enter at least one measurement.")
    if objective not in D_.OBJECTIVES:
        raise ValueError(f"objective must be one of {D_.OBJECTIVES}.")
    try:
        if isinstance(budget, bool):
            raise ValueError
        b = int(budget)
        if isinstance(budget, float) and not budget.is_integer():
            raise ValueError
        if isinstance(budget, str) and str(b).strip() != budget.strip():
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("Lab budget must be a whole number from 0 to 10.")
    if not 0 <= b <= 10:
        raise ValueError("Lab budget must be a whole number from 0 to 10.")
    try:
        threshold = float(threshold)
    except (TypeError, ValueError):
        raise ValueError("Threshold must be a number more than 0.")
    if not math.isfinite(threshold):
        raise ValueError("Threshold must be a number more than 0.")
    if objective == "exceed" and not threshold > 0:
        raise ValueError("Threshold must be positive.")
    return b, threshold


def _line_analyze(ens, obs, observations, budget, objective, threshold, qoi, window_end, starts, dl_future, seed, t0,
                  adaptive_sigma: bool = False, slow_path: bool = False, timing: dict | None = None):
    """Shared core of the field and custom modes: censored update over the executed (stagnant-between-flushes)
    schedule, rebound forecast for the target test `qoi`, and budgeted design over candidate tests
    (start in `starts`, stagnation in FIELD_TAUS, finishing by `window_end`). Values are in ug/L.
    adaptive_sigma=True (custom option, L19) estimates sigma from leave-one-out residuals of a first fit (each
    detected result is predicted by a fit that leaves it out) and refits; the estimated sigma is also used to
    score candidate tests in the sampling plan (the Designer). With the flag off both use SIGMA."""
    mark = time.perf_counter() if timing is not None else None
    tests_obs = [StagnationTest(a, b) for a, b, _, _ in obs]
    # Every flush must be in the schedule (executed); only sampled tests carry data.
    # Omitting unsampled flushes biases the history and can hide model mismatch.
    sampled = [o.get("sampled", True) is not False for o in observations]
    if not any(sampled):
        raise ValueError("At least one test must have been sampled (a value or a non-detect).")
    executed = check_schedule(tests_obs)
    # Long Field records: advance the executed schedule once for both the fit predictions and the
    # state used by the forecasts (same numbers as unit_predict + state_after).
    Uobs_pre = state_pre = pre_unit = None
    if not slow_path and len(obs) > 40 and not adaptive_sigma and tests_obs == executed:
        Uobs_pre, state_pre = ens.unit_predict_and_state(executed)
        pre_unit = (executed, Uobs_pre)
    diag = update(ens, [(t, v, dl) for t, (_, _, v, dl), s in zip(tests_obs, obs, sampled) if s], SIGMA,
                  executed=tests_obs, adaptive_sigma=adaptive_sigma, precomputed_unit=pre_unit)
    plan_sigma = diag.sigma_used if adaptive_sigma else SIGMA  # the plan scores next tests with the same noise level
    w = ens.weights()
    if timing is not None:
        timing["fit"] = time.perf_counter() - mark
        mark = time.perf_counter()
    now = max(t.t_sample for t in executed)
    # display: forecast of a single test with the target wait starting at each day after the executed schedule
    step = max(3, int(math.ceil(max(qoi.t_start - now, 1.0) / 18)))
    first_day = int(math.ceil(now - 1e-9))
    last_day = int(math.floor(qoi.t_start + 1e-9))
    disp_days = sorted({first_day} | set(range(first_day, last_day + 1, step)) | {last_day})
    disp = [StagnationTest(float(s), float(qoi.tau)) for s in disp_days if s >= now - 1e-9]
    if slow_path:
        Uq = ens.unit_predict(executed + [qoi])[:, -1]
        Udisp = np.column_stack([ens.unit_predict(executed + [d])[:, -1] for d in disp]) if disp else np.zeros((ens.n_phys, 0))
        Uobs = ens.unit_predict(executed)
    else:
        if state_pre is not None:
            state, Uobs = state_pre, Uobs_pre
        else:
            state = ens.state_after(executed)
            Uobs = ens.unit_predict(executed)
        Uq = ens.unit_predict_from([qoi], state)[:, -1]
        Udisp = (np.column_stack([ens.unit_predict_from([d], state)[:, -1] for d in disp])
                 if disp else np.zeros((ens.n_phys, 0)))
    Pq = Uq[:, None] * ens.conc[None, :]
    Pd = Udisp[:, None, :] * ens.conc[None, :, None]
    p_exc = float(w[Pq > threshold].sum()) if threshold > 0 else None
    wu = _uniform(ens)
    bands = _bands_from(Pd, w)
    prior_bands = _bands_from(Pd, wu)
    q_quant = _qd(weighted_quantiles(Pq, w, QUANTS))
    q_prior = _qd(weighted_quantiles(Pq, wu, QUANTS))
    diagnostics = _diag(diag, ens, dl_future, plan_sigma=plan_sigma)
    if timing is not None:
        timing["forecasts"] = time.perf_counter() - mark
        mark = time.perf_counter()

    cand = [StagnationTest(float(a), float(b)) for a in starts for b in FIELD_TAUS
            if a >= now - 1e-9 and a + b <= window_end + 1e-9]
    des = Designer(ens, qoi, plan_sigma, dl_future, n_particles=1000, n_futures=150, seed=seed,
                   objective=objective, threshold=threshold if objective == "exceed" else None, slow_path=slow_path)
    plan_out, candidates, strategies, plan_meta = [], [], [], {}
    if cand and budget > 0:
        plan = des.greedy(cand, budget, now=now)
        plan_meta = _plan_meta(plan)
        chosen = set(plan.tests)
        for c in cand:
            candidates.append(dict(t_start=c.t_start, tau=c.tau, reduction=_r(plan.candidate_scores.get(c)),
                                   eig_bits=_r(plan.candidate_eig_bits.get(c)), chosen=c in chosen))
        for k, st in enumerate(plan.steps):
            plan_out.append(dict(rank=k + 1, t_start=st.test.t_start, tau=st.test.tau, reduction=_r(st.reduction),
                                 expected_objective_after=_r(st.expected_objective), eig_bits=_r(st.eig_bits),
                                 why=_explain_field(st, k, objective, threshold, qoi.t_start, qoi.tau)))
        horizon = window_end
        sel = {
            "optimizer": plan.tests,
            "conventional": D_.baseline_conventional(cand, budget, now, tau=3.0, past=executed),
            "uniform": D_.baseline_uniform(cand, budget, now, horizon, tau=3.0, past=executed),
            "max_variance": D_.baseline_max_variance(des, cand, budget, now, past=executed),
            "max_conc": D_.baseline_max_concentration(des, cand, budget, now, past=executed),
        }
        for key, name, desc in STRATEGIES:
            if key == "random":
                ev = float(np.mean([des.expected_objective(D_.baseline_random(cand, budget, now, seed=s, past=executed))
                                    for s in range(20)]))
                picks = D_.baseline_random(cand, budget, now, seed=0, past=executed)
            else:
                picks = sel[key]
                ev = des.expected_objective(picks)
            strategies.append(dict(key=key, name=name, desc=desc, expected_objective=_r(ev),
                                   tests=[dict(t_start=t.t_start, tau=t.tau) for t in picks]))
    cur_obj = _r(des.expected_objective([]))
    if timing is not None:
        timing["strategies"] = time.perf_counter() - mark
        mark = time.perf_counter()

    obs_fit = _obs_fit_bands(Uobs, ens.conc, w)
    histories = _histories(ens, Uobs)
    marginals = parameter_marginals(ens)
    marginal_hists = _marginal_hists(ens)
    if timing is not None:
        timing["chart data"] = time.perf_counter() - mark
        timing["_answer_start"] = time.perf_counter()
    return dict(
        display=[dict(t_start=d.t_start, tau=d.tau) for d in disp],
        bands=bands, prior_bands=prior_bands,
        observations=[dict(t_start=a, tau=b, value=v, dl=dl, sampled=sm) for (a, b, v, dl), sm in zip(obs, sampled)],
        obs_fit=obs_fit,
        qoi=dict(t_start=qoi.t_start, tau=qoi.tau, stagnation_hours=int(round(qoi.tau * 24)), label=qoi.label,
                 quantiles=q_quant, prior_quantiles=q_prior, p_exceed=_r(p_exc), threshold=threshold),
        objective=objective, current_objective=cur_obj, now=now,
        diagnostics=diagnostics,
        marginals=marginals, marginal_hists=marginal_hists,
        histories=histories,
        candidates=candidates, plan=plan_out, plan_meta=plan_meta, budget=budget, strategies=strategies,
        thresholds=dict(federal_mcl=MCL_FED_UGL, california_mcl=MCL_CA_UGL),
        runtime_s=_r(time.perf_counter() - t0, 3),
    )


def _explain_field(st, k, objective, threshold, qday: float = 57.0, qoi_tau: float = 3.0):
    t = st.test
    hrs = t.tau * 24
    dur = f"{hrs:.0f}-h"
    wait_hours = int(round(qoi_tau * 24))
    wait_text = f"{SAMPLE_WAIT_LABEL}: {wait_hours} hours"
    target = {"exceed": f"whether the day-{qday:g} first draw ({wait_text}) exceeds {threshold:g} ug/L (modelled)",
              "qoi_var": f"the day-{qday:g} forecast ({wait_text})", "eig": "which history is true",
              "history_var": "the exposure concentration and duration"}[objective]
    s = (f"Flush on day {t.t_start:g}, hold a {dur} stagnation, collect the first draw. Expected information about "
         f"the history: {st.eig_bits:.2f} bits; expected uncertainty reduction about {target}: {st.reduction:.3g} "
         f"(relative score, higher is more useful) "
         f"(credited only for what the measurement teaches, not for the flush itself).")
    if k > 0:
        s += " Chosen given the earlier tests in this plan."
    return s


def field_reveal(t_start: float, tau: float, observations, geometry: str | None = None) -> dict:
    geom = geometry or FIELD_GEOMETRY
    prev = [(float(o["t_start"]), float(o["tau"])) for o in (observations or [])]
    sched = prev + [(float(t_start), float(tau))]
    v = field_truth_values(sched, geom)[-1]
    return dict(t_start=t_start, tau=tau, value=_r(v, 3) if v >= FIELD_DL_UGL else None, dl=FIELD_DL_UGL,
                source="simulated", note="SIMULATED from the synthetic hidden truth with log-normal noise.")


def field_scenario_frames(D_cm2_s, K, C_exp, T_exp_days, tests, geometry: str | None = None) -> dict:
    """Exposure (held) -> first flush -> line stagnant between tests (engine assumption) -> stagnation tests."""
    geom = geometry or FIELD_GEOMETRY
    ra, wall = GEOMETRY_PRESETS[geom] if isinstance(geom, str) else geom
    ops = [dict(op="expose", C=C_exp, days=T_exp_days, label="Contaminated water held in pipe"),
           dict(op="flush", label="First flush (wall inventory retained)")]
    t = 0.0
    for x in check_schedule([StagnationTest(float(o["t_start"]), float(o["tau"])) for o in tests]):
        if x.t_start > t:
            ops.append(dict(op="stagnate", phase="idle", days=x.t_start - t, label="Line idle (stagnant, not sampled)"))
        ops.append(dict(op="flush", label=f"Test flush, day {x.t_start:g}"))
        ops.append(dict(op="stagnate", days=x.tau, label=f"Stagnation test ({x.tau * 24:.0f} h)", sample=True,
                        flush_after=False))
        t = x.t_sample
    out = simulate_frames(ra, wall, D_cm2_s, K, ops)
    out["t_offset"] = -T_exp_days
    return out


# ---------------------------------------------------------------------------
# Custom investigation mode (USER-PROVIDED measurements; forecasts are SIMULATED model output)
# ---------------------------------------------------------------------------
CUSTOM_MATERIALS = {"HDPE": "High-density polyethylene (HDPE)", "PEX": "Cross-linked polyethylene (PEX)"}
CUSTOM_UNITS = {"ug/L": 1.0, "mg/L": 1000.0}  # factor to ug/L
CUSTOM_LIMITS = dict(inner_radius_cm=(0.3, 3.0), wall_cm=(0.1, 1.0), forecast_day=(1.0, 365.0),
                     forecast_stagnation_hours=SAMPLE_WAIT_LIMITS)


def _parse_sample_wait_hours(hours) -> int:
    """Validate the target wait: a whole number of hours from 1 to 2000."""
    if isinstance(hours, bool):
        raise ValueError(SAMPLE_WAIT_RULE)
    try:
        value = float(hours)
    except (TypeError, ValueError):
        raise ValueError(SAMPLE_WAIT_RULE)
    if not math.isfinite(value) or abs(value - round(value)) > 1e-9:
        raise ValueError(SAMPLE_WAIT_RULE)
    whole = int(round(value))
    if not SAMPLE_WAIT_LIMITS[0] <= whole <= SAMPLE_WAIT_LIMITS[1]:
        raise ValueError(SAMPLE_WAIT_RULE)
    return whole


def _sample_wait_warning(hours: int) -> str:
    return SAMPLE_WAIT_WARNING


def _sample_wait_qoi(qday: float, hours: int) -> StagnationTest:
    tau = hours / 24.0
    return StagnationTest(float(qday), tau,
                          f"day-{float(qday):g} forecast; {SAMPLE_WAIT_LABEL}: {hours} hours; "
                          f"first draw on day {float(qday) + tau:g}")
# Range of the 8 measured lab pipes behind the K and D priors (SI Table S1); outside it the physics extrapolates.
MEASURED_RANGE = dict(inner_radius_cm=(min(v[0] for v in GEOMETRY_PRESETS.values()), max(v[0] for v in GEOMETRY_PRESETS.values())),
                      wall_cm=(min(v[1] for v in GEOMETRY_PRESETS.values()), max(v[1] for v in GEOMETRY_PRESETS.values())))
CUSTOM_ASSUMPTIONS = [
    "Measurements are as entered by the user and are not checked against any laboratory record. Forecasts, "
    "histories and plans are SIMULATED model output.",
    "Day 0 is the first flush after contaminated water stopped entering the line. Exposure is modelled as "
    "contaminated water held in the pipe for 1-60 days at 0.01-100,000 ug/L, ending at day 0.",
    "Between tests the line is assumed stagnant (not used), the condition the EPA physics was validated for. "
    "If water was used normally between tests, the wall empties faster and the model may overestimate later rebound.",
    "Every flush since day 0 must be entered, including flushes that were not sampled; an omitted flush changes "
    "the wall inventory and can hide a model mismatch.",
    "Wall diffusivity D and partition coefficient K are not measured for your pipe: they are drawn from ranges set to "
    "span, with margin, the values EPA fitted on 10 HDPE and PEX-b lab pipes at 19-22 C (EPA: D 0.84-3.8e-9 cm2/s, "
    "K 23-26; modelled: D 0.2-6e-9 cm2/s, K 21-27).",
    "Future tests in the plan are assumed to have the same detection limit as the latest sampled measurement. "
    "Non-detects are treated as censored below the detection limit, never as zero or as proof of absence.",
]
# Opt-in (limitation L17): vary the entered wall only in a narrow band around it. The earlier 0.25-3.0 x span
# let forecasts use walls outside the measured lab-pipe range on a real case; the clamp is 0.8-1.25 x the entered
# value (still log-uniform, as a fourth LHS dimension).
WALL_UNCERTAINTY_ASSUMPTION = (
    "Pipe wall thickness is treated as uncertain around the entered value (option chosen by the user): each modelled "
    "history draws it between 0.8 and 1.25 times the wall thickness entered (log-uniform, so values near the entered "
    "wall are more likely). This keeps the wall close to the entered value; the inner radius is not varied, and "
    "results are only as good as the entered dimensions. It does not find or correct the wall: a wrong wall entry "
    "gives a wrong result. It mostly helps when the wall you entered is close to the real wall; it cannot rescue a "
    "wall typed far wrong. With this option on, the app also runs three quick forecasts with the wall at 0.8, "
    "1.0 and 1.25 times the entered value and reports the three forecast answers and their spread as a percent "
    "of the entered-wall answer in step 3 Diagnostics and the export. It does not use a threshold or show a "
    "warning banner.")
# Opt-in (limitation L19, experimental): the lab error scale may be larger than the assumed sigma = 0.15. The fit
# starts at 0.15, estimates sigma from leave-one-out residuals of a first fit (each detected result is predicted by a
# fit that leaves it out; root-mean-square with the sqrt((n-1)/n) adjustment; at least 3 detections), raises sigma
# if the residuals are larger, and refits. Sigma is never lowered.
ADAPTIVE_SIGMA_ASSUMPTION = ("Lab error scale (sigma) is estimated from the residuals of the entered results (option "
                             "chosen by the user): the fit starts at sigma = 0.15, and each detected result is compared "
                             "with a fit that leaves that result out (leave-one-out residuals). Their root-mean-square, "
                             "with the finite-sample adjustment sqrt((n-1)/n), raises sigma when it is larger (never "
                             "lowers it; at least 3 detected results needed), and the fit is repeated. The same sigma is "
                             "used when the plan scores candidate tests. The model-mismatch warning is still checked at "
                             "the starting noise level, so a higher noise estimate does not remove it; a high "
                             "noise estimate can also mean the model fits the data badly, not only that the lab is noisy.")
# Opt-in (follow-up to the control after-plan study): a larger, finer prior ensemble for the forecast and the plan.
# 900 physics draws x 270 concentration levels = 243,000 scenarios instead of the default 300 x 90 = 27,000.
LARGE_ENSEMBLE_ASSUMPTION = ("Options chosen by the user: the forecast and the sampling plan use a larger history "
                             "ensemble (900 physics draws x 270 concentration levels = 243,000 simulated histories; the "
                             "default is 300 x 90 = 27,000). It takes longer to build and to refit and gives a better "
                             "calibrated 90% interval (about 1.6% wider in the control case and more in the simulated "
                             "mismatch cases).")
# Opt-in (L19 flow follow-up): the line may have been used (clean-water flow) between tests. Equal prior weight over
# three structures: stagnant gaps (default), full-gap flow (existing engine structure), and partial flow with an
# unknown fraction f ~ U(0,1) of each gap (at the end of the gap), estimated from the entered results.
FLOW_UNCERTAINTY_ASSUMPTION = (
    "Water may have been used between tests (option chosen by the user): the model averages over three equal-weight "
    "alternatives: (1) stagnant gaps (the default assumption), (2) clean-water flowing use for the whole gap, and "
    "(3) stagnant first then flowing for an unknown fraction of each gap (drawn uniformly from 0 to 1 and estimated "
    "from the entered results). Flowing use is outside the conditions the EPA physics was validated for, and a flow "
    "that changes over time is not modelled. If every test starts as the previous one ends (a lab soak or "
    "changeout series), a flow answer is not supported by the protocol; the app blocks the flow option and uses the "
    "stagnant answer instead. The switch stays on, but the run uses the stagnant model.")
# Opt-in (L19 flow-ramp follow-up): as flow_uncertain, plus a fourth equal-weight structure for a steady rising ramp
# across the positive gaps between tests: flowing fraction starts f0 ~ U(0, 0.30) and rises by s ~ U(0.05, 0.28)
# per gap (fraction clipped to [0, 1]), with the flowing part first in each gap. The engine draws f0 and s as two
# more Latin-hypercube dimensions inside the ramp structure only; the other three structures keep slope 0.
FLOW_RAMP_ASSUMPTION = (
    "Water may have been used between tests in a steadily rising pattern (option chosen by the user): the model "
    "averages over four alternatives: (1) stagnant gaps (the default assumption), (2) clean-water flowing use for "
    "the whole gap, (3) stagnant first then flowing for an unknown fraction of each gap (drawn uniformly from 0 to "
    "1 and estimated from the entered results), and (4) a steady rising ramp where the flowing fraction of each gap "
    "starts between 0 and 0.3 and rises by 0.05 to 0.28 per gap (flowing part first in each gap), also estimated "
    "from the entered results. The ramp alternative is given half the prior weight and the other three share the "
    "other half (1/6 each), because an equal-weight mix under-covered the medium ramp in the simulated study. "
    "Flowing use is outside the conditions the EPA physics was validated for; this remains simulated and "
    "experimental. If every test starts as the previous one ends (a lab soak or changeout series), a flow answer "
    "is not supported by the protocol; the app blocks the flow option and uses the stagnant answer instead. The "
    "switch stays on, but the run uses the stagnant model.")


def custom_geometry(material: str, inner_radius_cm: float | None, wall_cm: float | None) -> tuple[tuple[float, float], list[str]]:
    """Validate a user-entered polyethylene pipe; return ((r, wall) rounded to 0.001 cm, applicability warnings)."""
    if material not in CUSTOM_MATERIALS:
        raise ValueError("Only polyethylene pipe (HDPE or PEX) is supported: the physics and its parameters were "
                         "measured on polyethylene. Copper, PVC and other materials are out of scope.")
    vals = {}
    for k, v, label, Label in (("inner_radius_cm", inner_radius_cm, "inner radius", "Inner radius"),
                               ("wall_cm", wall_cm, "wall thickness", "Wall thickness")):
        lo, hi = CUSTOM_LIMITS[k]
        if v is None or (isinstance(v, str) and not v.strip()):
            raise ValueError(f"Enter the {label} in cm ({lo:g}-{hi:g}).")
        try:
            x = float(v)
        except (TypeError, ValueError):
            raise ValueError(f"Enter a number for the {label} in cm ({lo:g}-{hi:g}).")
        if not (math.isfinite(x) and lo <= x <= hi):
            raise ValueError(f"{Label} must be {lo:g}-{hi:g} cm (got {x:g}).")
        vals[k] = round(x, 3)
    warns = []
    for k, lab in (("inner_radius_cm", "inner radius"), ("wall_cm", "wall thickness")):
        lo, hi = MEASURED_RANGE[k]
        if not (lo <= vals[k] <= hi):
            warns.append(f"OUTSIDE MEASURED RANGE: the {lab} ({vals[k]:g} cm) is outside the {lo:g}-{hi:g} cm range of "
                         f"the lab pipes behind the model's parameters. The physics extrapolates; treat results as "
                         f"less reliable.")
    return (vals["inner_radius_cm"], vals["wall_cm"]), warns


STAGNANT_PROTOCOL_WARNING = (
    "STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED. Every test starts as the previous test ends, with no idle gap. "
    "A lab soak or bench changeout series looks like this, with water standing still between tests. The flow "
    "answer is not supported by this protocol, so the app blocked the flow option and used the stagnant answer "
    "instead. Use the stagnant answer, not a flow estimate. The flow switch stays on, but it did not change this "
    "result (other selected options still apply).")

FLOW_BLOCKED_STAGNANT_ASSUMPTION = (
    "Flow option chosen by the user, but the entered tests form a stagnant soak protocol: every test starts as "
    "the previous test ends, with no idle gap. The flow answer is not supported by this protocol and was blocked; "
    "the forecast and the plan use the stagnant model instead. The flow switch stays on, and other selected "
    "options still apply.")

WALL_OPTION_NOT_USED = (
    "WALL OPTION NOT USED. The entered wall thickness ({wall:g} cm) is too far from the measured lab-pipe range "
    "{lo:g}-{hi:g} cm: the 0.8-1.25x wall range ({blo:g}-{bhi:g} cm) cannot reach it. The wall option did not "
    "apply; the forecast and the plan kept the entered wall fixed. The switch stays on.")
ADAPTIVE_SIGMA_NOT_USED = (
    "NOISE OPTION NOT USED. {count} At least 3 detected results are needed to estimate the lab noise level, so "
    "sigma stayed at {sigma:g} for the forecast and the plan. The switch stays on.")
LARGE_ENSEMBLE_NOT_USED = (
    "LARGER ENSEMBLE OPTION NOT USED. {count} At least 3 tests with lab results are needed before the larger "
    "900x270 history ensemble is used, so the forecast and the plan used the default 300x90 ensemble instead. "
    "The switch stays on.")
RAMP_FALLING_FLOW_WARNING = (
    "RAMP OPTION LIMIT. The ramp option only models a rising flow fraction between tests; it has no falling-ramp "
    "case. For a falling flow the ramp option does not apply, and a flow answer is not supported. The four-case "
    "mixture still runs.")
MODEL_LIMIT_LINE = (
    "MODEL LIMIT. No switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall. "
    "The custom and field model assumes contaminated water stayed at a constant concentration and the outer "
    "wall is open to the surroundings.")


def _wall_option_not_used(wall_cm: float) -> str | None:
    """Return the not-used line when the 0.8-1.25x wall band cannot reach the measured lab-pipe range."""
    lo, hi = MEASURED_RANGE["wall_cm"]
    blo, bhi = wall_cm * WALL_UNCERTAINTY_SPAN[0], wall_cm * WALL_UNCERTAINTY_SPAN[1]
    if bhi < lo - 1e-12 or blo > hi + 1e-12:
        return WALL_OPTION_NOT_USED.format(wall=wall_cm, lo=lo, hi=hi, blo=blo, bhi=bhi)
    return None


def _count_line(n: int, thing: str, plural: str | None = None) -> str:
    """Plain sentence for a small count, e.g. 'Only 2 detected results were entered.'"""
    if n == 0:
        return f"No {plural or thing + 's'} were entered."
    if n == 1:
        return f"Only 1 {thing} was entered."
    return f"Only {n} {plural or thing + 's'} were entered."


def _looks_like_stagnant_lab_protocol(obs) -> bool:
    """True when every test starts exactly as the previous one ends (no idle gap), like a lab changeout chain."""
    rows = sorted((float(a), float(b)) for a, b, _, _ in obs)
    if len(rows) < 2:
        return False
    return all(abs(nxt[0] - (prev[0] + prev[1])) <= 1e-6 for prev, nxt in zip(rows, rows[1:]))


def _check_row_order(observations):
    """Rows must be entered in time order, earliest flush first."""
    prev = None
    for i, o in enumerate(observations):
        try:
            a = float(o["t_start"])
        except (KeyError, TypeError, ValueError):
            return  # _parse_field_obs reports malformed rows
        if prev is not None and a < prev[0] - 1e-9:
            raise ValueError(f"Row {i + 1} starts on day {a:g}, before row {prev[1]} on day {prev[0]:g}. "
                             f"Enter rows in time order, earliest flush first.")
        prev = (a, i + 1)


def _check_no_overlap(observations):
    """Readable overlap message naming rows (each test's flush starts a new stagnation, so windows cannot overlap)."""
    rows = []
    for i, o in enumerate(observations):
        try:
            rows.append((float(o["t_start"]), float(o["tau"]), i + 1))
        except (KeyError, TypeError, ValueError):
            return  # _parse_field_obs reports malformed rows
    rows.sort(key=lambda x: (x[0], x[2]))
    for (a1, b1, i1), (a2, _, i2) in zip(rows, rows[1:]):
        if a2 < a1 + b1 - 1e-9:
            raise ValueError(f"Rows {i1} and {i2} overlap: the test flushed on day {a1:g} stands until day "
                             f"{a1 + b1:g}, but the next flush is on day {a2:g}. Each flush ends the previous "
                             f"stagnation; correct the days or stagnation times.")


@lru_cache(maxsize=32)
def _custom_ensemble(ra: float, wall: float, n_phys: int, seed: int, wall_uncertain: bool = False,
                     n_conc: int = N_CONC, flow_uncertain: bool = False, flow_ramp: bool = False):
    geom = PipeGeometry(ra, wall)
    if flow_ramp:
        span = {"wall_span": WALL_UNCERTAINTY_SPAN} if wall_uncertain else {}
        base = dict(mode="held", outer_bc="sink", wall_factor=1.0)
        structures = [
            dict(name="stagnant gaps (default)", **base, **span),
            dict(name="full-gap flowing use", between="flow", **base, **span),
            dict(name="partial flowing use (fraction of each gap)", flow_fraction_range=(0.0, 1.0), flow_order="last",
                 **base, **span),
            dict(name="steady rising flow ramp (start fraction and slope per gap)",
                 flow_fraction_range=(0.0, 0.30), flow_slope_range=(0.05, 0.28), flow_order="first",
                 **base, **span),
        ]
        return build_structural_ensemble(geom, FIELD_PRIOR, structures=structures, n_phys_per=int(n_phys) // 4,
                                         n_conc=n_conc, seed=seed, n_cells=N_CELLS,
                                         structure_weights=(1.0 / 6.0, 1.0 / 6.0, 1.0 / 6.0, 0.5))
    if flow_uncertain:
        span = {"wall_span": WALL_UNCERTAINTY_SPAN} if wall_uncertain else {}
        base = dict(mode="held", outer_bc="sink", wall_factor=1.0)
        structures = [
            dict(name="stagnant gaps (default)", **base, **span),
            dict(name="full-gap flowing use", between="flow", **base, **span),
            dict(name="partial flowing use (fraction of each gap)", flow_fraction_range=(0.0, 1.0), flow_order="last",
                 **base, **span),
        ]
        return build_structural_ensemble(geom, FIELD_PRIOR, structures=structures, n_phys_per=int(n_phys) // 3,
                                         n_conc=n_conc, seed=seed, n_cells=N_CELLS)
    return build_ensemble(geom, FIELD_PRIOR, n_phys=n_phys, n_conc=n_conc, seed=seed, n_cells=N_CELLS,
                          wall_factor_range=WALL_UNCERTAINTY_SPAN if wall_uncertain else None)


@lru_cache(maxsize=32)
def _wall_sensitivity_medians_cached(geom, obs_key, tests_key, qoi_t, qoi_tau, qoi_label, n_phys, n_conc,
                                     seed, flow_uncertain, flow_ramp, adaptive_sigma):
    obs = [(StagnationTest(a, b), v, dl) for a, b, v, dl in obs_key]
    tests_obs = [StagnationTest(a, b, label) for a, b, label in tests_key]
    qoi = StagnationTest(qoi_t, qoi_tau, qoi_label)
    medians = {}
    for factor in WALL_SENSITIVITY_FACTORS:
        base = _custom_ensemble(geom[0], geom[1] * factor, int(n_phys), seed, False, n_conc,
                                flow_uncertain=flow_uncertain, flow_ramp=flow_ramp)
        ens = _copy_ens(base)
        update(ens, obs, SIGMA, executed=tests_obs, adaptive_sigma=adaptive_sigma)
        p = ens.predict(list(tests_obs) + [qoi])[:, :, -1]
        medians[factor] = float(weighted_quantiles(p, ens.weights(), [0.5])[0])
    return tuple((factor, medians[factor]) for factor in WALL_SENSITIVITY_FACTORS)


def clear_wall_check_cache():
    _wall_sensitivity_medians_cached.cache_clear()


def _wall_sensitivity_medians(geom, obs, tests_obs, qoi, n_phys: int = 300, n_conc: int = N_CONC,
                              seed: int = 0, flow_uncertain: bool = False, flow_ramp: bool = False,
                              adaptive_sigma: bool = False) -> dict:
    """Quick QOI forecast medians with the wall fixed at 0.8x, 1x and 1.25x the entered wall.

    Uses the same model options as the main fit (flow, adaptive sigma), the same observations and the
    then-current seed, but never the sampling plan. The three fixed-wall ensembles use the quick 300x90
    setting even when the large ensemble is requested, and the result is cached for repeat runs.
    """
    obs_key = tuple((float(t.t_start), float(t.tau), None if v is None else float(v), float(dl))
                    for t, v, dl in obs)
    tests_key = tuple((float(t.t_start), float(t.tau), t.label) for t in tests_obs)
    cached = _wall_sensitivity_medians_cached(
        (float(geom[0]), float(geom[1])), obs_key, tests_key, float(qoi.t_start), float(qoi.tau), qoi.label,
        int(n_phys), int(n_conc), int(seed), bool(flow_uncertain), bool(flow_ramp), bool(adaptive_sigma))
    return dict(cached)


def _wall_check(geom, fit_obs, tests_obs, qoi, seed=0, flow_uncertain=False, flow_ramp=False, adaptive_sigma=False) -> dict:
    medians = _wall_sensitivity_medians(geom, fit_obs, tests_obs, qoi, seed=seed, flow_uncertain=flow_uncertain,
                                        flow_ramp=flow_ramp, adaptive_sigma=adaptive_sigma)
    return wall_check_result(medians[0.8], medians[1.0], medians[1.25])


# ---------------------------------------------------------------------------
# "What this answer rests on": plain block, top warnings, option sensitivity
# ---------------------------------------------------------------------------
OPTION_SPECS = (
    ("wall_uncertain", "wall thickness uncertain", "wall option"),
    ("adaptive_sigma", "lab noise estimated from my results", "lab-noise option"),
    ("large_ensemble", "larger history ensemble", "larger-ensemble option"),
    ("flow_uncertain", "flowing use between tests", "flowing-use option"),
    ("flow_ramp", "rising flow between tests", "rising-flow option"),
)
_EDGE_WARN_RE = re.compile(
    r"^Posterior weight piles up at the (lower|upper) edge of the (D|T_exp(?:_days)?|C_exp|K) range "
    r"\((\d+)% of weight in the outer 10%\)")


def _plain3(v) -> str:
    """Plain number with at most three decimal places."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "–"
    if not math.isfinite(x):
        return "–"
    s = f"{x:.3f}"
    s = s.rstrip("0").rstrip(".")
    return s if s else "0"


def _plain_meaning(r: dict, range_check=None) -> str:
    """One plain paragraph of what the result means."""
    mode = r.get("mode")
    q = (r.get("qoi") or {}).get("quantiles") or {}
    q05, q50, q95 = q.get("q05"), q.get("q50"), q.get("q95")
    if mode == "epa":
        day = (r.get("qoi") or {}).get("day", EPA_QOI_DAY)
    else:
        day = r.get("forecast_day", (r.get("qoi") or {}).get("t_start", 57))
    units = r.get("units", "")
    unit = "µg/L" if units == "ug/L" else units
    p = (r.get("qoi") or {}).get("p_exceed")
    if p is None:
        chance = "unknown"
    elif p <= 0.01:
        chance = "under 1 in 100"
    elif p >= 0.99:
        chance = "over 99 in 100"
    else:
        chance = f"about {round(100 * float(p))} in 100"
    plan = r.get("plan") or []
    wait = None
    if plan:
        wait = plan[0].get("t_start", plan[0].get("day"))
    parts = [f"On day {_plain3(day)} the middle estimate is {_plain3(q50)} {unit}.",
             f"The true value is likely between {_plain3(q05)} and {_plain3(q95)} {unit}.",
             f"The chance of going above the limit is {chance}."]
    if wait is not None:
        parts.append(f"The plan waits {_plain3(wait)} days before the first check.")
    para = " ".join(parts)
    if isinstance(range_check, dict):
        rows = range_check.get("rows")
        if isinstance(rows, list) and rows:
            first = rows[0] or {}
            low = first.get("low", first.get("q05"))
            high = first.get("high", first.get("q95"))
            para += (f" If the settings change, the range moves to {_plain3(low)} to {_plain3(high)} {unit} "
                     f"on the first setting.")
    return para


def _plain_num(v) -> str:
    """Plain number for the rests-on block (2 decimals below 100, whole numbers above)."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "–"
    if not math.isfinite(x):
        return "–"
    ax = abs(x)
    if ax >= 100:
        return f"{x:.0f}"
    if ax >= 10:
        return f"{x:.1f}".rstrip("0").rstrip(".")
    if ax >= 0.1:
        return f"{x:.2f}"
    if ax == 0:
        return "0"
    return f"{x:.3g}"


def _plain_range(q05, q95) -> str:
    return f"{_plain_num(q05)}–{_plain_num(q95)}"


def _plain_warning(w: str) -> str:
    """One plain sentence for a warning, used in the short rests-on block."""
    if w.startswith("Model mismatch:"):
        return "Model mismatch: no modelled history fits the measurements, so do not rely on this forecast."
    if w.startswith("STAGNANT SOAK PROTOCOL"):
        return "Flow answer blocked: back-to-back tests have no idle gap, so the forecast uses the stagnant model."
    if w.startswith("WALL OPTION NOT USED"):
        return "Wall option not used: the entered wall is too far from the measured lab-pipe range, so it was kept fixed."
    if w.startswith("NOISE OPTION NOT USED"):
        return "Lab-noise option not used: fewer than 3 detected results were entered, so sigma stayed at 0.15."
    if w.startswith("LARGER ENSEMBLE OPTION NOT USED"):
        return "Larger-ensemble option not used: fewer than 3 tests have lab results, so the default ensemble was used."
    if w.startswith("RAMP OPTION LIMIT"):
        return "Rising-flow limit: only a rising flow is modelled; the four-case flow mixture still runs."
    if w.startswith("OUTSIDE MEASURED RANGE"):
        return "Outside measured range: a pipe dimension is outside the lab-pipe range behind the model, so the physics extrapolates."
    if w.startswith("LONG HORIZON"):
        return "Long horizon: the forecast is far beyond the latest test; normal use would change the result."
    if w.startswith("NO ROOM FOR NEW TESTS"):
        return "No room for new tests: no candidate test fits before the forecast day."
    m = _EDGE_WARN_RE.match(w)
    if m:
        side, var, pct = m.groups()
        var = "T_exp_days" if var.startswith("T_exp") else var
        label = {"D": "Wall diffusivity D", "T_exp_days": "Exposure duration",
                 "C_exp": "Exposure concentration", "K": "Partition coefficient K"}[var]
        pos = "top" if side == "upper" else "bottom"
        if var == "K":
            return f"{label} sits at the {pos} edge of its modelled range; the pipe material may differ from the lab pipes."
        return f"{label} sits at the {pos} edge of its modelled range ({pct}% of weight in the outer 10%), so the forecast may be biased."
    if w.startswith("Posterior weight piles up at the") and "partition-coefficient" in w:
        pos = "top" if "upper edge" in w else "bottom"
        return f"Partition coefficient K sits at the {pos} edge of its modelled range; the pipe material may differ from the lab pipes."
    if w.startswith("Only ~"):
        return "Low effective sample size: only a few physics scenarios carry weight, so the numbers are coarse."
    if w.startswith("Only ") and "detected result" in w:
        return "Few detected results: with fewer than 3, a wrong model usually cannot be detected yet."
    if w.startswith("STRUCTURE:"):
        return "Structure note: the data favour another flow or wall structure; the forecast averages over the structures."
    if w.startswith("All results are non-detects"):
        return "All results are non-detects; this is not proof of absence."
    if w.startswith("MODEL LIMIT"):
        return "Model limit: no switch adds batch exposure or a sealed outer pipe wall."
    return w


def _warning_rank(w: str) -> tuple[int, int]:
    if w.startswith("MODEL MISMATCH"):
        return (0, 0)
    if w.startswith("STAGNANT SOAK PROTOCOL"):
        return (1, 0)
    if "OPTION NOT USED" in w:
        return (2, 0)
    if w.startswith("OUTSIDE MEASURED RANGE"):
        return (3, 0)
    m = _EDGE_WARN_RE.match(w)
    if m:
        return (4, 100 - int(m.group(3)))
    if w.startswith("Posterior weight piles up at the") and "partition-coefficient" in w:
        return (4, 50)
    if w.startswith("Only ~"):
        return (5, 0)
    if w.startswith("Only ") and "detected result" in w:
        return (6, 0)
    if w.startswith("STRUCTURE:"):
        return (7, 0)
    if w.startswith("NO ROOM FOR NEW TESTS"):
        return (8, 0)
    if w.startswith("LONG HORIZON"):
        return (9, 0)
    if w.startswith("RAMP OPTION LIMIT"):
        return (10, 0)
    if w.startswith("MODEL LIMIT"):
        return (90, 0)
    return (50, 0)


def _warnings_line(warnings: list[str], max_n: int = 2) -> tuple[str, list[str], int]:
    if not warnings:
        return "Warnings that matter most: none.", [], 0
    order = sorted(range(len(warnings)), key=lambda i: (_warning_rank(warnings[i]), i))
    top = [_plain_warning(warnings[i]) for i in order[:max_n]]
    text = "Warnings that matter most: " + " ".join(f"{i + 1}) {t}" for i, t in enumerate(top))
    rest = len(warnings) - len(top)
    if rest > 0:
        text += f" {rest} more warning{'s' if rest != 1 else ''} in the full list below."
    return text, top, len(warnings)


def _forecast_q(geom, obs, sampled, qday: float, n_phys: int, seed: int, wall_uncertain: bool = False,
                adaptive_sigma: bool = False, large: bool = False, flow_uncertain: bool = False,
                flow_ramp: bool = False, forecast_stagnation_hours: int = SAMPLE_WAIT_DEFAULT_HOURS
                ) -> tuple[float, float, float]:
    """Forecast median and 90% range for one option combination; no plan or display work."""
    n_conc = N_CONC
    if large:
        n_phys, n_conc = LARGE_ENSEMBLE
    ens = _copy_ens(_custom_ensemble(float(geom[0]), float(geom[1]), int(n_phys), int(seed),
                                     bool(wall_uncertain), int(n_conc), flow_uncertain=bool(flow_uncertain),
                                     flow_ramp=bool(flow_ramp)))
    tests_obs = [StagnationTest(float(a), float(b)) for a, b, _, _ in obs]
    fit = [(t, v, dl) for t, (_, _, v, dl), sm in zip(tests_obs, obs, sampled) if sm]
    update(ens, fit, SIGMA, executed=tests_obs, adaptive_sigma=bool(adaptive_sigma))
    qoi = _sample_wait_qoi(qday, int(forecast_stagnation_hours))
    uq = ens.unit_predict(tests_obs + [qoi])[:, -1]
    pq = uq[:, None] * ens.conc[None, :]
    q = weighted_quantiles(pq, ens.weights(), (0.05, 0.5, 0.95))
    return float(q[0]), float(q[1]), float(q[2])


def _range_movement(base: tuple[float, float, float], q: tuple[float, float, float]) -> float:
    """Largest log change of either end of the 90% range when one option is switched on."""
    def one(a, b):
        return abs(math.log(max(a, 1e-300) / max(b, 1e-300)))
    return max(one(q[0], base[0]), one(q[2], base[2]))


@lru_cache(maxsize=64)
def _option_sensitivity_cached(geom_ra, geom_wall, obs_key, qday, stagnation_hours, n_phys, seed):
    geom = (float(geom_ra), float(geom_wall))
    obs = [(a, b, v, dl) for a, b, v, dl, _ in obs_key]
    sampled = [s for _, _, _, _, s in obs_key]
    base = _forecast_q(geom, obs, sampled, qday, n_phys, seed, forecast_stagnation_hours=stagnation_hours)
    n_detected = sum(1 for (_, _, v, _), s in zip(obs, sampled) if s and v is not None)
    n_sampled = sum(1 for s in sampled if s)
    stagnant = _looks_like_stagnant_lab_protocol(obs)
    wall_blocked = _wall_option_not_used(geom[1]) is not None
    recs = []
    for key, _, _ in OPTION_SPECS:
        kwargs, blocked, reason = {}, False, None
        if key == "wall_uncertain":
            blocked, reason = wall_blocked, "entered wall is too far from the measured lab-pipe range"
            kwargs = dict(wall_uncertain=True)
        elif key == "adaptive_sigma":
            blocked, reason = n_detected < 3, "fewer than 3 detected results were entered"
            kwargs = dict(adaptive_sigma=True)
        elif key == "large_ensemble":
            blocked, reason = n_sampled < 3, "fewer than 3 tests have lab results"
            kwargs = dict(large=True)
        elif key in ("flow_uncertain", "flow_ramp"):
            blocked = stagnant
            reason = "back-to-back tests have no idle gap (stagnant soak protocol)"
            kwargs = {key: True}
        if blocked:
            recs.append((key, "blocked", reason, None, None))
        else:
            q = _forecast_q(geom, obs, sampled, qday, n_phys, seed,
                            forecast_stagnation_hours=stagnation_hours, **kwargs)
            recs.append((key, "used", None, q, _range_movement(base, q)))
    return base, tuple(recs)


def _option_sensitivity_payload(geom, obs, sampled, qday: float, n_phys: int = 300, seed: int = 0,
                                forecast_stagnation_hours: int = SAMPLE_WAIT_DEFAULT_HOURS) -> dict:
    obs_key = tuple((float(a), float(b), None if v is None else float(v), None if dl is None else float(dl), bool(s))
                    for (a, b, v, dl), s in zip(obs, sampled))
    base, recs = _option_sensitivity_cached(float(geom[0]), float(geom[1]), obs_key, float(qday),
                                            int(forecast_stagnation_hours), int(n_phys), int(seed))
    options = []
    labels = {k: label for k, label, _ in OPTION_SPECS}
    for key, status, reason, q, movement in recs:
        options.append(dict(key=key, label=labels[key], short=next(sh for k, _, sh in OPTION_SPECS if k == key),
                            status=status, blocked=status == "blocked", blocked_reason=reason,
                            q05=(q[0] if q else None), q50=(q[1] if q else None), q95=(q[2] if q else None),
                            movement=(_r(movement, 6) if movement is not None else None)))
    used_indexed = [(i, o) for i, o in enumerate(options) if o["status"] == "used"]
    most = least = None
    if used_indexed:
        by_move = sorted(used_indexed, key=lambda pair: (-pair[1]["movement"], pair[0]))
        most = by_move[0][1]
        least = by_move[-1][1]
    base_txt = _plain_range(base[0], base[2])
    prefix = "In a one-at-a-time check from all options off, "
    if not used_indexed:
        line = prefix + "no option could be used, so no option changed this answer."
    elif len(used_indexed) == 1:
        one = most
        line = (prefix + f"the {one['short']} was the only option that could be used and moved this answer: "
                f"90% range from {base_txt} to {_plain_range(one['q05'], one['q95'])} ug/L.")
    else:
        line = (prefix + f"the {most['short']} moved this answer the most: 90% range from {base_txt} to "
                f"{_plain_range(most['q05'], most['q95'])} ug/L. The {least['short']} barely moved it: 90% range "
                f"from {base_txt} to {_plain_range(least['q05'], least['q95'])} ug/L.")
    return dict(status="done", baseline=dict(q05=base[0], q50=base[1], q95=base[2]), options=options,
                most=(most["key"] if most else None), most_label=(most["short"] if most else None),
                least=(least["key"] if least else None), least_label=(least["short"] if least else None),
                method="Each option was turned on alone, with the other four off, and compared with all five off.",
                line=line)


def _build_answer_rests_on(r: dict, sensitivity: dict | None = None) -> dict:
    """Build the plain "What this answer rests on" block for any mode."""
    mode = r.get("mode")
    q = (r.get("qoi") or {}).get("quantiles") or {}
    units = r.get("units", "")
    q05, q50, q95 = q.get("q05"), q.get("q50"), q.get("q95")
    if mode == "epa":
        day = (r.get("qoi") or {}).get("day", EPA_QOI_DAY)
        forecast_line = (f"Median {_plain_num(q50)} {units}, 90% range {_plain_range(q05, q95)} {units} "
                         f"(day-{day:g} extraction; simulated).")
    elif mode == "custom":
        day = r.get("forecast_day", (r.get("qoi") or {}).get("t_start", 57))
        hours = r.get("forecast_stagnation_hours")
        if hours is None:
            hours = int(round(float((r.get("qoi") or {}).get("tau", 3.0)) * 24))
        forecast_line = (f"Median {_plain_num(q50)} {units}, 90% range {_plain_range(q05, q95)} {units} "
                         f"(day-{float(day):g} forecast; {SAMPLE_WAIT_LABEL}: {int(hours)} hours; simulated).")
    else:
        day = r.get("forecast_day", (r.get("qoi") or {}).get("t_start", 57))
        hours = r.get("forecast_stagnation_hours")
        if hours is None:
            hours = int(round(float((r.get("qoi") or {}).get("tau", 3.0)) * 24))
        forecast_line = (f"Median {_plain_num(q50)} {units}, 90% range {_plain_range(q05, q95)} {units} "
                         f"(day-{float(day):g} forecast; {SAMPLE_WAIT_LABEL}: {int(hours)} hours; simulated).")
    labels = {k: label for k, label, _ in OPTION_SPECS}
    if mode == "custom":
        wall_selected = bool(r.get("wall_uncertain") or (r.get("geometry") or {}).get("wall_uncertain"))
        used_keys = []
        if wall_selected and not r.get("wall_blocked"):
            used_keys.append("wall_uncertain")
        if r.get("adaptive_sigma") and not r.get("adaptive_sigma_blocked"):
            used_keys.append("adaptive_sigma")
        if r.get("large_ensemble") and not r.get("large_ensemble_blocked"):
            used_keys.append("large_ensemble")
        if r.get("flow_ramp") and not r.get("flow_blocked"):
            used_keys.append("flow_ramp")
        elif r.get("flow_uncertain") and not r.get("flow_blocked"):
            used_keys.append("flow_uncertain")
        any_selected = wall_selected or any(bool(r.get(k)) for k, _, _ in OPTION_SPECS if k != "wall_uncertain")
        if not used_keys:
            options_used_line = "Options used: none." + ("" if any_selected else " All five option switches are off.")
        else:
            options_used_line = "Options used: " + "; ".join(labels[k] for k in used_keys) + "."
        blocked = []
        if r.get("wall_blocked"):
            blocked.append("wall thickness uncertain (entered wall is too far from the measured lab-pipe range, so it was kept fixed)")
        if r.get("adaptive_sigma_blocked"):
            blocked.append("lab noise estimated from my results (fewer than 3 detected results, so sigma stayed at 0.15)")
        if r.get("large_ensemble_blocked"):
            blocked.append("larger history ensemble (fewer than 3 tests have lab results, so the default ensemble was used)")
        if r.get("flow_blocked"):
            names = ([n for n, k in (("flowing use between tests", "flow_uncertain"),
                                     ("rising flow between tests", "flow_ramp")) if r.get(k)] or ["flowing use between tests"])
            blocked.append(" and ".join(names) + " (back-to-back tests have no idle gap, so the stagnant answer was used)")
        elif r.get("flow_ramp") and r.get("flow_uncertain"):
            blocked.append("flowing use between tests (no effect: overridden by the rising-flow option)")
        options_blocked_line = "Options blocked or with no effect: " + ("; ".join(blocked) if blocked else "none") + "."
    else:
        used_keys = []
        options_used_line = "Options used: none; this mode has no option switches."
        options_blocked_line = "Options blocked or with no effect: none."
    warnings = (r.get("diagnostics") or {}).get("warnings") or []
    warnings_line, top_plain, warnings_total = _warnings_line(warnings)
    if sensitivity is None:
        prev = r.get("answer_rests_on") if isinstance(r.get("answer_rests_on"), dict) else None
        sensitivity = prev.get("sensitivity") if prev else None
    if sensitivity is None:
        sensitivity = ({"status": "unavailable", "line": "Option check: not available in this result."}
                       if mode == "custom" else
                       {"status": "not_applicable",
                        "line": "This mode has no option switches, so no option changed this answer."})
    sensitivity = dict(sensitivity)
    return dict(title="What this answer rests on", forecast_line=forecast_line,
                options_used=used_keys, options_used_line=options_used_line,
                options_blocked_line=options_blocked_line,
                warnings_top=top_plain, warnings_total=warnings_total, warnings_line=warnings_line,
                sensitivity=sensitivity, sensitivity_line=sensitivity.get("line", ""))


# ---------------------------------------------------------------------------
# Methods note: one plain paragraph from a finished result, for a lab notebook.
# It states only what ran: tool and version, data source and file name, points,
# sample wait, forecast day, options that were on, and the day forecast range.
# ---------------------------------------------------------------------------
def _methods_data_file(data_file) -> str | None:
    if data_file is None:
        return None
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(data_file))
    text = " ".join(text.split()).strip()[:160]
    return text or None


def _methods_day(state: dict) -> float | None:
    qoi = state.get("qoi") if isinstance(state.get("qoi"), dict) else {}
    raw = qoi.get("day") if state.get("mode") == "epa" else state.get("forecast_day", qoi.get("t_start"))
    if raw is None:
        raw = qoi.get("t_start", qoi.get("day"))
    if isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _methods_points(state: dict) -> int:
    if state.get("mode") == "epa":
        days = state.get("observed_days")
        if isinstance(days, (list, tuple)):
            return len(days)
        points = state.get("points")
        if isinstance(points, list):
            return sum(1 for p in points if isinstance(p, dict) and p.get("role") == "observed")
        return 0
    obs = state.get("observations")
    return len(obs) if isinstance(obs, list) else 0


def _methods_wait_hours(state: dict) -> int | None:
    if state.get("mode") == "epa":
        return 72  # the day-27 extraction follows a 3-day stagnation (EPA lab schedule)
    qoi = state.get("qoi") if isinstance(state.get("qoi"), dict) else {}
    raw = state.get("forecast_stagnation_hours")
    if raw is None:
        raw = qoi.get("stagnation_hours")
    if raw is None and qoi.get("tau") is not None:
        try:
            raw = float(qoi["tau"]) * 24.0
        except (TypeError, ValueError):
            raw = None
    if isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value):
        return None
    return int(round(value))


def _methods_options_on(state: dict) -> list[str]:
    """Plain names of the Custom options that were on and used by this run."""
    if state.get("mode") != "custom":
        return []
    labels = {key: label for key, label, _ in OPTION_SPECS}
    geom = state.get("geometry") if isinstance(state.get("geometry"), dict) else {}
    keys: list[str] = []
    if (bool(state.get("wall_uncertain")) or bool(geom.get("wall_uncertain"))) and not state.get("wall_blocked"):
        keys.append("wall_uncertain")
    if state.get("adaptive_sigma") and not state.get("adaptive_sigma_blocked"):
        keys.append("adaptive_sigma")
    if state.get("large_ensemble") and not state.get("large_ensemble_blocked"):
        keys.append("large_ensemble")
    if state.get("flow_ramp") and not state.get("flow_blocked"):
        keys.append("flow_ramp")
    elif state.get("flow_uncertain") and not state.get("flow_blocked"):
        keys.append("flow_uncertain")
    return [labels[k] for k in keys if k in labels]


def _methods_seconds(value) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(seconds) or seconds < 0:
        return None
    if seconds >= 0.1:
        return f"{seconds:.1f}"
    if seconds >= 0.01:
        return f"{seconds:.2f}"
    return f"{seconds:.3f}"


FIELD_LIMIT_UNITS = ("ug/L", "mg/L")
FIELD_LIMIT_FACTORS = {"ug/L": 1.0, "mg/L": 1000.0}


def field_limit_unit(value) -> str:
    """Unit picked for the Field detection limit: 'ug/L' (default) or 'mg/L'."""
    return "mg/L" if str(value or "").strip() == "mg/L" else "ug/L"


def field_limit_num(value) -> str:
    """Plain number for a detection limit with no trailing zeros."""
    return f"{float(value):.10g}"


def field_limit_text(ug, limit_unit="ug/L") -> str:
    """A detection limit in the picked unit, always a number with its unit (µg/L or mg/L)."""
    if ug is None:
        return "–"
    try:
        x = float(ug)
    except (TypeError, ValueError):
        return "–"
    if not math.isfinite(x):
        return "–"
    unit = field_limit_unit(limit_unit)
    label = "mg/L" if unit == "mg/L" else "µg/L"
    return f"{field_limit_num(x / FIELD_LIMIT_FACTORS[unit])} {label}"


def _methods_limit_line(state: dict, limit_unit=None) -> str | None:
    """One methods-note sentence for Field cases entered in mg/L; None keeps the note unchanged."""
    if state.get("mode") != "field" or field_limit_unit(limit_unit) != "mg/L":
        return None
    rows = []
    for i, o in enumerate(state.get("observations") or [], 1):
        if not isinstance(o, dict) or o.get("sampled", True) is False:
            continue
        try:
            dl = float(o.get("dl"))
        except (TypeError, ValueError):
            continue
        if math.isfinite(dl) and dl > 0:
            rows.append((i, dl))
    if not rows:
        return None
    values = sorted({round(dl, 12) for _, dl in rows})
    if len(values) == 1:
        ug = values[0]
        n = len(rows)
        return (f"Detection limit: {field_limit_text(ug, 'mg/L')} on all {n} sampled row{'s' if n != 1 else ''} "
                f"({field_limit_text(ug, 'ug/L')} in the model unit).")
    parts = "; ".join(f"row {i}: {field_limit_text(dl, 'mg/L')}" for i, dl in rows)
    models = "; ".join(f"row {i}: {field_limit_text(dl, 'ug/L')}" for i, dl in rows)
    return f"Detection limits (entered in mg/L): {parts}. In the model unit (µg/L): {models}."


def methods_note_text(state: dict, version: str = APP_VERSION, data_file=None, sample: bool = False,
                      rows_read=None, read_seconds=None, rows_in_file=None, truncated: bool = False,
                      limit_unit=None, limit_source=None, detection_limit_source=None,
                      rows_with_own_limit=None, own_limit_count=None, has_own_limits=None,
                      data_unit=None) -> str:
    """One plain paragraph for a lab notebook, built from the result that ran.

    It names only the data source, file name and options that were actually used.
    It makes no claim about water, health or safety. The same text is used on
    screen and under the Methods note heading of the print report.
    """
    if not isinstance(state, dict) or state.get("mode") not in ("epa", "field", "custom"):
        raise ValueError("The methods note needs a finished analysis result.")
    qoi = state.get("qoi") if isinstance(state.get("qoi"), dict) else {}
    quant = qoi.get("quantiles") if isinstance(qoi.get("quantiles"), dict) else {}
    mode = state["mode"]
    unit = "mg/L" if mode == "epa" else "µg/L"
    name = _methods_data_file(data_file)
    if mode == "epa":
        sheet = str(state.get("sheet") or "").strip() or "EPA"
        source = (f"Data source: EPA lab evidence; public-domain EPA laboratory data (Haupert et al., 2023); "
                  f"sheet {sheet}; data file {FIG2_CSV.name}.")
    elif mode == "field":
        if name:
            source = f"Data source: Field scenario; field data file {name} (values not verified)."
        else:
            source = ("Data source: Field scenario; default rows are simulated unless you entered them "
                      "(not verified); no data file.")
    elif sample:
        source = "Data source: Custom investigation; built-in sample case (not real measurements); no data file."
    elif name:
        source = f"Data source: Custom investigation; measurements entered by the user (not verified); data file {name}."
    else:
        source = "Data source: Custom investigation; measurements entered by the user (not verified); no data file."
    points = _methods_points(state)
    parts = [f"PIPEMEMORY version {version}.", source, f"Number of points: {points}."]
    if mode == "field" and name and rows_read is not None:
        try:
            row_count = int(rows_read)
        except (TypeError, ValueError):
            row_count = 0
        seconds = _methods_seconds(read_seconds)
        if row_count > 0:
            total = None
            if rows_in_file is not None:
                try:
                    total = int(rows_in_file)
                except (TypeError, ValueError):
                    total = None
            if truncated and total and total > row_count:
                line = f"File check: file has {total:,} rows; the tool reads the first {row_count:,} rows"
            else:
                line = f"File check: {row_count:,} rows read"
            if seconds is not None:
                line += f" in {seconds} s"
            line += f"; {points:,} rows used."
            parts.append(line)
    if mode == "field" and points > 0:
        total = None
        if rows_in_file is not None:
            try:
                total = int(rows_in_file)
            except (TypeError, ValueError):
                total = None
        if points > 40 and truncated and total and total > points:
            parts.append(f"Sample wait check: the first {points:,} rows used; the file has {total:,} rows.")
        else:
            parts.append(f"Sample wait check: {points:,} rows used.")
    hours = _methods_wait_hours(state)
    if hours is not None:
        parts.append(f"Sample wait: {hours} hours.")
    if mode == "field":
        limit_line = _methods_limit_line(state, limit_unit)
        if limit_line:
            parts.append(limit_line)
        if str(data_unit).strip().lower() == "mg/l":
            parts.append("Values in the file were in mg/L and were converted to µg/L.")
        src = detection_limit_source or limit_source
        count_val = rows_with_own_limit if rows_with_own_limit is not None else own_limit_count
        if src == "field" or has_own_limits is False:
            parts.append("Detection limit: field limit on all sampled rows.")
        elif src == "file" or has_own_limits is True or (count_val is not None and int(count_val) > 0):
            try:
                c = int(count_val) if count_val is not None else 0
            except (TypeError, ValueError):
                c = 0
            parts.append(f"Detection limit: {c} of {points} sampled rows had their own limit.")
    if mode == "field":
        parts.append("Range check: ranges from the same file with one setting changed.")
    day = _methods_day(state)
    if day is not None:
        parts.append(f"Forecast day: day {_field_data_num(day)}.")
    used = _methods_options_on(state)
    if mode == "custom":
        parts.append("Settings on: " + ("; ".join(used) if used else "none") + ".")
    else:
        parts.append("Settings on: none (this mode has no option switches).")
    rng = _plain_range(quant.get("q05"), quant.get("q95"))
    if day is not None:
        parts.append(f"Day-{_field_data_num(day)} forecast range: {rng} {unit} (90% range, simulated model output).")
    else:
        parts.append(f"Forecast range: {rng} {unit} (90% range, simulated model output).")
    return " ".join(parts)


def _prepare_custom_sensitivity(observations, units: str, material: str, inner_radius_cm,
                                wall_cm, forecast_day, flush_log_confirmed: bool,
                                forecast_stagnation_hours=SAMPLE_WAIT_DEFAULT_HOURS):
    if not flush_log_confirmed:
        raise ValueError("Confirm that every flush since day 0 is entered (including unsampled flushes) before "
                         "the analysis can run.")
    if units not in CUSTOM_UNITS:
        raise ValueError(f"Units must be one of {', '.join(CUSTOM_UNITS)}.")
    geom, _ = custom_geometry(material, inner_radius_cm, wall_cm)
    try:
        qday = float(forecast_day)
    except (TypeError, ValueError):
        raise ValueError("Enter the forecast day as a number.")
    lo, hi = CUSTOM_LIMITS["forecast_day"]
    if not (math.isfinite(qday) and lo <= qday <= hi):
        raise ValueError(f"Forecast day must be {lo:g}-{hi:g} days after day 0.")
    if abs(qday - round(qday)) > 1e-9:
        raise ValueError("Forecast day must be a whole day.")
    hours = _parse_sample_wait_hours(forecast_stagnation_hours)
    if not observations:
        raise ValueError("Enter at least one measurement, or import a CSV.")
    _check_row_order(observations)
    _check_no_overlap(observations)
    obs = _parse_field_obs(observations, qoi_start=qday, factor=CUSTOM_UNITS[units], require_dl=True)
    sampled = [o.get("sampled", True) is not False for o in observations]
    if not any(sampled):
        raise ValueError("At least one test must have been sampled (a value or a non-detect).")
    return geom, obs, sampled, qday, hours


def custom_option_sensitivity(observations, units: str = "ug/L", material: str = "HDPE",
                              inner_radius_cm: float | None = None, wall_cm: float | None = None,
                              forecast_day: float = 57.0, flush_log_confirmed: bool = False,
                              forecast_stagnation_hours=SAMPLE_WAIT_DEFAULT_HOURS,
                              n_phys: int = 300, seed: int = 0) -> dict:
    """One-at-a-time option check for the same data (all switches off baseline, then one switch on)."""
    geom, obs, sampled, qday, hours = _prepare_custom_sensitivity(
        observations, units, material, inner_radius_cm, wall_cm, forecast_day, flush_log_confirmed,
        forecast_stagnation_hours)
    return _option_sensitivity_payload(geom, obs, sampled, qday, n_phys=n_phys, seed=seed,
                                       forecast_stagnation_hours=hours)


def custom_epa_fig2b_preset() -> dict:
    """Real EPA Fig2b lab rows and inputs for Custom investigation (so the option switches can be used)."""
    case = epa_case("Fig2b")
    rows, prev = [], 0.0
    for d, v in zip(case["days"], case["measured_mgL"]):
        if d == 0 or d == EPA_QOI_DAY:
            continue
        rows.append(dict(t_start=float(prev), tau=float(d - prev), value=float(v), dl=LAB_DL_MGL, sampled=True))
        prev = float(d)
    return dict(observations=rows, units="mg/L", material=case["material"],
                inner_radius_cm=float(case["inner_radius_cm"]), wall_cm=float(case["wall_cm"]),
                forecast_day=float(EPA_QOI_DAY - 3), forecast_stagnation_hours=SAMPLE_WAIT_DEFAULT_HOURS,
                budget=3, objective="qoi_var", threshold=MCL_FED_UGL,
                label="EPA Fig2b lab data",
                note=("Real EPA Fig2b lab rows loaded (day 0 soak water omitted; day-27 target kept out of calibration). "
                      "Entered in mg/L and analysed in ug/L. This is the Custom copy of the EPA Fig2b case used to test "
                      "the option switches; the five option boxes are off."))


def custom_analyze(observations, budget: int = 3, objective: str = "qoi_var", threshold: float = MCL_FED_UGL,
                   units: str = "ug/L", material: str = "HDPE", inner_radius_cm: float | None = None,
                   wall_cm: float | None = None,
                   forecast_day: float = 57.0, flush_log_confirmed: bool = False,
                   forecast_stagnation_hours: int = SAMPLE_WAIT_DEFAULT_HOURS, wall_uncertain: bool = False,
                   adaptive_sigma: bool = False, large_ensemble: bool = False, flow_uncertain: bool = False,
                   flow_ramp: bool = False, n_phys: int = 300, seed: int = 0, defer_wall_check: bool = False,
                   defer_sensitivity: bool = False, slow_path: bool = False, wide_range: bool = False) -> dict:
    """User-provided measurements on a user-specified polyethylene line. Results are reported in ug/L.

    wall_uncertain=False (default) keeps the fixed nominal wall. True lets the wall thickness vary log-uniformly
    over WALL_UNCERTAINTY_SPAN (0.8-1.25 x the entered value), a narrow opt-in band around the entered wall (L17).

    adaptive_sigma=False (default) keeps the assumed lab noise sigma = SIGMA. True estimates sigma from
    leave-one-out residuals of a first fit (each detected result is predicted by a fit with that result left out;
    root-mean-square times sqrt((n-1)/n)) and fits again (never below SIGMA; at least 3 detected results), the
    experimental L19 option for lab noise larger than assumed. The model-mismatch check always uses the assumed
    noise level, so a raised sigma never clears the MODEL MISMATCH warning.

    large_ensemble=False (default) keeps the 300x90 scenario ensemble (27,000 scenarios). True uses the larger
    900x270 ensemble (243,000 scenarios) for the forecast, the sampling plan and the diagnostics. It is slower and
    gives a better calibrated 90% interval. It combines with adaptive_sigma: sigma is estimated and fitted on the
    same larger ensemble, and the plan uses the fitted sigma with that ensemble.

    flow_uncertain=False (default) keeps the line stagnant between tests. True mixes three equal-weight structures:
    stagnant gaps, full-gap flowing use, and flowing use for an unknown fraction of each gap (uniform 0..1, applied
    at the end of the gap), estimated from the data. It combines with wall_uncertain (the wall span is drawn inside
    every structure), adaptive_sigma and large_ensemble (the mixture uses the same total physics draws).

    flow_ramp=False (default) leaves the flow option unchanged. True mixes four structures: the same three
    structures plus a steady rising ramp (start flowing fraction 0..0.3, rise 0.05..0.28 per positive gap, flowing
    part first in each gap, clipped to 0..1). The ramp structure gets prior weight 1/2 and the other three 1/6
    each. If flow_ramp is True it takes precedence over flow_uncertain: both true still gives the four-structure
    mixture. If the executed tests are back-to-back with no idle gap (a lab soak/changeout series), the flow
    answer is not supported by the protocol: the flow option is blocked for the run, the stagnant model answer is
    used instead, and the switch stays on."""
    t0 = time.perf_counter()
    wall_uncertain = bool(wall_uncertain)
    adaptive_sigma = bool(adaptive_sigma)
    large_ensemble = bool(large_ensemble)
    flow_uncertain = bool(flow_uncertain)
    flow_ramp = bool(flow_ramp)
    if not flush_log_confirmed:
        raise ValueError("Confirm that every flush since day 0 is entered (including unsampled flushes) before "
                         "the analysis can run.")
    if units not in CUSTOM_UNITS:
        raise ValueError(f"Units must be one of {', '.join(CUSTOM_UNITS)}.")
    geom, warns = custom_geometry(material, inner_radius_cm, wall_cm)
    try:
        qday = float(forecast_day)
    except (TypeError, ValueError):
        raise ValueError("Enter the forecast day as a number.")
    lo, hi = CUSTOM_LIMITS["forecast_day"]
    if not (math.isfinite(qday) and lo <= qday <= hi):
        raise ValueError(f"Forecast day must be {lo:g}-{hi:g} days after day 0.")
    if abs(qday - round(qday)) > 1e-9:
        raise ValueError("Forecast day must be a whole day.")
    hours = _parse_sample_wait_hours(forecast_stagnation_hours)
    if not observations:
        raise ValueError("Enter at least one measurement, or import a CSV.")
    factor = CUSTOM_UNITS[units]
    _check_row_order(observations)
    _check_no_overlap(observations)
    obs = _parse_field_obs(observations, qoi_start=qday, factor=factor, require_dl=True)
    for i, ((_, _, v, dl), o) in enumerate(zip(obs, observations)):
        if o.get("sampled", True) is not False and v is not None and v < dl - 1e-12 * max(1.0, dl):
            warns.append(f"Row {i + 1}: result {v / factor:g} {units} is below its detection limit "
                         f"{dl / factor:g} {units}. It is treated as a non-detect (censored below "
                         f"{dl / factor:g} {units}), not as a measured value.")
    flow_blocked = bool((flow_ramp or flow_uncertain) and _looks_like_stagnant_lab_protocol(obs))
    flow_uncertain_used = flow_uncertain and not flow_blocked
    flow_ramp_used = flow_ramp and not flow_blocked
    sampled_rows = [o.get("sampled", True) is not False for o in observations]
    n_detected = sum(1 for (_, _, v, _), sm in zip(obs, sampled_rows) if sm and v is not None)
    wall_msg = _wall_option_not_used(geom[1]) if wall_uncertain else None
    wall_blocked = wall_msg is not None
    wall_uncertain_used = wall_uncertain and not wall_blocked
    sigma_blocked = bool(adaptive_sigma and n_detected < 3)
    adaptive_sigma_used = adaptive_sigma and not sigma_blocked
    large_blocked = bool(large_ensemble and sum(sampled_rows) < 3)
    large_ensemble_used = large_ensemble and not large_blocked
    options_not_used: dict[str, str] = {}
    if flow_blocked:
        warns.append(STAGNANT_PROTOCOL_WARNING)
        options_not_used["flow"] = STAGNANT_PROTOCOL_WARNING
    if wall_blocked:
        warns.append(wall_msg)
        options_not_used["wall_uncertain"] = wall_msg
    if sigma_blocked:
        msg = ADAPTIVE_SIGMA_NOT_USED.format(count=_count_line(n_detected, "detected result"), sigma=SIGMA)
        warns.append(msg)
        options_not_used["adaptive_sigma"] = msg
    if large_blocked:
        msg = LARGE_ENSEMBLE_NOT_USED.format(count=_count_line(sum(sampled_rows), "test", "tests"))
        warns.append(msg)
        options_not_used["large_ensemble"] = msg
    detected_values = [v for (_, _, v, _), sm in zip(obs, sampled_rows) if sm and v is not None]
    falling_series = (len(detected_values) >= 2
                      and all(b <= a for a, b in zip(detected_values, detected_values[1:]))
                      and any(b < a for a, b in zip(detected_values, detected_values[1:])))
    if flow_ramp_used and falling_series:
        warns.append(RAMP_FALLING_FLOW_WARNING)
    budget, threshold = _check_design_inputs(obs, objective, budget, threshold)
    sampled_dl = [dl for (_, _, _, dl), sm in zip(obs, sampled_rows) if sm]
    dl_future = sampled_dl[-1] if sampled_dl else FIELD_DL_UGL
    qoi = _sample_wait_qoi(qday, hours)
    if hours > SAMPLE_WAIT_WARN_ABOVE_HOURS:
        warns.append(_sample_wait_warning(hours))
    now = max(a + b for a, b, _, _ in obs)
    window_end = qday - 3.0
    first = int(math.ceil(now - 1e-9))
    step = max(3, int(math.ceil((window_end - first) / 17))) if window_end > first else 3
    starts = tuple(float(x) for x in range(first, int(math.floor(window_end)) + 1, step))
    if qday - now > 120:
        warns.append(f"LONG HORIZON: the forecast is {qday - now:g} days after the latest test. The model assumes the "
                     "line stays stagnant (unused) for all of that time; normal use would change the result.")
    if not starts:
        warns.append("NO ROOM FOR NEW TESTS: no candidate test fits between the latest test and the forecast day "
                     "(a test must finish 3 days before it). Move the forecast day later to get a plan.")
    n_conc = N_CONC
    if large_ensemble_used:
        n_phys, n_conc = LARGE_ENSEMBLE
    ens = _copy_ens(_custom_ensemble(geom[0], geom[1], int(n_phys), seed, wall_uncertain_used, n_conc,
                                     flow_uncertain=flow_uncertain_used, flow_ramp=flow_ramp_used))
    out = _line_analyze(ens, obs, observations, budget, objective, threshold, qoi, window_end, starts, dl_future,
                        seed, t0, adaptive_sigma=adaptive_sigma_used, slow_path=slow_path)
    if wide_range:
        last_measured = max(o[0] for o in obs)
        delta = qday - last_measured
        if delta > 0:
            q = out["qoi"]["quantiles"]
            q["q05"], q["q95"] = _wide_range_bounds(q["q50"], q["q05"], q["q95"], delta)
        if delta > 0:
            out["qoi"]["wide_range_capped"] = _wide_range_cap_hit(delta)
    out["diagnostics"]["flow_blocked"] = flow_blocked
    out["diagnostics"]["options_not_used"] = dict(options_not_used)
    if wall_uncertain_used:
        if defer_wall_check:
            out["diagnostics"]["wall_check"] = {"status": "checking", "line": WALL_CHECK_PENDING}
        else:
            tests_obs = [StagnationTest(a, b) for a, b, _, _ in obs]
            fit_obs = [(t, v, dl) for t, (_, _, v, dl), sm in zip(tests_obs, obs, sampled_rows) if sm]
            out["diagnostics"]["wall_check"] = _wall_check(geom, fit_obs, tests_obs, qoi, seed=seed,
                                                           flow_uncertain=flow_uncertain_used,
                                                           flow_ramp=flow_ramp_used,
                                                           adaptive_sigma=adaptive_sigma_used)
    out["diagnostics"]["warnings"] = warns + out["diagnostics"]["warnings"] + [MODEL_LIMIT_LINE]
    assumptions = list(CUSTOM_ASSUMPTIONS)
    if flow_blocked:
        assumptions.append(FLOW_BLOCKED_STAGNANT_ASSUMPTION)
    elif flow_ramp:
        assumptions = [a for a in assumptions if not a.startswith("Between tests the line is assumed stagnant")]
        assumptions.append(FLOW_RAMP_ASSUMPTION)
    elif flow_uncertain:
        assumptions = [a for a in assumptions if not a.startswith("Between tests the line is assumed stagnant")]
        assumptions.append(FLOW_UNCERTAINTY_ASSUMPTION)
    assumptions += [WALL_UNCERTAINTY_ASSUMPTION] if wall_uncertain_used else []
    assumptions += [ADAPTIVE_SIGMA_ASSUMPTION] if adaptive_sigma_used else []
    assumptions += [LARGE_ENSEMBLE_ASSUMPTION] if large_ensemble_used else []
    assumptions.append(f"{SAMPLE_WAIT_LABEL}: {hours} hours. This is the target wait for the forecast first draw. "
                       f"The model was checked up to {SAMPLE_WAIT_CHECK_UP_TO_HOURS} hours; waits above "
                       f"{SAMPLE_WAIT_WARN_ABOVE_HOURS} hours show this warning: {SAMPLE_WAIT_WARNING}")
    out.update(mode="custom", evidence="USER",
               kind="USER-PROVIDED MEASUREMENTS (entered by the user; not verified). Forecasts are SIMULATED model output.",
               units="ug/L", input_units=units, unit_factor=factor,
               geometry=dict(name=f"Custom {material}", material=material, material_label=CUSTOM_MATERIALS[material],
                             inner_radius_cm=geom[0], wall_cm=geom[1], wall_uncertain=wall_uncertain,
                             wall_uncertain_used=wall_uncertain_used,
                             measured_range=MEASURED_RANGE,
                             in_measured_range=not any(w.startswith("OUTSIDE") for w in warns)),
               forecast_day=qday, forecast_stagnation_hours=hours, flush_log_confirmed=True,
               adaptive_sigma=adaptive_sigma,
               adaptive_sigma_used=adaptive_sigma_used, large_ensemble=large_ensemble,
               large_ensemble_used=large_ensemble_used,
               flow_uncertain=flow_uncertain, flow_ramp=flow_ramp,
               wall_blocked=wall_blocked, adaptive_sigma_blocked=sigma_blocked,
               large_ensemble_blocked=large_blocked, flow_blocked=flow_blocked,
               options_not_used=dict(options_not_used),
               assumptions=assumptions,
               candidate_grid=dict(starts=list(starts), taus=list(FIELD_TAUS), window_end=window_end))
    if defer_sensitivity:
        sensitivity = {"status": "checking", "line": "Option check: measuring each option on its own..."}
    else:
        sensitivity = _option_sensitivity_payload(geom, obs, sampled_rows, qday, n_phys=n_phys, seed=seed,
                                                  forecast_stagnation_hours=hours)
    out["answer_rests_on"] = _build_answer_rests_on(out, sensitivity)
    out["what_this_means"] = _plain_meaning(out)
    return out


def custom_wall_check(observations, units: str = "ug/L", material: str = "HDPE", inner_radius_cm: float | None = None,
                      wall_cm: float | None = None, forecast_day: float = 57.0, flush_log_confirmed: bool = False,
                      forecast_stagnation_hours: int = SAMPLE_WAIT_DEFAULT_HOURS,
                      wall_uncertain: bool = True, adaptive_sigma: bool = False, flow_uncertain: bool = False,
                      flow_ramp: bool = False, seed: int = 0) -> dict:
    """Compute only the wall-check field for an already rendered result (same inputs as custom_analyze)."""
    if not wall_uncertain:
        raise ValueError("The wall check runs only when wall thickness uncertainty is on.")
    if not flush_log_confirmed:
        raise ValueError("Confirm that every flush since day 0 is entered (including unsampled flushes) before "
                         "the wall check can run.")
    if units not in CUSTOM_UNITS:
        raise ValueError(f"Units must be one of {', '.join(CUSTOM_UNITS)}.")
    geom, _ = custom_geometry(material, inner_radius_cm, wall_cm)
    wall_msg = _wall_option_not_used(geom[1])
    if wall_msg is not None:
        raise ValueError(wall_msg)
    try:
        qday = float(forecast_day)
    except (TypeError, ValueError):
        raise ValueError("Enter the forecast day as a number.")
    lo, hi = CUSTOM_LIMITS["forecast_day"]
    if not (math.isfinite(qday) and lo <= qday <= hi):
        raise ValueError(f"Forecast day must be {lo:g}-{hi:g} days after day 0.")
    if abs(qday - round(qday)) > 1e-9:
        raise ValueError("Forecast day must be a whole day.")
    hours = _parse_sample_wait_hours(forecast_stagnation_hours)
    if not observations:
        raise ValueError("Enter at least one measurement, or import a CSV.")
    _check_row_order(observations)
    _check_no_overlap(observations)
    obs = _parse_field_obs(observations, qoi_start=qday, factor=CUSTOM_UNITS[units], require_dl=True)
    sampled = [o.get("sampled", True) is not False for o in observations]
    if not any(sampled):
        raise ValueError("At least one test must have been sampled (a value or a non-detect).")
    qoi = _sample_wait_qoi(qday, hours)
    tests_obs = [StagnationTest(a, b) for a, b, _, _ in obs]
    fit_obs = [(t, v, dl) for t, (_, _, v, dl), s in zip(tests_obs, obs, sampled) if s]
    return _wall_check(geom, fit_obs, tests_obs, qoi, seed=seed, flow_uncertain=bool(flow_uncertain),
                       flow_ramp=bool(flow_ramp), adaptive_sigma=bool(adaptive_sigma))


CSV_COLUMNS = ("flush_day", "stagnation_hours", "result", "detection_limit", "sampled")
CSV_TEMPLATE = (
    "# PIPEMEMORY custom investigation template. One row per flush, in time order. Day 0 = first flush after\n"
    "# contaminated water stopped entering the line. result: a number, or ND or <DL (for example <0.5) for a\n"
    "# non-detect; a non-detect is censored below the detection limit, never treated as zero.\n"
    "# sampled: yes if the first draw was analysed, no for a flush that was not sampled (it still counts).\n"
    "# Units are chosen in the app (ug/L or mg/L) and apply to result and detection_limit.\n"
    "# The example rows below are placeholders to show the format, not real data. Replace them.\n"
    "flush_day,stagnation_hours,result,detection_limit,sampled\n"
    "0,72,12.5,0.5,yes\n"
    "4,24,6.0,0.5,yes\n"
    "6,24,,,no\n"
    "8,72,9.0,0.5,yes\n"
)


def _field_data_num(value) -> str:
    x = float(value)
    if x == 0:
        return "0"
    if x.is_integer():
        return str(int(x))
    return f"{x:.10g}"


def field_data_warnings(rows) -> list[str]:
    """Plain data-quality warnings for the measurements in a loaded field data file.

    Each line names what was found and the day or days. These warnings never change
    the solver inputs, forecast, plan or report; they only describe the raw file.
    """
    items = list(rows or [])
    n = len(items)
    if not n:
        return []
    out: list[str] = []
    if n < FIELD_FILE_MIN_POINTS:
        out.append(f"Fewer than {FIELD_FILE_MIN_POINTS} measurement points: {n} found.")

    days = sorted({float(r["day"]) for r in items})
    for a, b in zip(days, days[1:]):
        gap = b - a
        if gap > FIELD_FILE_GAP_DAYS + 1e-9:
            out.append(f"Gap of {_field_data_num(gap)} days between day {_field_data_num(a)} "
                       f"and day {_field_data_num(b)}.")

    counts: dict[float, int] = {}
    for r in items:
        day = float(r["day"])
        counts[day] = counts.get(day, 0) + 1
    for day in sorted(counts):
        count = counts[day]
        if count == 2:
            out.append(f"Day {_field_data_num(day)} is listed twice.")
        elif count > 2:
            out.append(f"Day {_field_data_num(day)} is listed {count} times.")

    for r in items:
        raw = r.get("value")
        if raw is None:
            continue
        value = float(raw)
        if value <= 0:
            line = (f"Value {_field_data_num(value)} µg/L on day {_field_data_num(r['day'])} "
                    "is zero or below zero")
            if value < 0:
                line += "; the run uses 0 µg/L"
            out.append(line + ".")

    numeric = [float(r["value"]) for r in items if r.get("value") is not None]
    if n >= 2 and len(numeric) == n and len(set(numeric)) == 1:
        out.append(f"Every value is the same: {_field_data_num(numeric[0])} µg/L on all {n} points.")

    first, last = float(items[0]["day"]), float(items[-1]["day"])
    if first > last + 1e-9:
        out.append(f"First sample day (day {_field_data_num(first)}) is after the last sample day "
                   f"(day {_field_data_num(last)}).")
    return out


FIELD_FILE_DAY_COLUMNS = ("day", "sample_day", "sample_day_days", "flush_day", "t_start_days", "t_start")
FIELD_FILE_VALUE_COLUMNS = ("value", "result", "measured_value", "benzene_ug_l", "value_ug_l", "value_ug_per_l")
FIELD_FILE_HOURS_COLUMNS = ("stagnation_hours", "hours", "stand_hours")
FIELD_FILE_DL_COLUMNS = ("detection_limit", "dl", "reporting_limit")
FIELD_FILE_DL_MG_COLUMNS = ("detection_limit_mg_l", "dl_mg_l", "reporting_limit_mg_l",
                            "detection_limit_mg_per_l")


def parse_field_csv(text: str, date_order: str | None = None) -> dict:
    import csv
    import datetime
    import re
    t0 = time.perf_counter()
    if not isinstance(text, str) or not text.strip():
        raise ValueError("The field data file is empty.")
    if len(text) > FIELD_FILE_MAX_CHARS:
        raise ValueError(f"The field data file is too large (limit {FIELD_FILE_MAX_CHARS // 1000} kB).")
    text = text.lstrip("\ufeff")
    if date_order not in (None, "day", "month"):
        raise ValueError("date_order must be 'day', 'month' or None.")

    first_data_line = None
    for ln in text.splitlines():
        if ln.strip() and not ln.lstrip().startswith("#"):
            first_data_line = ln
            break
    if first_data_line is None:
        raise ValueError("The field data file has no rows.")
    if "\t" in first_data_line:
        sep = "\t"
    elif ";" in first_data_line:
        sep = ";"
    else:
        sep = ","

    lines = [(i + 1, ln) for i, ln in enumerate(text.splitlines())
             if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        raise ValueError("The field data file has no rows.")
    rows_csv = list(csv.reader([ln for _, ln in lines], delimiter=sep))
    header = [h.strip().lower().replace(" ", "_").replace("-", "_") for h in rows_csv[0]]
    col = {h: i for i, h in enumerate(header) if h}

    def pick(aliases, label):
        found = [a for a in aliases if a in col]
        if len(found) > 1:
            raise ValueError(f"Line {lines[0][0]}: use one {label} column; found {', '.join(found)}.")
        return found[0] if found else None

    day_col = pick(FIELD_FILE_DAY_COLUMNS, "day")
    value_col = pick(FIELD_FILE_VALUE_COLUMNS, "value")
    hours_col = pick(FIELD_FILE_HOURS_COLUMNS, "stagnation hours")
    dl_col = pick(FIELD_FILE_DL_COLUMNS, "detection limit")
    mg_dl = [a for a in FIELD_FILE_DL_MG_COLUMNS if a in col]
    if mg_dl:
        raise ValueError(f"Line {lines[0][0]}: detection limits in the file must be in µg/L. "
                         f"Convert {mg_dl[0]} values to µg/L.")
    missing = [name for name, got in (("day", day_col), ("value", value_col)) if got is None]
    if missing:
        raise ValueError(f"Line {lines[0][0]}: the header must include {', '.join(missing)} "
                         "(optional: stagnation_hours, detection_limit).")

    rows_in_file = max(0, len(rows_csv) - 1)
    truncated = rows_in_file > FIELD_FILE_MAX_ROWS

    decimal_cells = []
    for row in rows_csv[1:1 + FIELD_FILE_MAX_ROWS]:
        for name in (day_col, value_col, hours_col, dl_col):
            if name is None:
                continue
            idx = col.get(name)
            if idx is not None and idx < len(row):
                decimal_cells.append(row[idx].strip())
    comma_count = 0
    dot_count = 0
    for c in decimal_cells:
        if c == "":
            continue
        if "," in c and "." not in c:
            comma_count += 1
        elif "." in c and "," not in c:
            dot_count += 1
        elif "," in c and "." in c:
            if c.rfind(",") > c.rfind("."):
                comma_count += 1
            else:
                dot_count += 1
    has_space_comma = any((" " in c and "," in c and "." not in c) for c in decimal_cells)
    if has_space_comma:
        decimal_sep = "comma"
    else:
        decimal_sep = "comma" if comma_count > dot_count else "point"

    def to_number(s):
        s = s.strip()
        if s == "":
            return None
        if decimal_sep == "comma":
            s2 = s.replace(" ", "")
            if "." in s2 and "," in s2:
                s2 = s2.replace(".", "")
            if s2.count(",") > 1:
                raise ValueError("bad")
            s2 = s2.replace(",", ".")
            return float(s2)
        else:
            s2 = s.replace(" ", "")
            if "," in s2 and "." in s2:
                s2 = s2.replace(",", "")
            if s2.count(".") > 1:
                raise ValueError("bad")
            return float(s2)

    def parse_date(s):
        s = s.strip()
        if not s:
            return None
        for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d %b %Y", "%d %B %Y"):
            try:
                return datetime.datetime.strptime(s, fmt).date()
            except ValueError:
                pass
        m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
        if m:
            a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if a > 12 and b <= 12:
                return datetime.date(y, b, a)
            if b > 12 and a <= 12:
                return datetime.date(y, a, b)
            return ("ambiguous", a, b, y)
        return None

    day_texts = []
    for (line_no, _), row in zip(lines[1:1 + FIELD_FILE_MAX_ROWS], rows_csv[1:1 + FIELD_FILE_MAX_ROWS]):
        idx = col.get(day_col)
        val = row[idx].strip() if idx is not None and idx < len(row) else ""
        day_texts.append((line_no, val))

    ambiguous_rows = []
    parsed_dates = []
    has_date = False
    for line_no, val in day_texts:
        d = parse_date(val)
        if isinstance(d, tuple) and d and d[0] == "ambiguous":
            ambiguous_rows.append(line_no)
        elif isinstance(d, datetime.date):
            has_date = True
            parsed_dates.append(d)

    if ambiguous_rows and date_order is None:
        first3 = ambiguous_rows[:3]
        raise ValueError("This file has dates that could be day first or month first. Tell us which one, then try again. "
                         "First three such rows: " + ", ".join(str(x) for x in first3) + ".")

    first_date = min(parsed_dates) if parsed_dates else None

    raw_rows = []
    for (line_no, _), row in zip(lines[1:1 + FIELD_FILE_MAX_ROWS], rows_csv[1:1 + FIELD_FILE_MAX_ROWS]):
        if len(row) > len(header):
            raise ValueError(f"Line {line_no}: more cells than header columns (a comma inside a number? "
                             "Use 1500, not 1,500).")
        def cell(name):
            idx = col.get(name)
            return row[idx].strip() if name and idx is not None and idx < len(row) else ""

        day_text = cell(day_col)
        dd = parse_date(day_text)
        day_date = None
        if isinstance(dd, tuple) and dd and dd[0] == "ambiguous":
            a, b, y = dd[1], dd[2], dd[3]
            if date_order == "day":
                day_date = datetime.date(y, b, a)
            else:
                day_date = datetime.date(y, a, b)
        elif isinstance(dd, datetime.date):
            day_date = dd

        if day_date is not None:
            has_date = True
            if first_date is None:
                first_date = day_date
            day = float((day_date - first_date).days)
        else:
            try:
                day = to_number(day_text)
            except ValueError:
                raise ValueError(f"Line {line_no}: day {day_text!r} is not a number.")
        if day is None:
            raise ValueError(f"Line {line_no}: day {day_text!r} is not a number.")
        if not math.isfinite(day) or not 0 <= day <= 365:
            raise ValueError(f"Line {line_no}: day must be between 0 and 365 days (days since the fire).")

        hours_text = cell(hours_col) if hours_col else ""
        if hours_text == "":
            hours = FIELD_FILE_DEFAULT_HOURS
        else:
            try:
                hours = to_number(hours_text)
            except ValueError:
                raise ValueError(f"Line {line_no}: stagnation_hours {hours_text!r} is not a number.")
            if hours is None or not math.isfinite(hours) or not 0 < hours <= 720:
                raise ValueError(f"Line {line_no}: stagnation_hours must be more than 0 and at most 720.")

        value_text = cell(value_col)
        low = value_text.lower()
        value = None
        lt = None
        if low in ("", "nd", "n.d.", "bdl"):
            value = None
        elif value_text.startswith("<"):
            try:
                lt = to_number(value_text[1:].strip())
            except ValueError:
                raise ValueError(f"Line {line_no}: value {value_text!r} is not a number, ND or <DL.")
            if lt is None or not math.isfinite(lt) or lt <= 0:
                raise ValueError(f"Line {line_no}: value {value_text!r} must be a positive number after <.")
            value = None
        else:
            try:
                value = to_number(value_text)
            except ValueError:
                raise ValueError(f"Line {line_no}: value {value_text!r} is not a number, ND or <DL.")
            if value is None or not math.isfinite(value):
                raise ValueError(f"Line {line_no}: value must be a finite number.")
            if value > BENZENE_SOLUBILITY_UGL:
                raise ValueError(f"Line {line_no}: value {value:g} µg/L is above the solubility of benzene in water "
                                 f"(about {BENZENE_SOLUBILITY_UGL:g} µg/L). Check the units.")

        dl_text = cell(dl_col) if dl_col else ""
        own_limit = False
        if dl_col is None or dl_text == "" or (dl_text.replace(".", "", 1).replace(",", "", 1).lstrip("-").isdigit() and to_number(dl_text) == 0):
            dl = lt if lt is not None else FIELD_DL_UGL
        else:
            try:
                dl = to_number(dl_text)
            except ValueError:
                raise ValueError(f"Line {line_no}: detection_limit {dl_text!r} is not a number.")
            if dl is None or not math.isfinite(dl) or not (MIN_DL_UGL <= dl <= BENZENE_SOLUBILITY_UGL):
                raise ValueError(f"Line {line_no}: detection_limit must be a positive number within the benzene range.")
            if lt is not None and abs(lt - dl) > 1e-9 * max(1.0, dl):
                raise ValueError(f"Line {line_no}: the non-detect {value_text!r} disagrees with detection_limit {dl:g}.")
            own_limit = True
        raw_rows.append(dict(day=day, value=value, hours=hours, dl=dl, line=line_no,
                             day_text=day_text, value_text=value_text, own_limit=own_limit))

    if not raw_rows:
        raise ValueError("The field data file has a header but no measurements.")

    if has_date and first_date is None and parsed_dates:
        first_date = min(parsed_dates)

    own_limits = [float(r["dl"]) for r in raw_rows if r.get("own_limit")]
    has_own_limits = dl_col is not None
    own_limit_count = len(own_limits)
    own_limit_min = min(own_limits) if own_limits else None
    own_limit_max = max(own_limits) if own_limits else None
    preview_rows = [dict(day=_field_data_num(r["day"]), value=r["value_text"] or "ND")
                    for r in raw_rows[:5]]
    data_check = dict(ok=True, rows_read=len(raw_rows), first_day=_field_data_num(raw_rows[0]["day"]),
                      last_day=_field_data_num(raw_rows[-1]["day"]), rows=preview_rows)
    warnings = field_data_warnings([dict(day=r["day"], value=r["value"]) for r in raw_rows])
    seen = set()
    kept = []
    for r in raw_rows:
        key = round(float(r["day"]), 9)
        if key in seen:
            continue
        seen.add(key)
        kept.append(r)
    kept.sort(key=lambda r: (r["day"], r["line"]))
    observations = [dict(
        t_start=float(r["day"]), tau=round(r["hours"] / 24.0, 6),
        value=None if r["value"] is None else max(0.0, float(r["value"])),
        dl=float(r["dl"]), sampled=True, source="user",
    ) for r in kept]
    last_end = max(float(r["day"]) + r["hours"] / 24.0 for r in kept)
    forecast_day = min(365.0, max(FIELD_QOI.t_start, float(math.ceil(last_end + 6.0 - 1e-9))))

    if decimal_sep == "comma":
        dec_phrase = "Decimal comma."
    else:
        dec_phrase = "Decimal point."
    if has_date:
        if date_order == "month":
            date_phrase = "Month first dates."
        else:
            date_phrase = "Day first dates."
        read_line = f"Read {len(raw_rows):,} rows. {dec_phrase} {date_phrase}"
    else:
        read_line = f"Read {len(raw_rows):,} rows. {dec_phrase}"

    return dict(observations=observations, warnings=warnings, n_points=len(raw_rows),
                n_used=len(observations), forecast_day=forecast_day, data_check=data_check,
                rows_in_file=rows_in_file, truncated=truncated,
                read_seconds=round(time.perf_counter() - t0, 6),
                has_own_limits=has_own_limits, own_limit_count=own_limit_count,
                own_limit_min=own_limit_min, own_limit_max=own_limit_max,
                detection_limit_source="file" if has_own_limits else "field",
                rows_with_own_limit=own_limit_count,
                file_has_own_limits=has_own_limits,
                read_line=read_line,
                decimal_style=decimal_sep,
                date_style="month" if date_order == "month" else "day",
                ambiguous_date_rows=ambiguous_rows)


def parse_field_xlsx(data: bytes) -> dict:
    """Read the first sheet of a real .xlsx file through the same Field rows/checks as CSV."""
    import csv
    import io
    from webapp import xlsx_field
    t0 = time.perf_counter()
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError(xlsx_field.NOT_XLSX)
    if len(data) > FIELD_FILE_MAX_BYTES:
        raise ValueError(f"The field data file is too large (limit {FIELD_FILE_MAX_BYTES // 1000} kB).")
    sheet, rows = xlsx_field.first_sheet_rows(bytes(data))
    if not rows:
        raise ValueError(f"Sheet '{sheet}' has no rows. Add a header row and data rows, then try again.")
    for row in rows:
        for cell in row["cells"]:
            if cell["kind"] == "formula":
                raise ValueError(f"Sheet '{sheet}', line {row['row_no']}: cell {cell['ref']} is a formula. "
                                 "Type the number in the cell instead of a formula, then try again.")
    header_cells = rows[0]["cells"]
    header_texts = [c["text"].strip() for c in header_cells]
    norm = [h.lower().replace(" ", "_").replace("-", "_") for h in header_texts]

    def find(aliases):
        return next((i for i, h in enumerate(norm) if h in aliases), None)

    day_idx = find(FIELD_FILE_DAY_COLUMNS)
    value_idx = find(FIELD_FILE_VALUE_COLUMNS)
    hours_idx = find(FIELD_FILE_HOURS_COLUMNS)
    dl_idx = find(FIELD_FILE_DL_COLUMNS)
    missing = [name for name, idx in (("day", day_idx), ("value", value_idx)) if idx is None]
    if missing:
        problems = "; ".join(f"the header must include {name}" for name in missing)
        action = ("Add a day column and a value column" if len(missing) == 2
                  else f"Add a {missing[0]} column")
        raise ValueError(f"Sheet '{sheet}': line 1: {problems} (optional: stagnation_hours, detection_limit). "
                         f"{action}, then try again.")
    numeric = [(day_idx, "day"), (value_idx, "value")]
    if hours_idx is not None:
        numeric.append((hours_idx, "stagnation_hours"))
    if dl_idx is not None:
        numeric.append((dl_idx, "detection_limit"))
    for row in rows[1:]:
        cells = row["cells"]
        for idx, label in numeric:
            cell = cells[idx] if idx < len(cells) else {
                "kind": "empty", "text": "", "ref": f"{xlsx_field.column_ref(idx)}{row['row_no']}"}
            if cell["kind"] in ("empty", "number"):
                continue
            if idx == value_idx and xlsx_field.is_nondetect(cell["text"]):
                continue
            advice = ("Type value as a number, or use ND or <DL for a non-detect, then try again."
                      if idx == value_idx else
                      f"Type {label} as a number, not text, then try again.")
            raise ValueError(f"Sheet '{sheet}', line {row['row_no']}: cell {cell['ref']} is text in a numeric column. "
                             f"{advice}")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for row in rows:
        writer.writerow([c["text"] for c in row["cells"]])
    try:
        parsed = parse_field_csv(out.getvalue())
    except ValueError as exc:
        raise ValueError(f"Sheet '{sheet}': {exc}") from None
    columns = {"day": header_texts[day_idx] or "day", "value": header_texts[value_idx] or "value"}
    parsed["sheet"] = sheet
    parsed["columns"] = columns
    parsed["data_check"] = {**parsed["data_check"], "sheet": sheet}
    parsed["read_seconds"] = round(time.perf_counter() - t0, 6)
    return parsed


def make_field_xlsx(text: str, sheet_name: str = "Sheet1") -> bytes:
    """Make a small practice .xlsx sheet from Field CSV text, using only zipfile and XML."""
    import csv
    from webapp import xlsx_field
    if not isinstance(text, str) or not text.strip():
        raise ValueError("The field data file is empty.")
    lines = [ln for ln in text.lstrip("\ufeff").splitlines()
             if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        raise ValueError("The field data file has no rows.")
    return xlsx_field.rows_to_xlsx(sheet_name, list(csv.reader(lines)))


def parse_custom_csv(text: str) -> dict:
    """Parse a custom-investigation CSV into observation rows (values in the file's units; conversion happens in
    custom_analyze). Raises ValueError naming the line for anything it cannot read unambiguously."""
    import csv
    import io
    if not isinstance(text, str) or not text.strip():
        raise ValueError("The CSV file is empty.")
    if len(text) > 50_000:
        raise ValueError("The CSV file is too large (limit 50 kB, 40 rows).")
    lines = [(i + 1, ln) for i, ln in enumerate(text.lstrip("\ufeff").splitlines())
             if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        raise ValueError("The CSV file has no rows.")
    rows = list(csv.reader([ln for _, ln in lines]))
    header = [h.strip().lower().replace(" ", "_") for h in rows[0]]
    missing = [c for c in CSV_COLUMNS[:4] if c not in header]
    if missing:
        raise ValueError(f"Line {lines[0][0]}: the header must include {', '.join(CSV_COLUMNS[:4])} (optional: sampled). "
                         f"Missing: {', '.join(missing)}. Download the template for the exact format.")
    unknown = [h for h in header if h and h not in CSV_COLUMNS]
    if unknown:
        raise ValueError(f"Line {lines[0][0]}: unknown column(s) {', '.join(unknown)}. Units are chosen in the app, "
                         f"not in the file.")
    col = {h: k for k, h in enumerate(header)}
    out, notes = [], []
    for (ln, _), row in zip(lines[1:], rows[1:]):
        cell = lambda c: (row[col[c]].strip() if c in col and col[c] < len(row) else "")
        if len(row) > len(header):
            raise ValueError(f"Line {ln}: more cells than header columns (a comma inside a number? Use 1500, not 1,500).")

        def num(c, label, required=True):
            v = cell(c)
            if v == "":
                if required:
                    raise ValueError(f"Line {ln}: {label} is missing.")
                return None
            try:
                x = float(v)
            except ValueError:
                raise ValueError(f"Line {ln}: {label} {v!r} is not a number.")
            if not math.isfinite(x) or x < 0:
                raise ValueError(f"Line {ln}: {label} must be a non-negative number.")
            return x

        day = num("flush_day", "flush_day")
        hrs = num("stagnation_hours", "stagnation_hours")
        if not 0 < hrs <= 720:
            raise ValueError(f"Line {ln}: stagnation_hours must be between 0 and 720 (got {hrs:g}).")
        sm = cell("sampled").lower()
        if sm not in ("", "yes", "y", "true", "1", "no", "n", "false", "0"):
            raise ValueError(f"Line {ln}: sampled must be yes or no (got {sm!r}).")
        sampled = sm not in ("no", "n", "false", "0")
        res, dl = cell("result"), num("detection_limit", "detection_limit", required=False)
        value = None
        if sampled:
            if res.startswith("<"):
                try:
                    lt = float(res[1:].strip())
                except ValueError:
                    raise ValueError(f"Line {ln}: result {res!r} is not a number or a '<DL' non-detect.")
                if dl is None:
                    dl = lt
                elif abs(lt - dl) > 1e-9 * max(1.0, dl):
                    raise ValueError(f"Line {ln}: the non-detect {res!r} disagrees with detection_limit {dl:g}.")
            elif res.lower() not in ("", "nd", "n.d.", "bdl"):
                value = num("result", "result")
            if dl is None or dl <= 0:
                raise ValueError(f"Line {ln}: a sampled row needs a positive detection_limit (the laboratory's "
                                 f"reporting limit). PIPEMEMORY does not assume one for your data.")
            if value is not None and value < dl:
                notes.append(f"Line {ln}: {value:g} is below the detection limit {dl:g}; it will be treated as a "
                             f"non-detect (censored), not as a measured value.")
        elif res:
            notes.append(f"Line {ln}: sampled is 'no', so the result {res!r} is ignored (the flush still counts).")
        out.append(dict(t_start=day, tau=round(hrs / 24.0, 6), value=value, dl=dl if sampled else None,
                        sampled=sampled, source="user"))
    if not out:
        raise ValueError("The CSV file has a header but no data rows.")
    prev = None
    for (ln, _), o in zip(lines[1:], out):
        if prev is not None:
            pln, po = prev
            a, b = po["t_start"], po["tau"]
            if o["t_start"] < a - 1e-9:
                raise ValueError(f"Line {ln}: flush_day {o['t_start']:g} is before line {pln} (flush_day {a:g}). "
                                 f"Enter rows in time order, earliest flush first.")
            if o["t_start"] < a + b - 1e-9:
                raise ValueError(f"Line {ln}: the flush on day {o['t_start']:g} overlaps the stagnation from line "
                                 f"{pln} (day {a:g} to day {a + b:g}). Each flush ends the previous stagnation; "
                                 f"correct flush_day or stagnation_hours.")
        prev = (ln, o)
    if len(out) > 40:
        raise ValueError(f"At most 40 rows (got {len(out)}).")
    if not any(o["sampled"] for o in out):
        raise ValueError("No row is sampled: at least one measured result or non-detect is needed.")
    return dict(observations=out, notes=notes, n_rows=len(out))


def custom_scenario_frames(D_cm2_s, K, C_exp, T_exp_days, tests, material: str, inner_radius_cm: float,
                           wall_cm: float) -> dict:
    geom, _ = custom_geometry(material, inner_radius_cm, wall_cm)
    return field_scenario_frames(D_cm2_s, K, C_exp, T_exp_days, tests, geometry=geom)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
LIMITATIONS = [
    "Research prototype and decision-support tool. It does NOT certify water as safe, does not recommend lifting "
    "advisories, and does not replace required regulatory sampling.",
    "Scope: benzene only, polyethylene (HDPE/PEX) pipe walls only. Benzene does not represent all wildfire contaminants.",
    "Physics: Haupert et al. (2023) stagnant-pipe diffusion/partitioning model; lines are assumed stagnant between "
    "flushes. Not validated for flowing networks, fittings, damaged or heat-deformed pipe, or temperature variation.",
    "Pipe geometry is from the paper's SI Table S1 (measured lab pipes); real service lines may differ. "
    "Detection limits are assumptions.",
    "A non-detect is not proof of absence; it is treated as a censored observation.",
    "Predictions are model outputs (simulated), not measurements. The history is generally not identifiable; "
    "several histories fit the same data.",
    "Evidence levels: [REPRO] reproduces the paper's model curves; [EXP] retrospective lab hold-out on EPA data "
    "(leak-free RMS log error 0.163); [SYN] simulated benchmark. None is field validation.",
    SAMPLE_WAIT_MODEL_LIMIT,
    "Real decisions require qualified engineers, accredited laboratories and regulators.",
]

REFERENCES = [
    "Haupert L.M. et al. (2023) Benzene Diffusion and Partitioning in Contaminated Drinking Water Pipes under "
    "Stagnant Conditions. ACS ES&T Water. doi:10.1021/acsestwater.3c00040",
    "US EPA (2023) Sorption modeling data for benzene in polyethylene pipe. doi:10.23719/1528322 (public domain)",
    "US EPA (2021) Addressing contamination of drinking water distribution systems from VOCs after wildfires. "
    "EPA 817-F-21-011",
]


def export_markdown(state: dict) -> str:
    u = state.get("units", "")
    L = ["# PIPEMEMORY - Supplemental Investigation Plan", "",
         f"_Generated {time.strftime('%Y-%m-%d %H:%M')}. Research prototype; decision support only._", "",
         "> **This plan does not certify water safety and does not replace mandatory regulatory sampling.** "
         "It proposes SUPPLEMENTAL measurements that the model expects to be most informative.", "",
         f"**Data type:** {state.get('kind')}  ", f"**Units:** {u}", ""]
    if state.get("mode") == "epa":
        c = state["case"]
        L.append(f"## Pipe\n\n{c['label']} (EPA {state['sheet']}, Table 1 row {c['row']}); inner radius "
                 f"{c['inner_radius_cm']} cm, wall {c['wall_cm']} cm (SI Table S1, measured).")
        L.append("\n## Measurements used (EPA, measured; converted to mg/L with Table 1 C0)\n")
        L.append("| day | measured (mg/L) |\n|---|---|")
        for p in state["points"]:
            if p["role"] == "observed":
                L.append(f"| {p['day']} | {p['value']} |")
    elif state.get("mode") == "custom":
        g = state["geometry"]
        L.append(f"## Pipe (entered by the user)\n\n{g.get('material_label', g['name'])}: inner radius "
                 f"{g['inner_radius_cm']} cm, wall {g['wall_cm']} cm."
                 + (" **Wall thickness treated as uncertain: drawn from 0.8 to 1.25 times the entered value.**"
                    if g.get("wall_uncertain") else "")
                 + ("" if g.get("in_measured_range", True) else " **Outside the measured range of the lab pipes "
                    "behind the model's parameters: the physics extrapolates.**"))
        L.append("\nFlush and sampling history confirmed complete by the user: "
                 f"{'yes' if state.get('flush_log_confirmed') else 'NO'}.")
        qoi_state = state.get("qoi") or {}
        wait_hours = state.get("forecast_stagnation_hours")
        if wait_hours is None:
            wait_hours = int(round(float(qoi_state.get("tau", 3.0)) * 24))
        L.append(f"\n{SAMPLE_WAIT_LABEL}: {int(wait_hours)} hours.")
        iu, f = state.get("input_units", "ug/L"), float(state.get("unit_factor", 1.0))
        L.append(f"\n## Measurements used (USER-PROVIDED, entered in {iu}; analysed in ug/L)\n")
        L.append(f"| test start (day) | stagnation (h) | sampled | value ({iu}) | DL ({iu}) | analysed (ug/L) |\n|---|---|---|---|---|---|")
        for o in state["observations"]:
            if o.get("sampled", True) is False:
                L.append(f"| {o['t_start']:g} | {o['tau'] * 24:.0f} | flush only | - | - | - |")
                continue
            ve = f"ND (<{o['dl'] / f:.4g})" if o["value"] is None else f"{o['value'] / f:.4g}"
            vu = f"ND (<{o['dl']:.4g})" if o["value"] is None else f"{o['value']:.4g}"
            L.append(f"| {o['t_start']:g} | {o['tau'] * 24:.0f} | yes | {ve} | {o['dl'] / f:.4g} | {vu} |")
    else:
        g = state["geometry"]
        L.append(f"## Pipe\n\n{g['name']}: inner radius {g['inner_radius_cm']} cm, wall {g['wall_cm']} cm.")
        qoi_state = state.get("qoi") or {}
        wait_hours = state.get("forecast_stagnation_hours")
        if wait_hours is None:
            wait_hours = int(round(float(qoi_state.get("tau", 3.0)) * 24))
        L.append(f"\n{SAMPLE_WAIT_LABEL}: {int(wait_hours)} hours.")
        L.append("\n## Measurements used (SIMULATED unless entered by the user)\n")
        L.append("| test start (day) | stagnation (h) | value (ug/L) | DL |\n|---|---|---|---|")
        for o in state["observations"]:
            v = o["value"] if o["value"] is not None else f"ND (<{o['dl']})"
            L.append(f"| {o['t_start']:g} | {o['tau'] * 24:.0f} | {v} | {o['dl']} |")
    d = state["diagnostics"]
    opt = (" (estimated from the residuals of the entered results, each result held out in turn: option chosen by "
           "the user)" if state.get("adaptive_sigma") and not state.get("adaptive_sigma_blocked") else "")
    n_phys, n_conc = d.get("n_phys", 300), d.get("n_conc", N_CONC)
    ens_txt = (" (larger history ensemble option chosen by the user; the default is 300 physics draws x 90 "
               "concentration levels)" if state.get("large_ensemble") and not state.get("large_ensemble_blocked") else "")
    if state.get("flow_blocked") or d.get("flow_blocked"):
        flow_txt = ("flow option: requested but blocked. Every test starts as the previous test ends, with no idle gap "
                    "(a stagnant soak protocol). A flow answer is not supported by this protocol, so the forecast and "
                    "the plan use the stagnant answer instead; the flow switch stayed on and did not change the result")
    elif state.get("flow_ramp"):
        flow_txt = ("flow option: steady rising flow ramp allowed between tests, option chosen by the user: "
                    "mixture of stagnant gaps, full-gap flowing use, an unknown flowing fraction of each gap, and a "
                    "steady rising ramp across gaps; the ramp gets half the prior weight and the other three "
                    "one-sixth each (not equal weights). If the flowing-use option was also ticked, this ramp "
                    "mixture replaces it")
    elif state.get("flow_uncertain"):
        flow_txt = ("flow option: flowing use between tests allowed, option chosen by the user: equal-weight "
                    "mixture of stagnant gaps, full-gap flowing use, and an unknown flowing fraction of each gap "
                    "estimated from the results")
    else:
        flow_txt = "flow option: none (between tests the line is assumed stagnant, the default)"
    plan_sigma = d.get("plan_sigma", d["sigma"])
    L += ["\n## Inference\n",
          f"- Scenarios evaluated: {d['n_scenarios']}; effective physics scenarios retained: {d['ess']}.",
          f"- History ensemble size: {n_phys} physics draws x {n_conc} concentration levels = {d['n_scenarios']} "
          f"scenarios{ens_txt}.",
          f"- {flow_txt[0].upper() + flow_txt[1:]}.",
          f"- Sigma: forecast sigma = {d['sigma']}{opt}; plan sigma = {plan_sigma} (the plan scores candidate "
          f"tests with this value).",
          f"- Largest point miss {d['best_chi2']} vs threshold {d['chi2_threshold']} "
          f"(mismatch test uses the starting noise level{', not the higher fitted noise estimate' if state.get('adaptive_sigma') else ''}): "
          f"{'MODEL MISMATCH - do not rely on predictions' if d['mismatch'] else 'no mismatch detected'}."]
    if "structures" in d:
        L.append("- Structure list (posterior weights): "
                 + "; ".join(f"{k}: {v}" for k, v in d["structures"].items()) + ".")
        slope = d.get("mean_flow_slope")
        L.append(f"- Mean flow fraction: {d.get('mean_flow_fraction')}; mean flow slope per gap: "
                 f"{slope if slope is not None else 'not modelled (no ramp structure)'}.")
    else:
        L.append("- Structure list: stagnant gaps only (default); mean flow fraction and slope are not modelled.")
    if state.get("flow_blocked") or d.get("flow_blocked"):
        L.append("- Flow option blocked: the tests form a stagnant soak protocol, so the flow answer is not supported "
                 "and the stagnant answer is the one to use.")
    L.append(f"- Error model: log-normal, sigma = {d['sigma']}{opt}; non-detects censored at DL = {d['dl']} {u}.")
    if state.get("mode") == "custom" and state.get("geometry", {}).get("wall_uncertain") \
            and not state.get("wall_blocked"):
        L.append(f"- {(d.get('wall_check') or {}).get('line') or WALL_CHECK_PENDING}")
    for wv in d["warnings"]:
        L.append(f"- WARNING: {wv}")
    mg = state["marginals"]
    L.append("\n### Plausible histories (5th / 50th / 95th percentile)\n")
    L.append("| parameter | 5% | median | 95% |\n|---|---|---|---|")
    for k, lab in (("C_exp", f"exposure concentration ({u})"), ("T_exp_days", "exposure duration (days)"),
                   ("D_cm2_s", "D (cm2/s)"), ("K", "K (-)")):
        a, b, c_ = mg[k]
        L.append(f"| {lab} | {a:.3g} | {b:.3g} | {c_:.3g} |")
    q = state["qoi"]
    L.append(f"\n## Forecast (SIMULATED model output)\n\n{q['label']}: median {q['quantiles']['q50']} {u}, "
             f"90% interval {q['quantiles']['q05']} - {q['quantiles']['q95']} {u}.")
    if q.get("p_exceed") is not None:
        pe = q['p_exceed']; pe_s = "< 0.001" if pe < 1e-3 else "> 0.999" if pe > 0.999 else f"{pe:.2g}"
        L.append(f"\nModelled probability of exceeding {q['threshold']} {u}, under this model: {pe_s} "
                 f"(a model output, not a compliance determination).")
    ro = state.get("answer_rests_on") or _build_answer_rests_on(state)
    sens = ro.get("sensitivity") or {}
    sens_line = sens.get("line") or ro.get("sensitivity_line") or "Option check: not available in this export."
    L.append("\n## What this answer rests on\n")
    L.append(f"- Forecast: {ro['forecast_line']}")
    L.append(f"- {ro['options_used_line']}")
    L.append(f"- {ro['options_blocked_line']}")
    L.append(f"- {ro['warnings_line']}")
    L.append(f"- {sens_line}")
    L.append("\n## Recommended supplemental measurements\n")
    if not state.get("plan"):
        L.append("No feasible candidates within the budget.")
    for s in state.get("plan", []):
        if state.get("mode") == "epa":
            L.append(f"{s['rank']}. **Analyse the day-{s['day']} extraction.** {s['why']}")
        else:
            L.append(f"{s['rank']}. **Day {s['t_start']:g}: flush, {s['tau'] * 24:.0f}-h stagnation, first draw.** {s['why']}")
    pm = state.get("plan_meta") or {}
    if pm.get("stop_reason") and pm.get("unspent"):
        L.append(f"\nThe optimizer left {pm['unspent']:g} of the budget unspent: {pm['stop_reason']}.")
    if state.get("strategies"):
        key = "expected_var" if state.get("mode") == "epa" else "expected_objective"
        L.append("\n## Comparison with other schedules (same budget, same candidates)\n")
        L.append("| strategy | samples | expected posterior uncertainty (lower is better) |\n|---|---|---|")
        for s in state["strategies"]:
            picks = (", ".join(f"day {x}" for x in s["days"]) if "days" in s else
                     ", ".join(f"d{t['t_start']:g}/{t['tau'] * 24:.0f}h" for t in s["tests"]))
            L.append(f"| {s['name']} | {picks} | {s.get(key)} |")
        L.append("\nExpected values are model-based (preposterior Monte Carlo under the current scenario ensemble).")
    L.append("\n## Assumptions and limitations\n")
    if state.get("mode") == "custom":
        L += [f"- {x}" for x in state.get("assumptions") or CUSTOM_ASSUMPTIONS]
        L += [f"- {x}" for x in LIMITATIONS if not x.startswith("Pipe geometry is from")]
        L.append("- Pipe geometry was entered by the user; it is not checked against the actual service line.")
    else:
        L += [f"- {x}" for x in LIMITATIONS]
    L.append("\n## References\n")
    L += [f"- {x}" for x in REFERENCES]
    return "\n".join(L) + "\n"
