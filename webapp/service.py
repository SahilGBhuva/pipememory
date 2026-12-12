"""Application service layer for the PIPEMEMORY web app.

Thin orchestration over the scientific modules (src/physics, src/inference,
src/optimization). Every number returned here is computed by those modules at
request time; nothing is hard-coded except documented inputs (EPA data, Table 1
parameters, stated assumptions).

Two modes:
  * "epa"   : RETROSPECTIVE LAB evidence. Real measured EPA benzene extraction
              data (Haupert et al. 2023; doi:10.23719/1528322). Measured values are
              reported in the dataset as 100*C/C0; we convert to mg/L with the
              paper's Table 1 (fitted) C0. Initial observations = days 0-3; the
              optimizer chooses which further archived extractions to analyse;
              the forecast target is the day-27 rebound, held out for testing.
  * "field" : SIMULATED post-wildfire service line. A hidden synthetic truth
              generates 'measurements' (labelled SIMULATED everywhere).
"""
from __future__ import annotations

import math
import time
from copy import copy
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from src.inference.ensemble import (Prior, StagnationTest, build_ensemble, parameter_marginals,
                                    predict_field_tests, update, weighted_quantiles)
from src.optimization import design as D_
from src.optimization.design import Designer
from src.physics.pipe_wall import INCH_CM, PipeGeometry, PipeState, WallModel, cm2s_to_cm2day

REPO = Path(__file__).resolve().parents[1]
FIG2_CSV = REPO / "data" / "processed" / "epa_fig2_long.csv"

SIGMA = 0.15  # log-residual SD; Fig1 measured-vs-model SD = 0.142 (results/epa_validation.md)
LAB_DL_MGL = 0.24  # ASSUMPTION: paper's metal-control extracts were < 0.24 mg/L
FIELD_DL_UGL = 0.5  # ASSUMPTION: typical EPA 524.2 reporting limit; no source states it
MCL_FED_UGL = 5.0
MCL_CA_UGL = 1.0
WALL_CM_EPA = 0.40  # inferred (results/epa_validation.md)
N_CELLS = 30
QUANTS = (0.05, 0.25, 0.5, 0.75, 0.95)
QKEYS = ["q05", "q25", "q50", "q75", "q95"]

# Table 1 (Haupert et al. 2023): fitted C0 (mg/L), K, D (cm2/s), soak days. Geometry per epa_validation.
EPA_CASES = {
    "Fig2a": dict(label='HDPE A 3/4" - 2-week soak', material="HDPE", id_in=0.824, K=26.0, D=2.35e-9,
                  C0=272.0, soak_days=14, row=4),
    "Fig2b": dict(label='HDPE A 1/2" - 8-week soak', material="HDPE", id_in=0.622, K=23.0, D=1.48e-9,
                  C0=268.0, soak_days=56, row=1),
    "Fig2c": dict(label='PEX-b 1/2" - 2-week soak', material="PEX-b", id_in=0.495, K=25.0, D=1.84e-9,
                  C0=233.0, soak_days=14, row=9),
    "Fig2d": dict(label='Field-aged HDPE - 2-week soak', material="HDPE", id_in=0.824, K=23.0, D=3.26e-9,
                  C0=296.0, soak_days=14, row=8),
}
EPA_QOI_DAY = 27
EPA_INITIAL_DAYS = (0, 1, 2, 3)
EPA_PRIOR = Prior(D_cm2_s=(0.2e-9, 6.0e-9), K=(21.0, 27.0), T_exp_days=(1.0, 90.0), C_exp=(10.0, 3000.0),
                  exposure_mode="batch")

