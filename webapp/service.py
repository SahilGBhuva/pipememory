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
import time
from copy import copy
from functools import lru_cache
from pathlib import Path

import csv

import numpy as np

from src.inference.ensemble import (SOAK, Prior, StagnationTest, build_ensemble, check_schedule, lab_chain_tests,
                                    parameter_marginals, update, weighted_quantiles)
from src.optimization import design as D_
from src.optimization.design import Designer
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day

REPO = Path(__file__).resolve().parents[1]
FIG2_CSV = REPO / "data" / "processed" / "epa_fig2_long.csv"
RESULTS = REPO / "results"

SIGMA = 0.15  # log-residual SD; the engine floors it at 0.142 (Fig1 measured-vs-model scatter)
LAB_DL_MGL = 0.24  # ASSUMPTION: paper's metal-control extracts were < 0.24 mg/L
FIELD_DL_UGL = 0.5  # ASSUMPTION: no source states an EPA 524.2 reporting limit for these events
MCL_FED_UGL = 5.0
MCL_CA_UGL = 1.0
N_CELLS = 30
QUANTS = (0.05, 0.25, 0.5, 0.75, 0.95)
QKEYS = ["q05", "q25", "q50", "q75", "q95"]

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


def _diag(diag, ens, dl):
    return dict(n_obs=diag.n_obs, ess=_r(diag.ess), ess_grid=_r(diag.ess_grid), n_scenarios=ens.n_scenarios,
                n_phys=ens.n_phys, best_chi2=_r(diag.best_chi2), chi2_threshold=_r(diag.chi2_threshold),
                mismatch=diag.mismatch, warnings=list(diag.warnings), sigma=_r(diag.sigma_used), dl=dl)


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
                reveal_target: bool = False) -> dict:
    """Deterministic (fixed seeds), so results are memoised by arguments; a deep copy is returned."""
    od = None if observed_days is None else tuple(sorted(set(int(d) for d in observed_days)))
    return json.loads(_epa_analyze_cached(sheet, od, int(budget), n_phys, seed, bool(reveal_target)))


@lru_cache(maxsize=256)
def _epa_analyze_cached(sheet, observed_days, budget, n_phys, seed, reveal_target) -> str:
    return json.dumps(_epa_analyze(sheet, observed_days, budget, n_phys, seed, reveal_target))


