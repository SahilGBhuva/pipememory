"""Controlled computational benchmark: sampling optimizer vs baseline strategies.

Every hidden-truth contamination history is drawn INDEPENDENTLY of the
inference ensemble (continuous values, never on the inference grid) and its
observations are simulated with a SEPARATE solver (expm, 40 cells; inference
uses 30 cells and eigen-propagation) through the exact chain of tests the
strategy chose: each test flushes the pipe, which changes all later values.

Regimes
  in_prior     : truth parameters inside the inference prior, same physics,
                 noise sigma_true = sigma_assumed.
  mismatch     : truth simulated with different physics than the inference
                 model assumes (thicker 0.5 cm wall, sealed outer wall, batch
                 instead of held exposure, FLOWING use between tests instead
                 of stagnation) and sigma_true = 2 x sigma_assumed.
  out_of_prior : one parameter outside the prior (D up to 2x above, exposure
                 duration 60-180 d, or exposure concentration 1e5-3e5).

Identical conditions for every strategy: one initial 72-h stagnation test at
t=0 (same noisy value), the same candidate set, budget, feasibility rules,
common random numbers for lab noise per (truth, test), the same detection
limit (censoring) and the same evaluation targets.

Labelled assumptions: DL = 0.5 ug/L (no source states a reporting limit),
threshold 5 ug/L (federal MCL), lab turnaround 5 days (adaptive variant conditions only on returned results)
(3-14 d cited), sigma_assumed = 0.15 (Fig1 measured-vs-model log SD 0.142).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from src.inference.ensemble import (PRED_FLOOR, Prior, StagnationTest, build_ensemble, update,
                                    weighted_quantiles)
from src.optimization.design import (EPA_DURATIONS, Designer, baseline_conventional, baseline_epa_durations,
                                     baseline_late, baseline_max_concentration, baseline_max_variance,
                                     baseline_random, baseline_uniform, baseline_weekly)
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day

SIGMA = 0.15
DL = 0.5
THRESHOLD = 5.0
FLAG_P = 0.10  # flag a line for follow-up if P(exceed) >= 10%
TURNAROUND = 5.0
QOI_FLOOR = min(DL, THRESHOLD) / 10.0
WINDOW = (3.0, 48.0)  # candidate tests start >= 3 d and finish <= 48 d
QOI = StagnationTest(57.0, 3.0, "QoI: 72-h stagnation, day 57-60")
EVALS = [StagnationTest(51.0, 1.0, "eval: 24-h, day 51"), QOI]
INITIAL = StagnationTest(0.0, 3.0, "initial 72-h test")
# Measured 3/4" HDPE (source A) from Haupert et al. 2023 SI Table S1: r_a = 1.028 cm, wall = 0.308 cm
GEOM_ASSUMED = PipeGeometry(1.028, 0.308)
GEOM_NOTE = '3/4" HDPE, inner radius 1.028 cm, wall 0.308 cm (measured, Haupert et al. 2023 SI Table S1).'
REGIMES = ("in_prior", "mismatch", "out_of_prior")
OPTIMIZERS = ["optimizer", "optimizer_adaptive", "optimizer_exceed", "optimizer_eig", "optimizer_history"]
BASELINES = ["conventional", "weekly_72h", "uniform", "late_72h", "epa_durations", "random", "max_variance",
             "max_concentration"]
STRATEGIES = OPTIMIZERS + BASELINES


def candidate_tests(window_end: float = WINDOW[1]) -> list[StagnationTest]:
    """Feasible tests: start every 3 days from day 3; 8/24/48/72-h stagnation (EPA 2021); finish by window_end."""
    out = []
    for t in np.arange(WINDOW[0], window_end, 3.0):
        for tau in EPA_DURATIONS:
            if t + tau <= window_end:
                out.append(StagnationTest(float(t), tau))
    return out


@dataclass
class Truth:
    D_cm2_s: float
    K: float
    T_exp: float
    C_exp: float
    geometry: PipeGeometry
    outer_bc: str
    exposure_mode: str
    sigma: float
    regime: str
    between: str = "stagnant"  # "stagnant" | "flow"


def draw_truth(rng: np.random.Generator, regime: str, prior: Prior) -> Truth:
    lu = lambda lo, hi: float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
    D = lu(*prior.D_cm2_s)
    K = float(rng.uniform(*prior.K))
    T = lu(*prior.T_exp_days)
    C = lu(30.0, 3.0e4)  # realistic field range (reported maxima 271 - 40,000 ug/L)
    geom, bc, mode, sig, between = GEOM_ASSUMED, "sink", "held", SIGMA, "stagnant"
    if regime == "mismatch":
        geom = PipeGeometry(GEOM_ASSUMED.inner_radius_cm, 0.5)
        bc, mode, sig, between = "noflux", "batch", 2 * SIGMA, "flow"
    elif regime == "out_of_prior":
        which = rng.integers(3)
        if which == 0:
            D = lu(prior.D_cm2_s[1], 2 * prior.D_cm2_s[1])
        elif which == 1:
            T = lu(prior.T_exp_days[1], 3 * prior.T_exp_days[1])
        else:
            C = lu(prior.C_exp[1], 3 * prior.C_exp[1])
    elif regime != "in_prior":
        raise ValueError(f"Unknown regime {regime!r}")
    return Truth(D, K, T, C, geom, bc, mode, sig, regime, between)


def truth_chain(tr: Truth, tests) -> dict:
    """Exact chained simulation; each test = flush + stagnate + first draw (sample does not change state)."""
    m = WallModel(tr.geometry, cm2s_to_cm2day(tr.D_cm2_s), tr.K, n_cells=40, grid_stretch=1.5,
                  outer_bc=tr.outer_bc)
    s = PipeState(m)
    if tr.exposure_mode == "held":
        s.expose(tr.C_exp, tr.T_exp)
    else:
        s.expose_batch(tr.C_exp, tr.T_exp)
    s.flush()
    out, t = {}, 0.0
    for x in sorted(tests, key=lambda z: z.t_start):
        if x.t_start < t - 1e-9:
            raise ValueError("Overlapping tests in truth chain.")
        if x.t_start > t:
            if tr.between == "flow":
                s.expose(0.0, x.t_start - t)  # flowing clean water (mismatch regime)
            else:
                s.stagnate(x.t_start - t)
        s.flush()
        s.stagnate(x.tau)
        out[x] = s.Cw
        t = x.t_sample
    return out


def _posterior_metrics(ens, executed, truth_vals: dict) -> dict:
    w = ens.weights()
    P = ens.predict(list(executed) + EVALS)
    # errors are measured above a decision-irrelevant floor, min(DL, threshold)/10 = 0.05 ug/L (same as the designer)
    lg = lambda x: np.log(max(x, QOI_FLOOR))
    errs = []
    for k, et in enumerate(EVALS):
        med = weighted_quantiles(P[:, :, len(executed) + k], w, [0.5])[0]
        errs.append(lg(med) - lg(truth_vals[et]))
    p = P[:, :, -1]
    q5, q50, q95 = weighted_quantiles(p, w, (0.05, 0.5, 0.95))
    tq = truth_vals[QOI]
    pex = float(w[p > THRESHOLD].sum())
    texc = bool(tq > THRESHOLD)
    wp, wc = w.sum(axis=1), w.sum(axis=0)
    mT = float(wp @ np.log(ens.phys[:, 2]))
    mC = float(wc @ np.log(ens.conc))
    sdT = float(np.sqrt(max(wp @ np.log(ens.phys[:, 2]) ** 2 - mT ** 2, 0)))
    sdC = float(np.sqrt(max(wc @ np.log(ens.conc) ** 2 - mC ** 2, 0)))
    hist = dict(post_mean_log_T=mT, post_mean_log_C=mC, post_sd_log_T=sdT, post_sd_log_C=sdC)
    return hist | dict(
        abs_err_log_qoi=float(abs(lg(q50) - lg(tq))), covered90=bool(q5 <= tq <= q95),
        width90_log=float(lg(q95) - lg(q5)), p_exceed=pex, truth_exceed=texc,
        flagged=bool(pex >= FLAG_P), missed=bool(texc and pex < FLAG_P),
        false_alarm=bool((not texc) and pex >= FLAG_P), brier=float((pex - float(texc)) ** 2),
        rms_log_eval=float(np.sqrt(np.mean(np.square(errs)))), qoi_truth=float(tq), qoi_median=float(q50),
    )


def run_truth(args) -> list[dict]:
    """Run every strategy for one hidden truth across budgets. Returns metric rows."""
    k, regime, budgets, seed, n_phys, n_conc, n_particles, n_futures = args[:8]
    window_end = args[8] if len(args) > 8 else WINDOW[1]
    rng = np.random.default_rng([seed, k, REGIMES.index(regime)])
    prior = Prior()
    tr = draw_truth(rng, regime, prior)
    cands = candidate_tests(window_end)
    ens = build_ensemble(GEOM_ASSUMED, prior, n_phys=n_phys, n_conc=n_conc, seed=seed)
    noise_rng = np.random.default_rng([seed, k, 99])
    noise = {t: float(noise_rng.standard_normal()) for t in [INITIAL] + candidate_tests(WINDOW[1]) + EVALS}  # common random numbers

    def observe(true_c: float, t: StagnationTest):
        y = true_c * np.exp(tr.sigma * noise[t])
        return None if y < DL else float(y)

    def run_obs(tests):
        chain = truth_chain(tr, [INITIAL] + list(tests) + EVALS)
        obs = [(t, observe(chain[t], t), DL) for t in [INITIAL] + list(tests)]
        return obs, chain

    def finish(tests, strategy: str, budget: int, sel_time: float):
        obs, chain = run_obs(tests)
        diag = update(ens, obs, SIGMA)
        row = dict(truth=k, regime=regime, window_end=window_end, budget=budget, strategy=strategy, n_tests=len(tests),
                   n_censored=sum(o[1] is None for o in obs), select_time_s=sel_time,
                   t_last_sample=max([t.t_sample for t in tests], default=INITIAL.t_sample),
                   mismatch_flag=diag.mismatch, ess=diag.ess,
                   tests=";".join(f"{t.t_start:g}+{t.tau:g}" for t in sorted(tests, key=lambda z: z.t_start)),
                   D=tr.D_cm2_s, K=tr.K, T_exp=tr.T_exp, C_exp=tr.C_exp)
        row.update(_posterior_metrics(ens, [INITIAL] + list(tests), chain))
        # exposure-history recovery (meaningful only when the truth lies inside the prior)
        row["abs_err_log_T"] = abs(row["post_mean_log_T"] - np.log(tr.T_exp))
        row["abs_err_log_C"] = abs(row["post_mean_log_C"] - np.log(tr.C_exp))
        return row

    rows = [finish([], "initial_only", 0, 0.0)]
    obs0, _ = run_obs([])
    for B in budgets:
        update(ens, obs0, SIGMA)
        t0 = time.perf_counter()
        des = Designer(ens, QOI, SIGMA, DL, n_particles=n_particles, n_futures=n_futures, seed=seed + k)
        plan = des.greedy(cands, budget=B, now=WINDOW[0])
        t_opt = time.perf_counter() - t0
        times = {"optimizer": t_opt}
        alt = {}
        for name, objective in (("optimizer_exceed", "exceed"), ("optimizer_eig", "eig"),
                                ("optimizer_history", "history_var")):
            t0 = time.perf_counter()
            d_alt = Designer(ens, QOI, SIGMA, DL, n_particles=n_particles, n_futures=n_futures, seed=seed + k,
                             objective=objective, threshold=THRESHOLD if objective == "exceed" else None)
            alt[name] = d_alt.greedy(cands, budget=B, now=WINDOW[0]).tests
            times[name] = time.perf_counter() - t0
        past = [INITIAL]
        picks = {
            "optimizer": plan.tests,
            **alt,
            "conventional": baseline_conventional(cands, B, WINDOW[0], past=past),
            "weekly_72h": baseline_weekly(cands, B, WINDOW[0], past=past),
            "uniform": baseline_uniform(cands, B, WINDOW[0], window_end, past=past),
            "late_72h": baseline_late(cands, B, WINDOW[0], window_end, past=past),
            "epa_durations": baseline_epa_durations(cands, B, WINDOW[0], window_end, past=past),
            "random": baseline_random(cands, B, WINDOW[0], seed=seed + 1000 * k + B, past=past),
            "max_variance": baseline_max_variance(des, cands, B, WINDOW[0], past=past),
            "max_concentration": baseline_max_concentration(des, cands, B, WINDOW[0], past=past),
        }
        for name, tests in picks.items():
            rows.append(finish(tests, name, B, times.get(name, 0.0)))
        # adaptive (receding horizon): plan the remaining budget, commit only the earliest test,
        # advance the clock to its draw; condition only on results already back from the lab.
        t0 = time.perf_counter()
        chosen, now = [], WINDOW[0]
        while len(chosen) < B:
            obs_all, _ = run_obs(chosen)
            returned = [o for o in obs_all if o[0].t_sample + TURNAROUND <= now + 1e-9]
            update(ens, returned, SIGMA, executed=[INITIAL] + chosen)
            d = Designer(ens, QOI, SIGMA, DL, n_particles=n_particles, n_futures=n_futures, seed=seed + k,
                         past=[INITIAL] + chosen)
            pl = d.greedy(cands, budget=B - len(chosen), now=now)
            if not pl.steps:
                break
            nxt = min(pl.tests, key=lambda z: z.t_start)
            chosen.append(nxt)
            now = nxt.t_sample
        rows.append(finish(chosen, "optimizer_adaptive", B, time.perf_counter() - t0))
    return rows