STRATEGIES = [
    ("optimizer", "PIPEMEMORY optimizer", "Greedy Bayesian design: largest expected reduction in forecast uncertainty per sample."),
    ("conventional", "Conventional 72-h", "Samples after 72-h (or longer) stagnations, earliest first (OHA 2020 / EPA 2021 practice)."),
    ("uniform", "Uniform spacing", "Evenly spaced across the remaining schedule."),
    ("random", "Random", "Uniformly random feasible samples (averaged over 20 seeds)."),
    ("max_variance", "Max-variance heuristic", "Largest current predictive spread, no look-ahead."),
    ("max_conc", "Max-concentration strawman", "Sample where the predicted concentration is highest."),
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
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


@lru_cache(maxsize=1)
def epa_table() -> pd.DataFrame:
    return pd.read_csv(FIG2_CSV)


def epa_case(sheet: str) -> dict:
    if sheet not in EPA_CASES:
        raise ValueError(f"Unknown EPA case {sheet!r}.")
    c = EPA_CASES[sheet]
    d = epa_table()
    d = d[d.sheet == sheet].sort_values("day")
    days = [int(x) for x in d.day]
    meas = d.c_over_c0_pct_measured.to_numpy() / 100.0 * c["C0"]
    model = d.c_over_c0_pct_papermodel.to_numpy() / 100.0 * c["C0"]
    return dict(sheet=sheet, **c, wall_cm=WALL_CM_EPA, days=days, measured_mgL=meas, paper_model_mgL=model)


def epa_geometry(case) -> PipeGeometry:
    return PipeGeometry(case["id_in"] * INCH_CM / 2.0, WALL_CM_EPA)


@lru_cache(maxsize=8)
def _epa_ensemble(sheet: str, n_phys: int, seed: int):
    case = epa_case(sheet)
    return build_ensemble(epa_geometry(case), case["days"], EPA_PRIOR, n_phys=n_phys, n_conc=60, seed=seed,
                          mode="lab_chain", n_cells=N_CELLS)


def _copy_ens(ens):
    e = copy(ens)
    e.log_w = np.zeros_like(ens.log_w)
    return e


# ---------------------------------------------------------------------------
# generic summaries
# ---------------------------------------------------------------------------
def _bands(ens) -> dict:
    w = ens.weights()
    out = {k: [] for k in QKEYS}
    for j in range(len(ens.specs)):
        for k, v in zip(QKEYS, weighted_quantiles(ens.pred(j), w, QUANTS)):
            out[k].append(_r(v))
    return out


def _histories(ens, n_show: int = 4) -> list[dict]:
    """Distinct high-posterior histories: best-weighted scenario within each exposure-duration quantile bin."""
    w = ens.weights()
    flat = w.ravel()
    top = np.argsort(flat)[::-1][:4000]
    top = top[flat[top] > flat[top[0]] * 1e-3]
    p_idx, c_idx = np.unravel_index(top, w.shape)
    lt = np.log(ens.phys[p_idx, 2])
    picks = []
    if len(top) <= n_show:
        picks = list(range(len(top)))
    else:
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
                        C_exp=_r(ens.conc[c]), curve=_rl(ens.unit_pred[p] * ens.conc[c])))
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


def _diag(diag, ens, dl):
    return dict(n_obs=diag.n_obs, ess=_r(diag.ess), n_scenarios=ens.n_scenarios, best_chi2=_r(diag.best_chi2),
                chi2_threshold=_r(diag.chi2_threshold), mismatch=diag.mismatch, warnings=diag.warnings,
                sigma=SIGMA, dl=dl)


# ---------------------------------------------------------------------------
# strategies on integer (lab-chain) candidates
# ---------------------------------------------------------------------------
def _lab_strategy(name, des: Designer, cand_days, cand_idx, budget, seed=0, conv_days=()):
    n = len(cand_days)
    budget = int(min(budget, n))
    if budget <= 0:
        return []
    if name == "optimizer":
        plan = des.greedy(cand_days, cand_idx, budget, now=-1)
        return [cand_days.index(s.test) for s in plan.steps]
    if name == "conventional":
        pref = [i for i, d in enumerate(cand_days) if d in conv_days]
        return (pref + [i for i in range(n) if i not in pref])[:budget]
    if name == "uniform":
        out = []
        for t in np.linspace(0, n - 1, budget):
            out.append(min((i for i in range(n) if i not in out), key=lambda i: abs(i - t)))
        return out
    if name == "random":
        return [int(i) for i in np.random.default_rng(seed).permutation(n)[:budget]]
    if name == "max_variance":
        lv = np.log(np.maximum(des.F[:, cand_idx], 1e-12)).var(axis=0)
        return [int(i) for i in np.argsort(-lv)[:budget]]
    if name == "max_conc":
        med = np.median(des.F[:, cand_idx], axis=0)
        return [int(i) for i in np.argsort(-med)[:budget]]
    raise ValueError(name)


def _long_stagnation_days(days) -> list[int]:
    """Extraction days preceded by >= 3-day (72-h) stagnation: the conventional first-draw samples."""
    return [b for a, b in zip(days, days[1:]) if b - a >= 3]


# ---------------------------------------------------------------------------
# EPA mode
# ---------------------------------------------------------------------------
def epa_cases_meta() -> list[dict]:
    out = []
    for s in EPA_CASES:
        c = epa_case(s)
        out.append(dict(sheet=s, label=c["label"], material=c["material"], id_in=c["id_in"], wall_cm=WALL_CM_EPA,
                        K=c["K"], D_cm2_s=c["D"], C0_mgL=c["C0"], soak_days=c["soak_days"], table1_row=c["row"],
                        days=c["days"], n_points=len(c["days"])))
    return out