def _epa_analyze(sheet: str = "Fig2a", observed_days=None, budget: int = 3, n_phys: int = 300, seed: int = 0,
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
    case, days, specs, tests, ens, meas, diag = _epa_setup(sheet, observed_days, n_phys, seed)
    U = ens.unit_predict(specs)  # (P, J) whole fixed schedule
    P = U[:, None, :] * ens.conc[None, :, None]
    w = ens.weights()
    qj = days.index(EPA_QOI_DAY)
    query = specs[qj]

    cand = [specs[days.index(d)] for d in days if d not in observed_days and d not in (0, EPA_QOI_DAY)]
    des = Designer(ens, query, SIGMA, LAB_DL_MGL, n_particles=1000, n_futures=150, seed=seed, fixed_schedule=tests)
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
    return dict(
        mode="epa", evidence="EXP", kind="RETROSPECTIVE LAB DATA (EPA, public domain)", sheet=sheet,
        case=_case_public(case), units="mg/L", days=days, observed_days=observed_days, points=points,
        bands=_bands_from(P, w), prior_bands=_bands_from(P, _uniform(ens)),
        qoi=dict(day=EPA_QOI_DAY, label="Day-27 extraction after a 3-day stagnation (held-out forecast target)",
                 quantiles=_qd(weighted_quantiles(P[:, :, qj], w, QUANTS)),
                 prior_quantiles=_qd(weighted_quantiles(P[:, :, qj], _uniform(ens), QUANTS)),
                 measured=_r(meas[qj]) if reveal_target else None),
        diagnostics=_diag(diag, ens, LAB_DL_MGL),
        marginals=parameter_marginals(ens), marginal_hists=_marginal_hists(ens),
        truth_protocol=dict(C0_mgL_fitted=case["C0"], soak_days=case["soak_days"], D_cm2_s=case["D"], K=case["K"],
                            note="Table 1 values (C0 and D were fitted by the paper); shown only for comparison."),
        histories=_histories(ens, U),
        candidates=candidates, plan=plan_out, plan_meta=plan_meta, budget=budget, strategies=strategies,
        holdout_eval=_holdout_eval(P, w, days, meas, observed_days),
        runtime_s=_r(time.perf_counter() - t0, 3),
    )


def _case_public(case):
    return {k: (_rl(v) if isinstance(v, np.ndarray) else v) for k, v in case.items()}


def _explain_lab(day, tau, k, step, corr):
    s = (f"The day-{day} extraction follows a {tau:g}-day stagnation. Across the plausible histories its "
         f"log-concentration correlates {corr:+.2f} with the day-27 forecast, and it is expected to carry "
         f"{step.eig_bits:.2f} bits about which history is true. ")
    s += ("It gives the largest expected reduction in forecast variance of any single analysis."
          if k == 0 else "Given the earlier picks, it adds the most remaining expected information.")
    return s


def _holdout_eval(P, w, days, meas, observed_days):
    rows = []
    for i, d in enumerate(days):
        if d in observed_days:
            continue
        q = weighted_quantiles(P[:, :, i], w, (0.05, 0.5, 0.95))
        rows.append(dict(day=d, measured=_r(meas[i]), median=_r(q[1]), lo90=_r(q[0]), hi90=_r(q[2]),
                         log_err=_r(math.log(q[1] / meas[i])), covered=bool(q[0] <= meas[i] <= q[2])))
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
    check_schedule([StagnationTest(a, b) for a, b, _, _ in obs])
    if any(a + b > FIELD_QOI.t_start for a, b, _, _ in obs):
        raise ValueError(f"Tests must finish by day {FIELD_QOI.t_start:g}, when the forecast target test starts.")
    return obs


def field_analyze(observations=None, budget: int = 3, objective: str = "qoi_var", threshold: float = MCL_FED_UGL,
                  geometry: str | None = None, n_phys: int = 300, seed: int = 0) -> dict:
    t0 = time.perf_counter()
    geom = geometry or FIELD_GEOMETRY
    if geom not in GEOMETRY_PRESETS:
        raise ValueError(f"Unknown pipe geometry {geom!r}.")
    if observations is None:
        observations = field_default_observations(geom)
    obs = _parse_field_obs(observations)
    if not obs:
        raise ValueError("Enter at least one measurement.")
    if objective not in D_.OBJECTIVES:
        raise ValueError(f"objective must be one of {D_.OBJECTIVES}.")
    if not (0 <= int(budget) <= 10):
        raise ValueError("Budget must be between 0 and 10 tests.")
    budget = int(budget)
    threshold = float(threshold or 0)
    if objective == "exceed" and not threshold > 0:
        raise ValueError("Threshold must be positive.")
    ens = _copy_ens(_field_ensemble(geom, n_phys, seed))
    tests_obs = [StagnationTest(a, b) for a, b, _, _ in obs]
    # Every flush must be in the schedule (executed); only sampled tests carry data.
    # Omitting unsampled flushes biases the history and can hide model mismatch.
    sampled = [o.get("sampled", True) is not False for o in observations]
    if not any(sampled):
        raise ValueError("At least one test must have been sampled (a value or a non-detect).")
    diag = update(ens, [(t, v, dl) for t, (_, _, v, dl), s in zip(tests_obs, obs, sampled) if s], SIGMA,
                  executed=tests_obs)
    w = ens.weights()
    executed = check_schedule(tests_obs)
    now = max(t.t_sample for t in executed)
    # display: forecast of a single 72-h test starting at s (after the executed schedule), and the QoI
    disp = [StagnationTest(float(s), 3.0) for s in sorted({math.ceil(now)} | set(range(int(math.ceil(now)), 55, 3)))
            if s >= now and s + 3 <= FIELD_QOI.t_start]
    Uq = ens.unit_predict(executed + [FIELD_QOI])[:, -1]
    Pq = Uq[:, None] * ens.conc[None, :]
    Udisp = np.column_stack([ens.unit_predict(executed + [d])[:, -1] for d in disp]) if disp else np.zeros((ens.n_phys, 0))
    Pd = Udisp[:, None, :] * ens.conc[None, :, None]
    Uobs = ens.unit_predict(executed)
    p_exc = float(w[Pq > threshold].sum()) if threshold > 0 else None

    cand = [StagnationTest(float(a), float(b)) for a in FIELD_STARTS for b in FIELD_TAUS
            if a >= now - 1e-9 and a + b <= FIELD_WINDOW_END + 1e-9]
    des = Designer(ens, FIELD_QOI, SIGMA, FIELD_DL_UGL, n_particles=1000, n_futures=150, seed=seed,
                   objective=objective, threshold=threshold if objective == "exceed" else None)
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
                                 why=_explain_field(st, k, objective, threshold)))
        horizon = FIELD_WINDOW_END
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
    return dict(
        mode="field", evidence="SIM", kind="SIMULATED SITE (synthetic hidden truth; values are not real measurements)",
        units="ug/L", geometry=dict(name=geom, inner_radius_cm=GEOMETRY_PRESETS[geom][0], wall_cm=GEOMETRY_PRESETS[geom][1]),
        display=[dict(t_start=d.t_start, tau=d.tau) for d in disp],
        bands=_bands_from(Pd, w), prior_bands=_bands_from(Pd, _uniform(ens)),
        observations=[dict(t_start=a, tau=b, value=v, dl=dl, sampled=sm) for (a, b, v, dl), sm in zip(obs, sampled)],
        obs_fit=_bands_from(Uobs[:, None, :] * ens.conc[None, :, None], w),
        qoi=dict(t_start=FIELD_QOI.t_start, tau=FIELD_QOI.tau, label=FIELD_QOI.label,
                 quantiles=_qd(weighted_quantiles(Pq, w, QUANTS)),
                 prior_quantiles=_qd(weighted_quantiles(Pq, _uniform(ens), QUANTS)),
                 p_exceed=_r(p_exc), threshold=threshold),
        objective=objective, current_objective=_r(des.expected_objective([])), now=now,
        diagnostics=_diag(diag, ens, FIELD_DL_UGL),
        marginals=parameter_marginals(ens), marginal_hists=_marginal_hists(ens),
        histories=_histories(ens, Uobs),
        candidates=candidates, plan=plan_out, plan_meta=plan_meta, budget=budget, strategies=strategies,
        thresholds=dict(federal_mcl=MCL_FED_UGL, california_mcl=MCL_CA_UGL),
        runtime_s=_r(time.perf_counter() - t0, 3),
    )