def epa_analyze(sheet: str = "Fig2a", observed_days=None, budget: int = 3, n_phys: int = 300, seed: int = 0,
                reveal_target: bool = False) -> dict:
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
    ens = _copy_ens(_epa_ensemble(sheet, n_phys, seed))
    prior_b = _bands(ens)
    meas = case["measured_mgL"]
    obs = [(days.index(d), float(meas[days.index(d)]), LAB_DL_MGL) for d in observed_days]
    diag = update(ens, obs, SIGMA)
    qj = days.index(EPA_QOI_DAY)
    w = ens.weights()
    uni = np.ones_like(w) / w.size

    cand_days = [d for d in days if d not in observed_days and d != EPA_QOI_DAY]
    cand_idx = [days.index(d) for d in cand_days]
    des = Designer(ens, qj, SIGMA, LAB_DL_MGL, n_particles=1000, n_futures=200, seed=seed)
    candidates, plan_out, strategies = [], [], []
    if cand_days and budget > 0:
        plan = des.greedy(cand_days, cand_idx, min(budget, len(cand_days)), now=-1)
        F = des.F
        lq = np.log(np.maximum(F[:, qj], 1e-12))
        for d, j in zip(cand_days, cand_idx):
            candidates.append(dict(day=d, reduction=_r(plan.candidate_scores.get(j)),
                                   eig_bits=_r(plan.candidate_eig_bits.get(j)),
                                   pred_median=_r(np.median(F[:, j])),
                                   log_sd=_r(np.log(np.maximum(F[:, j], 1e-12)).std()),
                                   chosen=any(s.test == d for s in plan.steps)))
        for k, s in enumerate(plan.steps):
            lf = np.log(np.maximum(F[:, s.spec_index], 1e-12))
            corr = float(np.corrcoef(lf, lq)[0, 1]) if lf.std() > 0 and lq.std() > 0 else 0.0
            plan_out.append(dict(rank=k + 1, day=int(s.test), expected_var_after=_r(s.expected_objective),
                                 reduction=_r(s.reduction), eig_bits=_r(s.eig_bits), corr_with_target=_r(corr, 3),
                                 why=_explain_lab(int(s.test), k, s, corr, days)))
        conv = _long_stagnation_days(days)
        for key, name, desc in STRATEGIES:
            if key == "random":
                ev = float(np.mean([des.expected_objective(
                    [cand_idx[i] for i in _lab_strategy(key, des, cand_days, cand_idx, budget, seed=s)]) for s in range(20)]))
                picks = [cand_days[i] for i in _lab_strategy(key, des, cand_days, cand_idx, budget, seed=0)]
            else:
                sel = _lab_strategy(key, des, cand_days, cand_idx, budget, conv_days=conv)
                picks = [cand_days[i] for i in sel]
                ev = des.expected_objective([cand_idx[i] for i in sel])
            strategies.append(dict(key=key, name=name, desc=desc, days=sorted(picks), expected_var=_r(ev),
                                   expected_sd_factor=_r(math.exp(math.sqrt(max(ev, 0))))))
    points = [dict(day=d, value=_r(meas[i]), paper_model=_r(case["paper_model_mgL"][i]),
                   role=("observed" if d in observed_days else ("target" if d == EPA_QOI_DAY else "holdout")))
              for i, d in enumerate(days)]
    return dict(
        mode="epa", kind="RETROSPECTIVE LAB DATA (EPA, public domain)", sheet=sheet, case=_case_public(case),
        units="mg/L", days=days, observed_days=observed_days, points=points,
        bands=_bands(ens), prior_bands=prior_b,
        qoi=dict(day=EPA_QOI_DAY, label="Day-27 extraction after a 3-day stagnation (held-out forecast target)",
                 quantiles=_qd(weighted_quantiles(ens.pred(qj), w, QUANTS)),
                 prior_quantiles=_qd(weighted_quantiles(ens.pred(qj), uni, QUANTS)),
                 current_var=_r(des.expected_objective([])),
                 measured=_r(meas[qj]) if reveal_target else None),
        diagnostics=_diag(diag, ens, LAB_DL_MGL),
        marginals=parameter_marginals(ens), marginal_hists=_marginal_hists(ens),
        truth_protocol=dict(C0_mgL_fitted=case["C0"], soak_days=case["soak_days"], D_cm2_s=case["D"], K=case["K"],
                            note="Table 1 values (C0 and D were fitted by the paper); shown only for comparison."),
        histories=_histories(ens),
        candidates=candidates, plan=plan_out, budget=budget, strategies=strategies,
        holdout_eval=_holdout_eval(ens, days, meas, observed_days),
        runtime_s=_r(time.perf_counter() - t0, 3),
    )


def _case_public(case):
    return {k: (_rl(v) if isinstance(v, np.ndarray) else v) for k, v in case.items()}


def _explain_lab(day, k, step, corr, days):
    prev = max(d for d in days if d < day)
    s = (f"The day-{day} extraction follows a {day - prev}-day stagnation. Across the plausible histories its "
         f"log-concentration correlates {corr:+.2f} with the day-27 forecast, and it is expected to carry "
         f"{step.eig_bits:.2f} bits about which history is true. ")
    s += ("It gives the largest expected reduction in forecast variance of any single analysis."
          if k == 0 else "Given the earlier picks, it adds the most remaining expected information.")
    return s


def _holdout_eval(ens, days, meas, observed_days):
    w = ens.weights()
    rows = []
    for i, d in enumerate(days):
        if d in observed_days:
            continue
        q = weighted_quantiles(ens.pred(i), w, (0.05, 0.5, 0.95))
        rows.append(dict(day=d, measured=_r(meas[i]), median=_r(q[1]), lo90=_r(q[0]), hi90=_r(q[2]),
                         log_err=_r(math.log(q[1] / meas[i])), covered=bool(q[0] <= meas[i] <= q[2])))
    if not rows:
        return dict(rows=[], rms_log=None, coverage90=None, n=0)
    le = np.array([r["log_err"] for r in rows])
    return dict(rows=rows, rms_log=_r(float(np.sqrt(np.mean(le ** 2)))),
                coverage90=_r(float(np.mean([r["covered"] for r in rows]))), n=len(rows))


@lru_cache(maxsize=32)
def epa_benchmark(budget: int = 2, n_phys: int = 300, seed: int = 0) -> dict:
    """Real-data retrospective benchmark: every strategy gets days 0-3, picks `budget`
    further extractions (excluding day 27), receives their REAL measured values, and
    forecasts the held-out day-27 measurement. Same ensemble, candidates and budget."""
    if not (1 <= budget <= 8):
        raise ValueError("Benchmark budget must be 1-8.")
    t0 = time.perf_counter()
    rows, base_rows = [], []
    for sheet in EPA_CASES:
        case = epa_case(sheet)
        days, meas = case["days"], case["measured_mgL"]
        base = list(EPA_INITIAL_DAYS)
        ens = _copy_ens(_epa_ensemble(sheet, n_phys, seed))
        update(ens, [(days.index(d), float(meas[days.index(d)]), LAB_DL_MGL) for d in base], SIGMA)
        qj = days.index(EPA_QOI_DAY)
        truth = float(meas[qj])
        q = weighted_quantiles(ens.pred(qj), ens.weights(), (0.05, 0.5, 0.95))
        base_rows.append(dict(abs_log_err=abs(math.log(q[1] / truth)), log_width90=math.log(q[2] / q[0]),
                              covered=q[0] <= truth <= q[2]))
        cand_days = [d for d in days if d not in base and d != EPA_QOI_DAY]
        cand_idx = [days.index(d) for d in cand_days]
        des = Designer(ens, qj, SIGMA, LAB_DL_MGL, n_particles=1000, n_futures=200, seed=seed)
        conv = _long_stagnation_days(days)
        for key, name, _ in STRATEGIES:
            errs, widths, cov = [], [], []
            for s in (range(20) if key == "random" else [0]):
                sel = _lab_strategy(key, des, cand_days, cand_idx, budget, seed=s, conv_days=conv)
                e2 = _copy_ens(ens)
                chosen = base + [cand_days[i] for i in sel]
                update(e2, [(days.index(d), float(meas[days.index(d)]), LAB_DL_MGL) for d in chosen], SIGMA)
                q = weighted_quantiles(e2.pred(qj), e2.weights(), (0.05, 0.5, 0.95))
                errs.append(abs(math.log(q[1] / truth)))
                widths.append(math.log(q[2] / q[0]))
                cov.append(q[0] <= truth <= q[2])
            pick0 = _lab_strategy(key, des, cand_days, cand_idx, budget, seed=0, conv_days=conv)
            rows.append(dict(sheet=sheet, strategy=key, name=name, days=sorted(cand_days[i] for i in pick0),
                             abs_log_err=_r(np.mean(errs)), log_width90=_r(np.mean(widths)),
                             coverage90=_r(np.mean(cov)), truth=_r(truth)))
    pooled = []
    for key, name, desc in STRATEGIES:
        r = [x for x in rows if x["strategy"] == key]
        pooled.append(dict(strategy=key, name=name, desc=desc,
                           mean_abs_log_err=_r(np.mean([x["abs_log_err"] for x in r])),
                           mean_log_width90=_r(np.mean([x["log_width90"] for x in r])),
                           coverage90=_r(np.mean([x["coverage90"] for x in r]))))
    return dict(kind="RETROSPECTIVE LAB DATA - 4 EPA pipe experiments (small n; not field validation)",
                budget=budget, rows=rows, pooled=pooled,
                no_extra=dict(mean_abs_log_err=_r(np.mean([b["abs_log_err"] for b in base_rows])),
                              mean_log_width90=_r(np.mean([b["log_width90"] for b in base_rows])),
                              coverage90=_r(np.mean([b["covered"] for b in base_rows]))),
                n_cases=len(EPA_CASES), runtime_s=_r(time.perf_counter() - t0, 3),
                caveat="Four lab curves only; differences of this size between strategies are not statistically "
                       "established. See the synthetic benchmark for many hidden-truth cases.")