def _explain_field(st, k, objective, threshold):
    t = st.test
    hrs = t.tau * 24
    dur = f"{hrs:.0f}-h"
    target = {"exceed": f"whether the day-57 72-h first draw exceeds {threshold:g} ug/L (modelled)",
              "qoi_var": "the day-57 72-h first-draw forecast", "eig": "which history is true",
              "history_var": "the exposure concentration and duration"}[objective]
    s = (f"Flush on day {t.t_start:g}, hold a {dur} stagnation, collect the first draw. Expected information about "
         f"the history: {st.eig_bits:.2f} bits; expected uncertainty reduction about {target}: {st.reduction:.3g} "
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
    ra, wall = GEOMETRY_PRESETS[geom]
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
    else:
        g = state["geometry"]
        L.append(f"## Pipe\n\n{g['name']}: inner radius {g['inner_radius_cm']} cm, wall {g['wall_cm']} cm.")
        L.append("\n## Measurements used (SIMULATED unless entered by the user)\n")
        L.append("| test start (day) | stagnation (h) | value (ug/L) | DL |\n|---|---|---|---|")
        for o in state["observations"]:
            v = o["value"] if o["value"] is not None else f"ND (<{o['dl']})"
            L.append(f"| {o['t_start']:g} | {o['tau'] * 24:.0f} | {v} | {o['dl']} |")
    d = state["diagnostics"]
    L += ["\n## Inference\n",
          f"- Scenarios evaluated: {d['n_scenarios']}; effective physics scenarios retained: {d['ess']}.",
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
        pe = q['p_exceed']; pe_s = "< 0.001" if pe < 1e-3 else "> 0.999" if pe > 0.999 else f"{pe:.2g}"
        L.append(f"\nModelled probability of exceeding {q['threshold']} {u}, under this model: {pe_s} "
                 f"(a model output, not a compliance determination).")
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
    L += [f"- {x}" for x in LIMITATIONS]
    L.append("\n## References\n")
    L += [f"- {x}" for x in REFERENCES]
    return "\n".join(L) + "\n"