# ---------------------------------------------------------------------------
# Forward simulation for the 3D cutaway (solver-driven frames)
# ---------------------------------------------------------------------------
def simulate_frames(id_in: float, wall_cm: float, D_cm2_s: float, K: float, ops: list, n_frames: int = 160,
                    n_cells: int = N_CELLS) -> dict:
    """Run an operation list and return wall/water states at frames for animation.

    ops: [{"op": "expose_batch"|"expose"|"flush"|"fill"|"stagnate"|"flow", "C", "days", "label", "sample"}]
    ('flow' = clean water continuously replaced, i.e. normal service.)
    """
    if not (0 < id_in < 24 and 0 < wall_cm < 10):
        raise ValueError("Pipe inner diameter (in) or wall thickness (cm) out of range.")
    if not (1e-12 < D_cm2_s < 1e-6 and 0 < K < 1e4):
        raise ValueError("D or K out of range.")
    if not ops or len(ops) > 400:
        raise ValueError("Operation list must have 1-400 entries.")
    geo = PipeGeometry(id_in * INCH_CM / 2.0, wall_cm)
    m = WallModel(geo, cm2s_to_cm2day(D_cm2_s), K, n_cells=n_cells, grid_stretch=1.5, outer_bc="sink")
    s = PipeState(m)
    total = sum(float(o.get("days", 0) or 0) for o in ops)
    # frames are allotted by sqrt(duration) so short stagnations (where rebound happens) stay visible
    wsum = sum(math.sqrt(max(float(o.get("days", 0) or 0), 0)) for o in ops) or 1.0
    if not (0 < total <= 3650):
        raise ValueError("Total duration must be between 0 and 3650 days.")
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
            snap(kind)
        segments.append(dict(kind=kind, t0=_r(t_start, 6), t1=_r(t, 6), label=label, C=_r(C)))
        if o.get("sample"):
            samples.append(dict(t=_r(t, 6), Cw=_r(s.Cw), label=label))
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
    out = simulate_frames(case["id_in"], WALL_CM_EPA, D_cm2_s, K, ops)
    out["t_offset"] = -T_exp_days  # schedule day 0 = end of soak
    return out


# ---------------------------------------------------------------------------
# Field mode (SIMULATED site)
# ---------------------------------------------------------------------------
FIELD_TAUS = (1 / 3, 1.0, 3.0, 7.0)
FIELD_STARTS = (0, 3, 7, 10, 14, 21, 28, 35, 42, 49, 56)
FIELD_QOI = StagnationTest(90.0, 3.0, "72-h stagnation first draw starting day 90")
FIELD_TRUTH = dict(C_exp=1500.0, T_exp_days=21.0, D_cm2_s=2.3e-9, K=24.0)  # SYNTHETIC hidden truth
FIELD_GEOMETRY = dict(id_in=0.824, wall_cm=0.25)  # 3/4" service line; wall thickness is an assumption
FIELD_PRIOR = Prior(D_cm2_s=(0.2e-9, 6.0e-9), K=(21.0, 27.0), T_exp_days=(1.0, 60.0), C_exp=(10.0, 1.0e5),
                    exposure_mode="held")
FIELD_DEFAULT_OBS = [(0.0, 1 / 3), (3.0, 1.0), (7.0, 1 / 3)]


def _field_specs(extra_tests=()):
    specs = [StagnationTest(float(a), float(b)) for a in FIELD_STARTS for b in FIELD_TAUS]
    for t in extra_tests:
        if all(abs(t.t_start - s.t_start) > 1e-6 or abs(t.tau - s.tau) > 1e-6 for s in specs):
            specs.append(t)
    specs.append(FIELD_QOI)
    return specs


def _field_geo(id_in, wall_cm):
    if not (0.2 <= id_in <= 4 and 0.05 <= wall_cm <= 2):
        raise ValueError("Inner diameter must be 0.2-4 in and wall 0.05-2 cm.")
    return PipeGeometry(id_in * INCH_CM / 2.0, wall_cm)


@lru_cache(maxsize=16)
def _field_ensemble(extra: tuple, id_in: float, wall_cm: float, n_phys: int, seed: int):
    specs = _field_specs([StagnationTest(a, b) for a, b in extra])
    return build_ensemble(_field_geo(id_in, wall_cm), specs, FIELD_PRIOR, n_phys=n_phys, n_conc=60, seed=seed,
                          mode="field", n_cells=N_CELLS)


def field_truth_value(t_start: float, tau: float, id_in: float, wall_cm: float, noise_seed: int | None = 0):
    """SIMULATED measurement from the hidden synthetic truth (log-normal noise, sigma=SIGMA)."""
    tr = FIELD_TRUTH
    m = WallModel(_field_geo(id_in, wall_cm), cm2s_to_cm2day(tr["D_cm2_s"]), tr["K"], n_cells=N_CELLS,
                  grid_stretch=1.5)
    y = predict_field_tests(m, tr["T_exp_days"], [StagnationTest(t_start, tau)], "held")[0] * tr["C_exp"]
    if noise_seed is not None:
        rng = np.random.default_rng(int(1000 * t_start + 24 * 37 * tau) + noise_seed)
        y *= math.exp(SIGMA * rng.standard_normal())
    return float(y)


def field_default_observations(id_in=None, wall_cm=None):
    id_in = float(id_in or FIELD_GEOMETRY["id_in"])
    wall_cm = float(wall_cm or FIELD_GEOMETRY["wall_cm"])
    out = []
    for a, b in FIELD_DEFAULT_OBS:
        v = field_truth_value(a, b, id_in, wall_cm)
        out.append(dict(t_start=a, tau=b, value=_r(v, 3) if v >= FIELD_DL_UGL else None, dl=FIELD_DL_UGL,
                        source="simulated"))
    return out


def _parse_field_obs(observations):
    obs = []
    for o in observations:
        try:
            a, b = float(o["t_start"]), float(o["tau"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("Each measurement needs a numeric test start (days) and stagnation (days).")
        if not (0 <= a <= 365 and 0 < b <= 30):
            raise ValueError("Test start must be 0-365 days and stagnation 0-30 days.")
        v = o.get("value")
        v = None if v in (None, "", "ND", "nd") else float(v)
        dl = float(o.get("dl") or FIELD_DL_UGL)
        if v is not None and (not math.isfinite(v) or v < 0):
            raise ValueError("Measured values must be non-negative numbers (blank or 'ND' for a non-detect).")
        if not (math.isfinite(dl) and dl > 0):
            raise ValueError("Detection limit must be positive.")
        obs.append((a, b, v, dl))
    if len(obs) > 40:
        raise ValueError("At most 40 measurements.")
    return obs


def field_analyze(observations=None, budget: int = 3, objective: str = "exceed", threshold: float = MCL_FED_UGL,
                  id_in: float | None = None, wall_cm: float | None = None, n_phys: int = 240, seed: int = 0) -> dict:
    t0 = time.perf_counter()
    id_in = float(id_in or FIELD_GEOMETRY["id_in"])
    wall_cm = float(wall_cm or FIELD_GEOMETRY["wall_cm"])
    if observations is None:
        observations = field_default_observations(id_in, wall_cm)
    obs = _parse_field_obs(observations)
    if not obs:
        raise ValueError("Enter at least one measurement.")
    if objective not in ("exceed", "qoi_var"):
        raise ValueError("objective must be 'exceed' or 'qoi_var'.")
    if not (0 <= int(budget) <= 10):
        raise ValueError("Budget must be between 0 and 10 tests.")
    budget = int(budget)
    threshold = float(threshold or 0)
    if objective == "exceed" and not threshold > 0:
        raise ValueError("Threshold must be positive.")
    extra = tuple(sorted({(round(a, 4), round(b, 4)) for a, b, _, _ in obs}))
    ens = _copy_ens(_field_ensemble(extra, round(id_in, 4), round(wall_cm, 4), n_phys, seed))
    specs = ens.specs

    def find(a, b):
        for j, s in enumerate(specs[:-1]):
            if abs(s.t_start - a) < 1e-3 and abs(s.tau - b) < 1e-3:
                return j
        raise ValueError("internal: observation spec missing")

    ol = [(find(a, b), v, dl) for a, b, v, dl in obs]
    prior_b = _bands(ens)
    diag = update(ens, ol, SIGMA)
    qj = len(specs) - 1
    w = ens.weights()
    qpred = ens.pred(qj)
    p_exc = float(w[qpred > threshold].sum()) if threshold > 0 else None
    now = float(max(a + b for a, b, _, _ in obs))
    obs_j = {j for j, _, _ in ol}
    cand = [s for j, s in enumerate(specs[:-1]) if j not in obs_j and s.t_start >= now - 1e-9]
    cidx = [specs.index(s) for s in cand]
    des = Designer(ens, qj, SIGMA, FIELD_DL_UGL, n_particles=1000, n_futures=200, seed=seed, objective=objective,
                   threshold=threshold if objective == "exceed" else None)
    plan_out, candidates, strategies = [], [], []
    if cand and budget > 0:
        plan = des.greedy(cand, cidx, budget, now=now)
        chosen = {(s.test.t_start, s.test.tau) for s in plan.steps}
        for s, j in zip(cand, cidx):
            candidates.append(dict(t_start=s.t_start, tau=s.tau, reduction=_r(plan.candidate_scores.get(j)),
                                   eig_bits=_r(plan.candidate_eig_bits.get(j)), pred_median=_r(np.median(des.F[:, j])),
                                   chosen=(s.t_start, s.tau) in chosen))
        for k, st in enumerate(plan.steps):
            plan_out.append(dict(rank=k + 1, t_start=st.test.t_start, tau=st.test.tau, reduction=_r(st.reduction),
                                 expected_objective_after=_r(st.expected_objective), eig_bits=_r(st.eig_bits),
                                 why=_explain_field(st, k, des)))
        horizon = max(c.t_sample for c in cand)
        sel = {
            "optimizer": [cand.index(s.test) for s in plan.steps],
            "conventional": D_.baseline_conventional(cand, budget, now, tau=3.0),
            "uniform": D_.baseline_uniform(cand, budget, now, horizon, tau=3.0),
            "max_variance": D_.baseline_max_variance(des, cand, cidx, budget, now),
            "max_conc": D_.baseline_max_concentration(des, cand, cidx, budget, now),
        }
        for key, name, desc in STRATEGIES:
            if key == "random":
                ev = float(np.mean([des.expected_objective([cidx[i] for i in D_.baseline_random(cand, budget, now, seed=s)])
                                    for s in range(20)]))
                picks = D_.baseline_random(cand, budget, now, seed=0)
            else:
                picks = sel[key]
                ev = des.expected_objective([cidx[i] for i in picks])
            strategies.append(dict(key=key, name=name, desc=desc, expected_objective=_r(ev),
                                   tests=[dict(t_start=cand[i].t_start, tau=cand[i].tau) for i in picks]))
    return dict(
        mode="field", kind="SIMULATED SITE (synthetic hidden truth; values are not real measurements)",
        units="ug/L", geometry=dict(id_in=id_in, wall_cm=wall_cm),
        specs=[dict(j=j, t_start=s.t_start, tau=s.tau) for j, s in enumerate(specs)],
        bands=_bands(ens), prior_bands=prior_b,
        observations=[dict(t_start=a, tau=b, value=v, dl=dl) for a, b, v, dl in obs],
        qoi=dict(t_start=FIELD_QOI.t_start, tau=FIELD_QOI.tau, label=FIELD_QOI.label,
                 quantiles=_qd(weighted_quantiles(qpred, w, QUANTS)),
                 prior_quantiles=_qd(weighted_quantiles(qpred, np.ones_like(w) / w.size, QUANTS)),
                 p_exceed=_r(p_exc), threshold=threshold),
        objective=objective, current_objective=_r(des.expected_objective([])), now=now,
        diagnostics=_diag(diag, ens, FIELD_DL_UGL),
        marginals=parameter_marginals(ens), marginal_hists=_marginal_hists(ens), histories=_histories(ens),
        truth_protocol=dict(note="Synthetic hidden truth (used only to simulate measurements)", **FIELD_TRUTH),
        candidates=candidates, plan=plan_out, budget=budget, strategies=strategies,
        thresholds=dict(federal_mcl=MCL_FED_UGL, california_mcl=MCL_CA_UGL),
        runtime_s=_r(time.perf_counter() - t0, 3),
    )


def _explain_field(st, k, des):
    t = st.test
    hrs = t.tau * 24
    dur = f"{hrs:.0f}-h" if hrs < 48 else f"{t.tau:.0f}-day"
    obj = ("whether the day-90 72-h first draw exceeds the threshold (modelled)" if des.objective == "exceed"
           else "the day-90 72-h first-draw forecast")
    s = (f"Flush on day {t.t_start:g}, hold a {dur} stagnation, collect the first draw. Expected information about "
         f"the history: {st.eig_bits:.2f} bits; expected uncertainty reduction about {obj}: {st.reduction:.3g}.")
    if k > 0:
        s += " Chosen given the earlier tests in this plan."
    return s


def field_reveal(t_start: float, tau: float, id_in=None, wall_cm=None) -> dict:
    id_in = float(id_in or FIELD_GEOMETRY["id_in"])
    wall_cm = float(wall_cm or FIELD_GEOMETRY["wall_cm"])
    if not (0 <= t_start <= 365 and 0 < tau <= 30):
        raise ValueError("Invalid test.")
    v = field_truth_value(t_start, tau, id_in, wall_cm)
    return dict(t_start=t_start, tau=tau, value=_r(v, 3) if v >= FIELD_DL_UGL else None, dl=FIELD_DL_UGL,
                source="simulated", note="SIMULATED from the synthetic hidden truth with log-normal noise.")


def field_scenario_frames(D_cm2_s, K, C_exp, T_exp_days, tests, id_in=None, wall_cm=None) -> dict:
    """Exposure (held) -> first flush -> normal flowing service, with stagnation tests at the given times."""
    id_in = float(id_in or FIELD_GEOMETRY["id_in"])
    wall_cm = float(wall_cm or FIELD_GEOMETRY["wall_cm"])
    ops = [dict(op="expose", C=C_exp, days=T_exp_days, label="Contaminated water held in pipe"),
           dict(op="flush", label="First flush (wall inventory retained)")]
    t = 0.0
    for a, b in sorted((float(x["t_start"]), float(x["tau"])) for x in tests):
        if a < t - 1e-9:
            continue
        if a > t:
            ops.append(dict(op="flow", days=a - t, label="Normal service (flowing)"))
        ops.append(dict(op="flush", label=f"Test flush, day {a:g}"))
        ops.append(dict(op="stagnate", days=b, label=f"Stagnation test ({b * 24:.0f} h)", sample=True))
        t = a + b
    out = simulate_frames(id_in, wall_cm, D_cm2_s, K, ops)
    out["t_offset"] = -T_exp_days
    return out


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
LIMITATIONS = [
    "Research prototype and decision-support tool. It does NOT certify water as safe, does not recommend lifting "
    "advisories, and does not replace required regulatory sampling.",
    "Scope: benzene only, polyethylene (HDPE/PEX) pipe walls only. Benzene does not represent all wildfire contaminants.",
    "Physics: Haupert et al. (2023) stagnant-pipe diffusion/partitioning model. Not validated for flowing networks, "
    "fittings, damaged or heat-deformed pipe, temperature variation, or field conditions.",
    "Pipe geometry (wall thickness, PEX inner diameter) is inferred, not measured. Detection limits are assumptions.",
    "A non-detect is not proof of absence; it is treated as a censored observation.",
    "Predictions are model outputs (simulated), not measurements. The history is generally not identifiable; "
    "several histories fit the same data.",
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
        L.append(f"## Pipe\n\n{c['label']} (EPA {state['sheet']}, Table 1 row {c['row']}); inner diameter {c['id_in']} in; "
                 f"wall {c['wall_cm']} cm (inferred).")
        L.append("\n## Measurements used (EPA, measured; converted to mg/L with Table 1 C0)\n")
        L.append("| day | measured (mg/L) |\n|---|---|")
        for p in state["points"]:
            if p["role"] == "observed":
                L.append(f"| {p['day']} | {p['value']} |")
    else:
        g = state["geometry"]
        L.append(f"## Pipe\n\nService line inner diameter {g['id_in']} in, wall {g['wall_cm']} cm (assumed).")
        L.append("\n## Measurements used (SIMULATED unless entered by the user)\n")
        L.append("| test start (day) | stagnation (h) | value (ug/L) | DL |\n|---|---|---|---|")
        for o in state["observations"]:
            v = o["value"] if o["value"] is not None else f"ND (<{o['dl']})"
            L.append(f"| {o['t_start']:g} | {o['tau'] * 24:.0f} | {v} | {o['dl']} |")
    d = state["diagnostics"]
    L += ["\n## Inference\n",
          f"- Scenarios evaluated: {d['n_scenarios']}; effective scenarios retained: {d['ess']}.",
          f"- Error model: log-normal, sigma = {d['sigma']}; non-detects censored at DL = {d['dl']} {u}.",
          f"- Best chi-square {d['best_chi2']} vs 99.9% threshold {d['chi2_threshold']}: "
          f"{'MODEL MISMATCH - do not rely on predictions' if d['mismatch'] else 'no mismatch detected'}."]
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
        L.append(f"\nModelled probability of exceeding {q['threshold']} {u}: {q['p_exceed']:.2f} "
                 f"(a model output, not a compliance determination).")
    L.append("\n## Recommended supplemental measurements\n")
    if not state.get("plan"):
        L.append("No feasible candidates within the budget.")
    for s in state.get("plan", []):
        if state.get("mode") == "epa":
            L.append(f"{s['rank']}. **Analyse the day-{s['day']} extraction.** {s['why']}")
        else:
            L.append(f"{s['rank']}. **Day {s['t_start']:g}: flush, {s['tau'] * 24:.0f}-h stagnation, first draw.** {s['why']}")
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
    L += [f"- {x}" for x in LIMITATIONS]
    L.append("\n## References\n")
    L += [f"- {x}" for x in REFERENCES]
    return "\n".join(L) + "\n"
