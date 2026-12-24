"""Adversarial tests for the inference engine and the sampling designer.

Independent review of src/inference/ensemble.py and src/optimization/design.py,
ported to the exact schedule-aware engine (merged from main 7eff051). An earlier
version of these probes ran against the pre-rewrite API (commit ab873e7); the
pre-rewrite numbers are kept in results/adversarial_engine_findings.md.

Tests of correct behaviour pass normally. Tests that expose a real defect are
marked xfail(strict=True) with reason "FINDING: ...", so the suite stays green
while the defect stays recorded. When a defect is fixed, its strict xfail turns
red and should become a normal test.

Probes already covered by tests/test_inference_design.py (argument validation,
basic budget/feasibility, overlap rejection, censoring basics) are not duplicated.

Every number in the findings doc is printed here as a "MEASURE" line (`pytest -s`).
All hidden truths are SIMULATED (model-generated); nothing here is a measurement.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.inference.ensemble import (
    Prior, StagnationTest, build_ensemble, forecast, parameter_marginals, predictive_summary, update,
)
from src.optimization.design import Designer, baseline_max_concentration
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day

GEOM = PipeGeometry(1.028, 0.308)  # 3/4" HDPE A, measured (Haupert et al. 2023 SI Table S1)
SIGMA = 0.15
N_CELLS = 20

OBS = [StagnationTest(0, 3), StagnationTest(4, 3), StagnationTest(8, 3),
       StagnationTest(15, 3), StagnationTest(29, 3)]
QOI = StagnationTest(60, 3)       # 72-h stagnation test at day 60
NEXT_7D = StagnationTest(33, 7)   # next, longer stagnation test


def measure(msg: str):
    print(f"MEASURE {msg}")


# ----------------------------------------------------------------- helpers (port points)
def truth_chain(D, K, T, C, schedule, mode="held"):
    """Independent hidden-truth simulator (PipeState, not the ensemble's eigen-propagator):
    exposure, flush at t=0, then stagnant between test flushes. Returns {test: value}."""
    m = WallModel(GEOM, cm2s_to_cm2day(D), K, n_cells=N_CELLS, grid_stretch=1.5)
    s = PipeState(m)
    (s.expose if mode == "held" else s.expose_batch)(C, T)
    s.flush()
    t, out = 0.0, {}
    for x in sorted(schedule, key=lambda z: z.t_start):
        s.stagnate(x.t_start - t); s.flush(); s.stagnate(x.tau)
        out[x] = s.Cw
        t = x.t_sample
    return out


def truth_obs_and_qoi(D, K, T, C, obs_tests=OBS, query=QOI):
    y = truth_chain(D, K, T, C, list(obs_tests) + [query])
    return [y[t] for t in obs_tests], y[query]


def draw_truth(rng, prior: Prior, c_range=(100.0, 2.0e4)):
    return (float(np.exp(rng.uniform(*np.log(prior.D_cm2_s)))), float(rng.uniform(*prior.K)),
            float(np.exp(rng.uniform(*np.log(prior.T_exp_days)))), float(np.exp(rng.uniform(*np.log(c_range)))))


def noisy(values, tests, rng, sigma=SIGMA, dl=1e-3):
    return [(t, float(v * np.exp(sigma * rng.standard_normal())), dl) for t, v in zip(tests, values)]


def exact(values, tests, dl=0.5):
    return [(t, float(v), dl) for t, v in zip(tests, values)]


def interval(ens, query=QOI):
    q = predictive_summary(ens, query, qs=(0.05, 0.95))["quantiles"]
    return q[0.05], q[0.95]


def coverage_trials(ens, n_trials, sigma, seed, prior=None, c_range=(100.0, 2.0e4)):
    prior = prior or Prior()
    rng = np.random.default_rng(seed)
    hits, ess, widths = 0, [], []
    for _ in range(n_trials):
        yo, yq = truth_obs_and_qoi(*draw_truth(rng, prior, c_range))
        d = update(ens, noisy(yo, OBS, rng, sigma), sigma)
        lo, hi = interval(ens)
        hits += lo <= yq <= hi
        ess.append(d.ess)
        widths.append(np.log(hi / lo))
    return hits / n_trials, float(np.median(ess)), float(np.median(widths))


def ens_physics_ess(ens):
    wp = ens.weights().sum(axis=1)
    return float(1.0 / np.sum(wp ** 2))


@pytest.fixture(scope="module")
def ens80():
    return build_ensemble(GEOM, n_phys=80, n_conc=60, seed=1, n_cells=N_CELLS)


# ---------------------------------------------------------------------------
# 1. Hidden-truth recovery
# ---------------------------------------------------------------------------
def test_hidden_truth_qoi_coverage(ens80):
    cov, ess, width = coverage_trials(ens80, n_trials=20, sigma=SIGMA, seed=0)
    measure(f"probe1 coverage90={cov:.2f} (20 trials, n_phys=80, n_conc=60) median_ESS={ess:.1f} "
            f"median_log_width={width:.3f}")
    assert cov >= 0.7


# ---------------------------------------------------------------------------
# 2. Concentration-grid discretisation
# ---------------------------------------------------------------------------
def test_conc_grid_isolated_discretisation():
    """Physics pinned to the truth (point prior); only C_exp unknown."""
    D, K, T = 2e-9, 24.0, 20.0
    res = {}
    for n_conc in (60, 240):
        ens = build_ensemble(GEOM, Prior(D_cm2_s=(D, D), K=(K, K), T_exp_days=(T, T)), n_phys=2,
                             n_conc=n_conc, seed=0, n_cells=N_CELLS)
        yo1, yq1 = truth_obs_and_qoi(D, K, T, 1.0)
        rng = np.random.default_rng(3)
        hits, ess, err = 0, [], []
        for _ in range(400):
            C = float(np.exp(rng.uniform(np.log(100), np.log(2e4))))
            d = update(ens, noisy(C * np.array(yo1), OBS, rng), SIGMA)
            lo, hi = interval(ens)
            hits += lo <= C * yq1 <= hi
            ess.append(d.ess_grid / 2)  # grid ESS; two identical physics draws double it
            med = predictive_summary(ens, QOI, qs=(0.5,))["quantiles"][0.5]
            err.append(abs(np.log(med / (C * yq1))))
        res[n_conc] = (hits / 400, float(np.median(ess)))
        measure(f"probe2a n_conc={n_conc} spacing={np.log(1e4) / (n_conc - 1):.3f} coverage90={hits / 400:.3f} "
                f"median_ESS(per draw)={np.median(ess):.2f} median_|log median err|={np.median(err):.4f}")
    assert res[60][1] < 3.0                      # collapses onto ~1-2 levels ...
    assert res[60][0] >= 0.85 and res[240][0] >= 0.85  # ... but is not overconfident


def test_conc_grid_with_physics_spread_sigma015():
    out = {}
    for n_conc in (60, 240):
        ens = build_ensemble(GEOM, n_phys=60, n_conc=n_conc, seed=1, n_cells=N_CELLS)
        out[n_conc] = coverage_trials(ens, n_trials=100, sigma=SIGMA, seed=7)
        measure(f"probe2b sigma=0.15 n_phys=60 n_conc={n_conc} coverage90={out[n_conc][0]:.2f} "
                f"median_ESS={out[n_conc][1]:.1f} median_log_width={out[n_conc][2]:.3f}")
    assert abs(out[60][0] - out[240][0]) <= 0.08
    assert abs(out[60][2] - out[240][2]) <= 0.1 * out[240][2]


def test_precise_data_small_ensemble_undercoverage():
    ens = build_ensemble(GEOM, n_phys=60, n_conc=60, seed=1, n_cells=N_CELLS)
    cov, ess, _ = coverage_trials(ens, n_trials=200, sigma=0.05, seed=7)
    measure(f"probe2c sigma=0.05 n_phys=60 n_conc=60 coverage90={cov:.3f} (200 trials) median_ESS={ess:.2f}")
    assert cov >= 0.80


# ---------------------------------------------------------------------------
# 3. Non-detects
# ---------------------------------------------------------------------------
def test_high_dl_nondetects_do_not_claim_absence():
    ens = build_ensemble(GEOM, Prior(C_exp=(0.01, 1e5)), n_phys=60, n_conc=60, seed=1, n_cells=N_CELLS)
    res = {}
    for dl in (0.5, 50.0):
        d = update(ens, [(t, None, dl) for t in OBS], SIGMA)
        res[dl] = predictive_summary(ens, NEXT_7D, threshold=5.0)
        measure(f"probe3a prior C>=0.01 DL={dl} P(next 7d test > 5 ug/L)={res[dl]['p_exceed']:.4g} "
                f"q95={res[dl]['quantiles'][0.95]:.3g} n_warnings={len(d.warnings)}")
        assert any("non-detect" in w.lower() for w in d.warnings)  # fixed by the rewrite
    assert res[50.0]["p_exceed"] > 1e-3
    assert res[50.0]["p_exceed"] > res[0.5]["p_exceed"]
    assert res[50.0]["quantiles"][0.95] > 10 * res[0.5]["quantiles"][0.95]


def test_censoring_differs_from_dl_half_substitution(ens80):
    update(ens80, [(t, None, 50.0) for t in OBS], SIGMA)
    cens = predictive_summary(ens80, NEXT_7D, threshold=5.0)
    update(ens80, [(t, 25.0, 1e-6) for t in OBS], SIGMA)
    sub = predictive_summary(ens80, NEXT_7D, threshold=5.0)
    measure(f"probe3b DL=50 censored median={cens['quantiles'][0.5]:.3g} q95={cens['quantiles'][0.95]:.3g} "
            f"| DL/2 substitution median={sub['quantiles'][0.5]:.3g} q95={sub['quantiles'][0.95]:.3g}")
    spread = lambda s: s["quantiles"][0.95] / s["quantiles"][0.05]
    assert spread(cens) > 3 * spread(sub)


def test_all_nondetect_prior_sensitivity_measured():
    """Records how much P(exceed MCL) after all-non-detect data depends on the C_exp prior floor."""
    p = {}
    for lo in (0.01, 1.0, 10.0, 100.0):
        ens = build_ensemble(GEOM, Prior(C_exp=(lo, 1e5)), n_phys=60, n_conc=60, seed=1, n_cells=N_CELLS)
        d = update(ens, [(t, None, 50.0) for t in OBS], SIGMA)
        p[lo] = predictive_summary(ens, NEXT_7D, threshold=5.0)["p_exceed"]
        measure(f"probe3c DL=50 C_exp_lo={lo} P(next>5)={p[lo]:.4g} edge_mass={d.edge_mass:.3f} "
                f"nondetect_warning={any('non-detect' in w.lower() for w in d.warnings)}")
        assert any("non-detect" in w.lower() for w in d.warnings)
    measure(f"probe3c max/min P(exceed) across C_exp floors = {max(p.values()) / min(p.values()):.1f}")


def test_default_prior_handles_clean_pipe_nondetects(ens80):
    d = update(ens80, [(t, None, 0.5) for t in OBS], SIGMA)
    measure(f"probe3d default prior, 5 non-detects at DL=0.5: mismatch={d.mismatch} best_chi2={d.best_chi2:.1f} "
            f"thr={d.chi2_threshold:.1f} edge_mass={d.edge_mass:.3f} ESS={d.ess:.2f}")
    assert not d.mismatch


# ---------------------------------------------------------------------------
# 4. Inconsistent / out-of-prior observations
# ---------------------------------------------------------------------------
def _fit(ens, D=2e-9, K=24.0, T=20.0, C=2000.0, factors=None):
    yo, yq = truth_obs_and_qoi(D, K, T, C)
    if factors is not None:
        yo = [v * f for v, f in zip(yo, factors)]
    return update(ens, exact(yo, OBS), SIGMA), yq


def test_clean_data_no_mismatch(ens80):
    d, _ = _fit(ens80)
    measure(f"probe4 clean: mismatch={d.mismatch} best_chi2={d.best_chi2:.2f} ESS={d.ess:.1f}")
    assert not d.mismatch


def test_single_1000x_outlier_flags_mismatch(ens80):
    d, _ = _fit(ens80, factors=[1, 1, 1000, 1, 1])
    measure(f"probe4 1000x outlier: mismatch={d.mismatch} best_chi2={d.best_chi2:.1f}")
    assert d.mismatch


def test_single_point_outlier_flags_mismatch(ens80):
    d, _ = _fit(ens80, factors=[1, 1, 100, 1, 1])
    measure(f"probe4 single point outlier: mismatch={d.mismatch} best_chi2={d.best_chi2:.2f} "
            f"thr={d.chi2_threshold:.2f}")
    assert d.mismatch
    assert d.best_chi2 > d.chi2_threshold


def test_clean_control_does_not_flag_mismatch(ens80):
    d, _ = _fit(ens80)
    measure(f"probe4 clean control: mismatch={d.mismatch} best_chi2={d.best_chi2:.2f}")
    assert not d.mismatch


def test_wildly_inconsistent_series_flags_mismatch(ens80):
    d, _ = _fit(ens80, factors=[1, 5, 0.02, 50, 0.01])
    measure(f"probe4 zig-zag: mismatch={d.mismatch} best_chi2={d.best_chi2:.1f}")
    assert d.mismatch


def test_concentration_far_above_prior_flags(ens80):
    d, _ = _fit(ens80, C=1e7)
    measure(f"probe4 C=1e7: mismatch={d.mismatch} edge_mass={d.edge_mass:.3f}")
    assert d.mismatch and d.edge_mass > 0.2


@pytest.mark.xfail(strict=True, reason="LIMITATION (not a detector bug): D 10x below the prior is explained "
                   "by an in-prior faster-wall, lower-C history (best chi2 ~0.25, D posterior not at the edge). "
                   "The forecast QoI is still covered, but the C_exp history estimate is biased low: "
                   "history parameters are not identifiable from these data")
def test_D_outside_prior_is_flagged(ens80):
    d, yq = _fit(ens80, D=2e-11)
    mg = parameter_marginals(ens80)
    lo, hi = interval(ens80)
    measure(f"probe4 D=2e-11 (prior 2e-10..6e-9): mismatch={d.mismatch} best_chi2={d.best_chi2:.2f} "
            f"warnings={d.warnings} C_exp90={mg['C_exp'][0]:.0f}..{mg['C_exp'][2]:.0f} (truth 2000) "
            f"D90={mg['D_cm2_s'][0]:.2e}..{mg['D_cm2_s'][2]:.2e} QoI90={lo:.3g}..{hi:.3g} truth={yq:.3g}")
    assert any("outside" in w for w in d.warnings)


def test_T_exp_outside_prior_is_flagged(ens80):
    d, yq = _fit(ens80, T=2000.0)
    mg = parameter_marginals(ens80)
    w = ens80.weights().sum(axis=1)
    top = float(w[ens80.phys[:, 2] > 45.0].sum())
    lo, hi = interval(ens80)
    measure(f"probe4 T_exp=2000: mismatch={d.mismatch} best_chi2={d.best_chi2:.2f} "
            f"T90={mg['T_exp_days'][0]:.1f}..{mg['T_exp_days'][2]:.1f} mass(T>45d)={top:.3f} warnings={d.warnings} "
            f"QoI90={lo:.3g}..{hi:.3g} truth={yq:.3g}")
    assert any("outside" in w for w in d.warnings)


# ---------------------------------------------------------------------------
# 5. Numerical stability
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("value", [1e-30, 1e30, 1e300])
def test_extreme_values_tiny_sigma_finite_weights(ens80, value):
    d = update(ens80, [(OBS[0], value, 1e-40), (OBS[1], value, 1e-40)], 0.01)
    w = ens80.weights()
    assert np.all(np.isfinite(w)) and np.isclose(w.sum(), 1.0)
    assert np.isfinite(d.ess) and d.ess >= 1.0 and d.mismatch


def test_sigma_001_on_noise_free_data(ens80):
    yo, _ = truth_obs_and_qoi(2e-9, 24.0, 20.0, 2000.0)
    d = update(ens80, exact(yo, OBS), 0.01)
    measure(f"probe5 sigma=0.01 noise-free model data: ESS={d.ess:.3f} best_chi2={d.best_chi2:.1f} "
            f"mismatch={d.mismatch}")
    assert np.all(np.isfinite(ens80.weights()))


def test_tiny_stagnation_detected_value_is_finite(ens80):
    d = update(ens80, [(StagnationTest(0, 1e-9), 100.0, 0.5)], SIGMA)
    assert np.all(np.isfinite(ens80.weights())) and d.mismatch


# ---------------------------------------------------------------------------
# 6. Optimizer
# ---------------------------------------------------------------------------
INIT = [StagnationTest(0, 3), StagnationTest(4, 3)]
CANDS = [StagnationTest(t, tau) for t in (7, 10, 14, 21, 28, 35, 42) for tau in (1, 3, 7)]
UNINFORMATIVE = StagnationTest(50, 1e-9)  # ~0.1 ms stagnation: max predicted ~2.5e-4 << DL, always a non-detect
CANDS_U = CANDS + [UNINFORMATIVE]
NOW = 7.0


@pytest.fixture(scope="module")
def designer():
    ens = build_ensemble(GEOM, n_phys=80, n_conc=40, seed=2, n_cells=N_CELLS)
    y = truth_chain(2e-9, 24.0, 20.0, 2000.0, INIT)
    update(ens, exact([y[t] for t in INIT], INIT), SIGMA)
    return Designer(ens, QOI, SIGMA, 0.5, n_particles=600, n_futures=150, seed=0)


def test_not_max_concentration_strawman(designer):
    plan = designer.greedy(CANDS_U, budget=3, now=NOW)
    mc = baseline_max_concentration(designer, CANDS_U, 3, NOW, past=INIT)
    chosen = [(t.t_start, t.tau) for t in plan.tests]
    straw = [(t.t_start, t.tau) for t in mc]
    measure(f"probe6 greedy(3)={chosen} max-conc={straw} prior_obj={plan.prior_objective:.4f} "
            f"after={plan.steps[-1].expected_objective:.4f}")
    assert set(chosen) != set(straw)


def test_large_budget_plan_feasible_with_past(designer):
    plan = designer.greedy(CANDS_U, budget=len(CANDS_U), now=NOW)
    ts = sorted(plan.tests, key=lambda t: t.t_start)
    assert all(t.t_start >= NOW for t in ts)
    for a, b in zip(INIT + ts, (INIT + ts)[1:]):
        assert b.t_start >= a.t_sample - 1e-9, (a, b)


def test_greedy_never_buys_zero_value_tests(designer):
    plan = designer.greedy(CANDS_U, budget=len(CANDS_U), now=NOW)
    red = [(s.test.t_start, s.test.tau, round(s.reduction, 6), round(s.eig_bits, 4)) for s in plan.steps]
    tol = 1e-3 * plan.prior_objective
    zero = [r for r in red if r[2] <= tol]
    measure(f"probe6 budget={len(CANDS_U)}: {len(plan.steps)} steps, {len(zero)} with reduction<=1e-3*prior "
            f"({tol:.2e}): {zero}")
    assert not zero


def test_zero_information_flush_gets_no_credit(designer):
    """A test whose result is always a non-detect (EIG = 0) carries no information, but in the schedule-aware
    model its flush changes the physical QoI. Its expected reduction should be ~0."""
    z = StagnationTest(57, 1e-9)
    prior = designer.expected_objective([])
    red = prior - designer.expected_objective([z])
    best = max(prior - designer.expected_objective([c]) for c in CANDS if c.t_start >= NOW)
    measure(f"probe6 zero-information flush (57, 1e-9 d): EIG={designer.eig_bits(z):.3g} bits, "
            f"credited reduction={red:.4g} = {red / prior:.1%} of prior objective {prior:.4g}; "
            f"best real candidate reduction={best:.4g}")
    assert designer.eig_bits(z) < 1e-6
    assert abs(red) < 1e-3 * prior


def test_inverse_crime_expected_vs_realized():
    """Designer draws 'truth' from its own particles. Compare its expected E[Var log QoI] with the realised
    squared error against truths simulated off the particle set by the independent PipeState chain."""
    plan_tests = [StagnationTest(0, 3), StagnationTest(4, 3), StagnationTest(14, 3)]
    ens = build_ensemble(GEOM, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
    des = Designer(ens, QOI, SIGMA, 0.5, n_particles=1500, n_futures=400, seed=0, past=[])
    expected = des.expected_posterior_objective(plan_tests)  # raw E[Var] under the plan's own schedule
    prior, rng = Prior(), np.random.default_rng(5)
    se = []
    for _ in range(150):
        yo, yq = truth_obs_and_qoi(*draw_truth(rng, prior, c_range=prior.C_exp), obs_tests=plan_tests)
        update(ens, noisy(yo, plan_tests, rng, dl=0.5), SIGMA)
        fl = des.qoi_floor_log  # the designer's decision-irrelevant floor, min(DL, threshold)/10
        lq = np.maximum(np.log(np.maximum(forecast(ens, QOI), 1e-12)), fl)
        se.append(((ens.weights() * lq).sum() - max(np.log(max(yq, 1e-12)), fl)) ** 2)
    mse = float(np.mean(se))
    measure(f"probe6 inverse-crime: expected E[Var log QoI]={expected:.4f} realized MSE(log QoI, off-particle "
            f"truths, 150 trials)={mse:.4f} ratio={mse / expected:.2f}")
    assert mse < 1.5 * expected


# ---------------------------------------------------------------------------
# 7. Misleading confidence
# ---------------------------------------------------------------------------
def test_weights_track_chi_square(ens80):
    yo, _ = truth_obs_and_qoi(2e-9, 24.0, 20.0, 2000.0)
    d = update(ens80, exact(yo, OBS), SIGMA)
    P = ens80.predict(OBS)
    chi = (((np.log(np.array(yo))[None, None, :] - np.log(np.maximum(P, 1e-12))) / SIGMA) ** 2).sum(-1)
    within1 = int((chi - chi.min() < 1.0).sum())
    within4 = int((chi - chi.min() < 4.0).sum())
    measure(f"probe7 n_scenarios={ens80.n_scenarios} ESS={d.ess:.1f} ESS_phys={ens_physics_ess(ens80):.1f} "
            f"n(dchi2<1)={within1} n(dchi2<4)={within4}")
    assert d.ess >= 0.3 * within1


def test_ess_is_resolution_invariant():
    yo, _ = truth_obs_and_qoi(2e-9, 24.0, 20.0, 2000.0)
    out = {}
    for n_conc in (60, 240):
        ens = build_ensemble(GEOM, n_phys=60, n_conc=n_conc, seed=1, n_cells=N_CELLS)
        d = update(ens, exact(yo, OBS), SIGMA)
        out[n_conc] = (d.ess, interval(ens))
        measure(f"probe7 n_conc={n_conc} ESS={d.ess:.1f} ESS_phys={ens_physics_ess(ens):.1f} "
                f"QoI90={out[n_conc][1][0]:.4g}..{out[n_conc][1][1]:.4g} warnings={d.warnings}")
    (e60, (l60, h60)), (e240, (l240, h240)) = out[60], out[240]
    assert abs(np.log(h60 / l60) - np.log(h240 / l240)) < 0.1
    assert e240 / e60 < 1.5


# ---------------------------------------------------------------------------
# 8. Verification of the F2-F6 fixes (main fadb669) and regressions they introduce
# ---------------------------------------------------------------------------
from src.inference.ensemble import SIGMA_FLOOR  # noqa: E402
from src.optimization.design import _loglik_matrix, _objective, feasible  # noqa: E402

PLAN3 = [StagnationTest(0, 3), StagnationTest(4, 3), StagnationTest(14, 3)]


def _coverage_floor(sigma_true, sigma_floor, n_trials=200):
    ens = build_ensemble(GEOM, n_phys=60, n_conc=60, seed=1, n_cells=N_CELLS)
    rng = np.random.default_rng(7)
    hits, widths, warned, used = 0, [], 0, None
    for _ in range(n_trials):
        yo, yq = truth_obs_and_qoi(*draw_truth(rng, Prior()))
        d = update(ens, noisy(yo, OBS, rng, sigma_true), sigma_true, sigma_floor=sigma_floor)
        lo, hi = interval(ens)
        hits += lo <= yq <= hi
        widths.append(np.log(hi / lo))
        warned += any("raised" in w for w in d.warnings)
        used = d.sigma_used
    return hits / n_trials, float(np.median(widths)), warned, used


def test_f6_coverage_fix_comes_from_sigma_floor_only():
    """F6 'fix' = sigma floored 0.05 -> 0.142. With the floor disabled the ensemble is as over-confident
    as before; with it, coverage is restored at the price of ~2.8x wider intervals than the truth noise
    warrants (defensible for real data, where Fig1 scatter includes model error)."""
    cov_on, w_on, warned, used = _coverage_floor(0.05, SIGMA_FLOOR)
    cov_off, w_off, _, _ = _coverage_floor(0.05, 0.0)
    measure(f"verify-F6 truth noise 0.05, n_phys=60 n_conc=60: floor ON coverage90={cov_on:.3f} width={w_on:.3f} "
            f"sigma_used={used} warned={warned}/200 | floor OFF coverage90={cov_off:.3f} width={w_off:.3f}")
    assert cov_on >= 0.85 and warned == 200 and used == pytest.approx(SIGMA_FLOOR)
    assert cov_off < 0.8  # the ensemble itself did not get better


def test_designer_uses_same_sigma_as_update():
    """Was a strict xfail at 1d8e874 (ratio 1.85); fixed in 812160e (Designer floors sigma at 0.142)."""
    pr = Prior(C_exp=(10.0, 1e5))  # all futures detectable: isolates the sigma effect
    ens = build_ensemble(GEOM, pr, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
    des = Designer(ens, QOI, 0.05, 0.5, n_particles=1500, n_futures=400, seed=0, past=[])
    des_sigma = des.sigma
    expected = des.expected_posterior_objective(PLAN3)
    rng, se = np.random.default_rng(5), []
    for _ in range(150):
        yo, yq = truth_obs_and_qoi(*draw_truth(rng, pr, c_range=pr.C_exp), obs_tests=PLAN3)
        d = update(ens, noisy(yo, PLAN3, rng, sigma=0.05, dl=0.5), 0.05)
        lq = np.log(np.maximum(forecast(ens, QOI), 1e-12))
        se.append(((ens.weights() * lq).sum() - np.log(yq)) ** 2)
    realized = float(np.mean(se))
    measure(f"verify-sigma designer(sigma=0.05 -> {des_sigma}) expected={expected:.4f} realized MSE (update used sigma "
            f"{d.sigma_used})={realized:.4f} ratio={realized / expected:.2f}")
    assert des_sigma == pytest.approx(SIGMA_FLOOR)
    assert realized < 1.5 * expected


def test_inverse_crime_split_by_detectability():
    """Designer expectation vs realised clipped log-QoI error, split by whether any planned sample is detected."""
    ens = build_ensemble(GEOM, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
    des = Designer(ens, QOI, SIGMA, 0.5, n_particles=1500, n_futures=400, seed=0, past=[])
    raw, info = des.expected_posterior_objective(PLAN3), des.expected_objective(PLAN3)
    key = sorted(PLAN3, key=lambda t: (t.t_start, t.tau))
    F, q = des._forward(key)
    LL = np.zeros((des.truth.size, F.shape[0]))
    det = np.zeros(des.truth.size, bool)
    for k, t in enumerate(key):
        y = F[des.truth, k] * np.exp(des.sigma * des._noise(t))
        det |= y >= des.dl
        LL += _loglik_matrix(F[:, k], y, y < des.dl, des.dl, des.sigma)
    per = _objective(LL, q, "qoi_var", None)
    prior, rng = Prior(), np.random.default_rng(5)
    se, dets = [], []
    for _ in range(300):
        yo, yq = truth_obs_and_qoi(*draw_truth(rng, prior, c_range=prior.C_exp), obs_tests=PLAN3)
        ob = noisy(yo, PLAN3, rng, dl=0.5)
        update(ens, ob, SIGMA)
        fl = des.qoi_floor_log  # same decision-irrelevant floor as the designer objective
        lq = np.maximum(np.log(np.maximum(forecast(ens, QOI), 1e-12)), fl)
        se.append(((ens.weights() * lq).sum() - max(np.log(max(yq, 1e-12)), fl)) ** 2)
        dets.append(any(v >= 0.5 for _, v, _ in ob))
    se, dets = np.array(se), np.array(dets)
    measure(f"verify-invcrime raw={raw:.4f} info-only J={info:.4f} realized={se.mean():.4f} "
            f"ratio(raw)={se.mean() / raw:.2f} | designer P(detect)={det.mean():.2f} exp|det={per[det].mean():.4f} "
            f"exp|ND={per[~det].mean():.3f} share_of_obj_from_ND={per[~det].sum() / per.sum():.2f} | "
            f"truth P(detect)={dets.mean():.2f} real|det={se[dets].mean():.4f} "
            f"ratio|det={se[dets].mean() / per[det].mean():.2f} real|ND={se[~dets].mean():.3f}")
    assert se[dets].mean() < 1.3 * per[det].mean()
    assert 0.7 < se.mean() / raw < 1.4


def test_qoi_var_objective_not_dominated_by_subdetection_futures():
    """Was a strict xfail at 1d8e874 (95% of the objective from all-non-detect futures); 812160e clips log QoI at
    min(DL, threshold)/10. Measured on the designer's own per-future posterior objective."""
    ens = build_ensemble(GEOM, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
    des = Designer(ens, QOI, SIGMA, 0.5, n_particles=1500, n_futures=400, seed=0, past=[])
    key = sorted(PLAN3, key=lambda t: (t.t_start, t.tau))
    F, q = des._forward(key)
    LL = np.zeros((des.truth.size, F.shape[0]))
    det = np.zeros(des.truth.size, bool)
    for k, t in enumerate(key):
        y = F[des.truth, k] * np.exp(des.sigma * des._noise(t))
        det |= y >= des.dl
        LL += _loglik_matrix(F[:, k], y, y < des.dl, des.dl, des.sigma)
    per = _objective(LL, q, "qoi_var", None)
    share = float(per[~det].sum() / per.sum())
    measure(f"verify-objective qoi_floor={np.exp(des.qoi_floor_log):.3g} ug/L; P(all-ND future)={1 - det.mean():.2f}; "
            f"share of E[Var log QoI] from all-ND futures={share:.2f}; prior Var(clipped log QoI)={q.var():.2f}")
    assert share < 0.5


def test_info_vs_raw_scoring_realized():
    """Does information-only scoring pick sensible tests, and are they at least as good on realized error?
    Strict xfail at 812160e (clip stopped greedy after 1 test, ~3x error); fixed in 5df94c9 (conditional gains)."""
    def raw_greedy(des, budget):
        chosen = []
        for _ in range(budget):
            ok = feasible(CANDS, des.past + chosen, NOW)
            chosen.append(min((c for i, c in enumerate(CANDS) if ok[i]),
                              key=lambda c: des.expected_posterior_objective(chosen + [c])))
        return chosen
    res = {}
    for floor in (10.0, 0.01):
        pr = Prior(C_exp=(floor, 1e5))
        ens = build_ensemble(GEOM, pr, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
        des = Designer(ens, QOI, SIGMA, 0.5, n_particles=800, n_futures=200, seed=0, past=INIT)
        plans = {"info": des.greedy(CANDS, 3, now=NOW).tests, "raw": raw_greedy(des, 3), "none": []}
        for name, plan in plans.items():
            rng, se, sec = np.random.default_rng(11), [], []
            sched = INIT + list(plan)
            for _ in range(150):
                y = truth_chain(*draw_truth(rng, pr, c_range=pr.C_exp), sched + [QOI])
                update(ens, noisy([y[t] for t in sched], sched, rng, dl=0.5), SIGMA)
                f, w = forecast(ens, QOI), ens.weights()
                se.append(((w * np.log(np.maximum(f, 1e-12))).sum() - np.log(max(y[QOI], 1e-12))) ** 2)
                sec.append(((w * np.log(np.maximum(f, 0.05))).sum() - np.log(max(y[QOI], 0.05))) ** 2)
            res[(floor, name)] = (float(np.mean(se)), float(np.mean(sec)))
            measure(f"verify-F4b floor={floor} {name} plan={[(t.t_start, t.tau) for t in plan]} realized MSE "
                    f"log QoI={np.mean(se):.4f} clipped@0.05={np.mean(sec):.4f}")
    for floor in (10.0, 0.01):  # information-only picks are at least as good as raw picks (10% slack)
        assert res[(floor, "info")][1] <= 1.1 * res[(floor, "raw")][1]
        assert res[(floor, "info")][1] < res[(floor, "none")][1]


def test_reported_expected_objective_is_valid(designer):
    """Strict xfail at 1d8e874 (negative J) and 812160e (J clipped to 0 = '100% reduction'); fixed in 5df94c9:
    PlanStep.expected_objective is the raw posterior objective under the chosen chain."""
    plan = designer.greedy(CANDS_U, budget=3, now=NOW)
    measure(f"verify-J prior={plan.prior_objective:.4f} steps expected_objective="
            f"{[round(s.expected_objective, 4) for s in plan.steps]} cumulative reduction="
            f"{plan.prior_objective - plan.steps[-1].expected_objective:.4f}")
    raw = designer.expected_posterior_objective(plan.tests)
    ratio_form = designer.nodata_objective([]) * raw / designer.nodata_objective(plan.tests)
    measure(f"verify-J raw E[Var|y] under plan={raw:.4f}; ratio-form J={ratio_form:.4f}")
    assert all(s.expected_objective > 0 for s in plan.steps)
    assert plan.prior_objective - plan.steps[-1].expected_objective < 0.99 * plan.prior_objective


def test_f4_unspent_and_stop_reason_reported(designer):
    plan = designer.greedy(CANDS_U, budget=len(CANDS_U), now=NOW)
    measure(f"verify-F4 budget={len(CANDS_U)} steps={len(plan.steps)} unspent={plan.unspent} "
            f"stop_reason='{plan.stop_reason}'")
    assert plan.unspent == pytest.approx(len(CANDS_U) - len(plan.steps))
    assert plan.stop_reason


def test_greedy_never_buys_zero_information_test(designer):
    """Was a strict xfail at 1d8e874 (bought at step 6); 812160e never buys tests with EIG < 1e-3 bits."""
    plan = designer.greedy(CANDS_U, budget=len(CANDS_U), now=NOW)
    steps = [(i + 1, s.test.t_start, s.test.tau, round(s.reduction, 5), round(s.eig_bits, 4))
             for i, s in enumerate(plan.steps)]
    bad = [x for x in steps if x[4] < 1e-6]
    measure(f"verify-F4 zero-information steps bought (step, t, tau, reduction, EIG bits): {bad}; "
            f"zero-information test scored at all={UNINFORMATIVE in plan.candidate_scores}; "
            f"prior objective={plan.prior_objective:.4f}")
    assert not bad and UNINFORMATIVE not in plan.candidate_scores


def _subset_objective(des, planned, observed):
    """E[objective | data from `observed` only] under the flush chain of `planned` (designer internals)."""
    key = sorted(planned, key=lambda t: (t.t_start, t.tau))
    F, q = des._forward(key)
    LL = np.zeros((des.truth.size, F.shape[0]))
    for k, t in enumerate(key):
        if t in observed:
            y = F[des.truth, k] * np.exp(des.sigma * des._noise(t))
            LL += _loglik_matrix(F[:, k], y, y < des.dl, des.dl, des.sigma)
    return des._obj(LL, q)


def test_greedy_does_not_stop_while_informative_tests_remain(designer):
    """Strict xfail at 812160e (stopped with an 18.9%-of-prior gain left); fixed in 5df94c9. Also records the best
    remaining gain relative to the CURRENT posterior objective (the stop rule is scaled to the prior objective)."""
    plan = designer.greedy(CANDS, budget=len(CANDS), now=NOW)
    chosen = plan.tests
    ok = feasible(CANDS, designer.past + chosen, NOW)
    gains = sorted(((_subset_objective(designer, chosen + [c], chosen)
                     - _subset_objective(designer, chosen + [c], chosen + [c]), c) for i, c in enumerate(CANDS) if ok[i]),
                   key=lambda g: -g[0])
    best, c = gains[0] if gains else (0.0, StagnationTest(0, 1))
    cur = designer.expected_posterior_objective(chosen)
    credited = [(s.test.t_start, s.test.tau, round(s.reduction, 5),
                 round(_subset_objective(designer, plan.tests[:i + 1], plan.tests[:i])
                       - _subset_objective(designer, plan.tests[:i + 1], plan.tests[:i + 1]), 5))
                for i, s in enumerate(plan.steps)]
    measure(f"verify-stop steps (t, tau, credited, true info gain)={credited}; stop='{plan.stop_reason}' "
            f"unspent={plan.unspent}; raw E[Var|y]={designer.expected_posterior_objective(chosen):.4f}; best remaining "
            f"test ({c.t_start}, {c.tau}) true gain={best:.4f} = {best / plan.prior_objective:.1%} of prior objective, "
            f"{best / cur:.1%} of current posterior objective; feasible remaining={len(gains)}")
    assert best <= 1e-3 * plan.prior_objective


def test_eig_cutoff_holds_for_near_threshold_tests(designer):
    """5df94c9 conditional-gain greedy must still skip tests below 1e-3 bits, and must not buy near-detection-limit
    tests (tau 7e-5..1e-4 d: EIG ~0 .. 0.2 bits) unless their conditional gain beats the real candidates."""
    junk = [StagnationTest(50, 7e-5), StagnationTest(51, 8e-5), StagnationTest(53, 1e-4), StagnationTest(55, 1e-9)]
    plan = designer.greedy(CANDS + junk, budget=len(CANDS) + len(junk), now=NOW)
    eig = {j: designer.eig_bits(j) for j in junk}
    bought = [j for j in junk if j in plan.tests]
    measure(f"verify-eig junk EIG bits={[(j.t_start, j.tau, round(e, 5)) for j, e in eig.items()]}; scored="
            f"{[(j.tau, round(plan.candidate_scores[j], 5)) for j in junk if j in plan.candidate_scores]}; bought="
            f"{[(j.t_start, j.tau) for j in bought]}; steps={len(plan.steps)} min step gain="
            f"{min(st.reduction for st in plan.steps):.5f}; stop='{plan.stop_reason}'")
    assert all(j not in plan.candidate_scores for j, e in eig.items() if e < 1e-3)
    assert not bought


def test_c_floor_no_bias_for_moderate_contamination():
    """Regression check: the 7-decade log-uniform C_exp prior must not drag a 200 ug/L history low."""
    out = {}
    for floor, nc in ((10.0, 60), (0.01, 90)):
        pr = Prior(C_exp=(floor, 1e5))
        ens = build_ensemble(GEOM, pr, n_phys=80, n_conc=nc, seed=1, n_cells=N_CELLS)
        rng, hq, hc, bq, bc = np.random.default_rng(21), 0, 0, [], []
        for _ in range(100):
            D, K, T, _ = draw_truth(rng, Prior())
            yo, yq = truth_obs_and_qoi(D, K, T, 200.0, obs_tests=OBS[:3])
            update(ens, noisy(yo, OBS[:3], rng, dl=0.5), SIGMA)
            s = predictive_summary(ens, QOI, qs=(0.05, 0.5, 0.95))["quantiles"]
            hq += s[0.05] <= yq <= s[0.95]; bq.append(np.log(s[0.5] / yq))
            mg = parameter_marginals(ens)["C_exp"]
            hc += mg[0] <= 200.0 <= mg[2]; bc.append(np.log(mg[1] / 200.0))
        out[floor] = (hq / 100, float(np.median(bq)), hc / 100, float(np.median(bc)))
        measure(f"verify-floor C=200, 3 detects, floor={floor} n_conc={nc}: QoI cov90={hq / 100:.2f} "
                f"median log bias={np.median(bq):+.3f} | C_exp cov90={hc / 100:.2f} median log bias={np.median(bc):+.3f}")
    assert abs(out[0.01][1]) < 0.1 and abs(out[0.01][3]) < 0.1
    assert out[0.01][0] >= out[10.0][0] - 0.1


def test_clean_pipe_exceedance_plausible():
    res = {}
    for floor in (0.001, 0.01, 1.0):
        ens = build_ensemble(GEOM, Prior(C_exp=(floor, 1e5)), n_phys=80, n_conc=90, seed=1, n_cells=N_CELLS)
        d = update(ens, [(t, None, 0.5) for t in OBS], SIGMA)
        s = predictive_summary(ens, StagnationTest(33, 3), threshold=5.0)
        res[floor] = s
        measure(f"verify-clean floor={floor}: mismatch={d.mismatch} P(day-33 72h test > 5 ug/L)={s['p_exceed']:.3g} "
                f"q95={s['quantiles'][0.95]:.3g} warnings={len(d.warnings)}")
        assert not d.mismatch and any("non-detect" in w.lower() for w in d.warnings)
    assert all(r["p_exceed"] < 0.01 for r in res.values())
    assert res[1.0]["quantiles"][0.95] / res[0.001]["quantiles"][0.95] < 3


# ---------------------------------------------------------------------------
# 9. Structural (model-form) ensemble, main 812160e
# ---------------------------------------------------------------------------
from pathlib import Path  # noqa: E402

import pandas as pd  # noqa: E402

from src.inference.ensemble import (DEFAULT_STRUCTURES, build_structural_ensemble, lab_chain_tests,  # noqa: E402
                                    structure_posterior)


FLOW_IDX = next(i for i, st in enumerate(DEFAULT_STRUCTURES) if st.get("between") == "flow")


def truth_struct(st, D, K, T, C, schedule, n_cells=N_CELLS):
    """Independent PipeState truth for a structure dict (mode, outer_bc, wall_factor, between)."""
    g = PipeGeometry(GEOM.inner_radius_cm, GEOM.wall_thickness_cm * st.get("wall_factor", 1.0))
    m = WallModel(g, cm2s_to_cm2day(D), K, n_cells=n_cells, grid_stretch=1.5, outer_bc=st.get("outer_bc", "sink"))
    s = PipeState(m)
    (s.expose if st.get("mode", "held") == "held" else s.expose_batch)(C, T)
    s.flush()
    t, out = 0.0, {}
    for x in sorted(schedule, key=lambda z: z.t_start):
        gap = x.t_start - t
        if st.get("between", "stagnant") == "flow":
            s.expose(0.0, gap)  # flowing clean water: inner water held at 0
        else:
            s.stagnate(gap)
        s.flush(); s.stagnate(x.tau)
        out[x] = s.Cw
        t = x.t_sample
    return out


@pytest.fixture(scope="module")
def ens_struct():
    return build_structural_ensemble(GEOM, n_phys_per=60, n_conc=90, seed=0, n_cells=N_CELLS)


def test_structural_propagators_match_independent_simulation(ens_struct):
    sched = OBS + [QOI]
    worst, worst_fine = {}, {}
    for si, st in enumerate(DEFAULT_STRUCTURES):
        idx = np.flatnonzero(ens_struct.struct == si)[:5]
        U = ens_struct.unit_predict(sched, draws=idx)
        e, ef = [], []
        for r, p in enumerate(idx):
            D, K, T = ens_struct.phys[p]
            for nc, acc in ((N_CELLS, e), (40, ef)):
                ref = truth_struct(st, D, K, T, 1.0, sched, n_cells=nc)
                acc.append(np.max(np.abs(np.log(U[r] / np.array([ref[x] for x in sched])))))
        worst[si], worst_fine[si] = max(e), max(ef)
    measure(f"verify-struct propagator max|log err| same grid={max(worst.values()):.2e}; vs 40-cell reference "
            f"per structure={[round(v, 4) for v in worst_fine.values()]} (flow={worst_fine[FLOW_IDX]:.4f})")
    assert max(worst.values()) < 1e-8
    assert worst_fine[FLOW_IDX] < 0.1


def test_structure_posterior_identification(ens_struct):
    """Does the structure posterior identify the true structure from 5 realistic tests, or follow the prior?"""
    prior = Prior()
    p_true = {}
    for si, st in enumerate(DEFAULT_STRUCTURES):
        rng, pt, top, warn = np.random.default_rng(100 + si), [], 0, 0
        for _ in range(12):
            y = truth_struct(st, *draw_truth(rng, prior), OBS + [QOI])
            d = update(ens_struct, noisy([y[t] for t in OBS], OBS, rng, dl=0.5), SIGMA)
            v = list(structure_posterior(ens_struct).values())
            pt.append(v[si]); top += int(np.argmax(v) == si); warn += any("STRUCTURE" in w for w in d.warnings)
        p_true[si] = float(np.mean(pt))
        measure(f"verify-struct-id truth='{st['name']}': mean P(true)={p_true[si]:.3f} (prior "
                f"{1 / len(DEFAULT_STRUCTURES):.3f}) top-1={top}/12 STRUCTURE warning={warn}/12")
    assert p_true[FLOW_IDX] > 0.4                              # flowing use is identifiable
    assert max(v for i, v in p_true.items() if i != FLOW_IDX) < 0.3  # stagnant variants are not: posterior ~ prior


def test_identical_structures_raise_no_structure_warning():
    same = [dict(DEFAULT_STRUCTURES[0], name=f"copy{i}") for i in range(6)]
    ens = build_structural_ensemble(GEOM, structures=same, n_phys_per=60, n_conc=90, seed=0, n_cells=N_CELLS)
    rng, fired, mx = np.random.default_rng(3), 0, []
    for _ in range(40):
        yo, _ = truth_obs_and_qoi(*draw_truth(rng, Prior()))
        d = update(ens, noisy(yo, OBS, rng, dl=0.5), SIGMA)
        fired += any("STRUCTURE" in w for w in d.warnings)
        mx.append(max(structure_posterior(ens).values()))
    measure(f"verify-struct-noise 6 identical structures x60 draws: STRUCTURE warning {fired}/40; "
            f"max structure posterior median={np.median(mx):.3f} max={max(mx):.3f}")
    assert fired == 0


OUT_OF_SET = {
    "flow+batch": dict(mode="batch", outer_bc="sink", wall_factor=1.0, between="flow"),
    "wall x0.5 held": dict(mode="held", outer_bc="sink", wall_factor=0.5),
}


def _mixture_coverage(st, n=30):
    ensD = build_ensemble(GEOM, n_phys=360, n_conc=90, seed=0, n_cells=N_CELLS)
    ensS = build_structural_ensemble(GEOM, n_phys_per=60, n_conc=90, seed=0, n_cells=N_CELLS)
    out = {}
    for lab, ens in (("default", ensD), ("structural", ensS)):
        rng, cov, wid, flag = np.random.default_rng(7), 0, [], 0
        for _ in range(n):
            y = truth_struct(st, *draw_truth(rng, Prior()), OBS + [QOI])
            d = update(ens, noisy([y[t] for t in OBS], OBS, rng, dl=0.5), SIGMA)
            lo, hi = interval(ens)
            cov += lo <= y[QOI] <= hi; wid.append(np.log(hi / lo))
            flag += any(("MISMATCH" in w) or ("STRUCTURE" in w) or ("edge" in w) for w in d.warnings)
        out[lab] = (cov / n, float(np.median(wid)), flag)
    return out


def test_structural_mixture_helps_flow_type_mismatch():
    r = _mixture_coverage(OUT_OF_SET["flow+batch"])
    measure(f"verify-struct-mix truth flow+batch (not in set): default cov90={r['default'][0]:.2f} "
            f"width={r['default'][1]:.3f} flags={r['default'][2]}/30 | structural cov90={r['structural'][0]:.2f} "
            f"width={r['structural'][1]:.3f} flags={r['structural'][2]}/30")
    assert r["structural"][0] >= r["default"][0] + 0.3


@pytest.mark.xfail(strict=True, reason="FINDING (partly fixed in 16b65be by a wall x0.6 member: coverage 0.57 -> 0.77): "
                   "with FIXED wall members a truth at wall x0.5 is still under-covered (<0.8) and mostly unflagged "
                   "(11/30); mixing cannot cover model forms outside the set. A CONTINUOUS wall member fixes most of "
                   "this set (0.67 -> 0.90 at wall x0.5, results/continuous_wall_0.25-3.00.md) and is available as "
                   "CONTINUOUS_WALL_STRUCTURES, but the default structure set keeps point walls so old results stay "
                   "comparable.")
def test_structural_mixture_honest_for_thin_wall():
    r = _mixture_coverage(OUT_OF_SET["wall x0.5 held"])
    measure(f"verify-struct-mix truth wall x0.5 (not in set): default cov90={r['default'][0]:.2f} "
            f"width={r['default'][1]:.3f} flags={r['default'][2]}/30 | structural cov90={r['structural'][0]:.2f} "
            f"width={r['structural'][1]:.3f} flags={r['structural'][2]}/30")
    assert r["structural"][0] >= 0.8 or r["structural"][2] >= 24


# --- Huang 2018 (real cross-lab data) --------------------------------------
HUANG = Path(__file__).resolve().parents[1] / "data" / "external" / "huang2018_benzene.csv"
H_FULL = [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30]


def _huang_fit(cond, pipe, cal, structural, with_executed=True):
    df = pd.read_csv(HUANG, comment="#")
    s = df[(df.condition == cond) & (df["pipe"] == pipe) & (df.day > 0)].set_index("day")
    by = {H_FULL[i + 1]: t for i, t in enumerate(lab_chain_tests(H_FULL))}
    g = PipeGeometry(float(s.id_cm.iloc[0]) / 2.0, 0.3)  # wall not reported; 0.3 cm as in scripts/independent_huang2018.py
    pr = Prior(exposure_mode="batch")
    ens = (build_structural_ensemble(g, pr, n_phys_per=60, n_conc=90, seed=0) if structural
           else build_ensemble(g, pr, n_phys=300, n_conc=90, seed=0))
    executed = [by[x] for x in H_FULL[1:] if x < max(cal) and x not in cal] if with_executed else None
    d = update(ens, [(by[x], float(s.loc[x, "benzene_ug_L"]), 0.24) for x in cal], 0.15, executed=executed)
    cov = []
    for day in (x for x in (9, 15, 30) if x > max(cal)):
        chain = [by[x] for x in H_FULL[1:] if max(cal) < x < day]
        q = predictive_summary(ens, by[day], qs=(0.05, 0.95), extra_schedule=chain)["quantiles"]
        cov.append(bool(q[0.05] <= s.loc[day, "benzene_ug_L"] <= q[0.95]))
    return d, cov, structure_posterior(ens)


def test_huang2018_structural_vs_default():
    for cond, pipe in (("0.05pct", "HDPE"), ("0.05pct", "PEX-B")):
        for structural in (False, True):
            d2, c2, _ = _huang_fit(cond, pipe, [3, 6], structural)
            d3, c3, sp = _huang_fit(cond, pipe, [3, 6, 9], structural)
            lab = "structural" if structural else "default"
            measure(f"verify-huang {cond} {pipe} {lab}: 2 samples mismatch={d2.mismatch} warnings={len(d2.warnings)} "
                    f"covered={sum(c2)}/{len(c2)} | 3 samples mismatch={d3.mismatch} chi2={d3.best_chi2:.1f}/"
                    f"{d3.chi2_threshold:.1f} covered={sum(c3)}/{len(c3)}")
            assert d3.mismatch  # the 3rd sample still exposes the mismatch with the structural ensemble


def test_huang2018_two_samples_not_silent():
    """Huang 2018 with 2 samples: the mismatch is undetectable from the data (0/3 forecasts covered), so the
    engine must at least say the forecast is provisional. Fixed on main by the <3-detects warning."""
    d, cov, sp = _huang_fit("0.05pct", "HDPE", [3, 6], True)
    measure(f"verify-huang 2 samples structural: warnings={d.warnings} covered={sum(cov)}/{len(cov)} "
            f"top structure={max(sp, key=sp.get)} ({max(sp.values()):.2f})")
    assert not d.mismatch  # still undetectable from the data itself (documented limitation L15)
    assert any("cannot be detected" in w and "provisional" in w for w in d.warnings)


def test_huang2018_omitted_flushes_absorbed_by_flow_structure():
    """If unsampled changeouts are NOT entered as executed, the 'flowing use' structure can absorb the missing
    flushes and clear MODEL MISMATCH; a STRUCTURE warning must then still be raised."""
    d, cov, sp = _huang_fit("0.05pct", "HDPE", [3, 6, 9, 15], True, with_executed=False)
    dd, _, _ = _huang_fit("0.05pct", "HDPE", [3, 6, 9, 15], False, with_executed=False)
    de, _, spe = _huang_fit("0.05pct", "HDPE", [3, 6, 9, 15], True, with_executed=True)
    top = max(sp, key=sp.get)
    measure(f"verify-huang-omitted 0.05pct HDPE days 3,6,9,15 without executed changeouts: default mismatch="
            f"{dd.mismatch} chi2={dd.best_chi2:.1f}; structural mismatch={d.mismatch} chi2={d.best_chi2:.1f}/"
            f"{d.chi2_threshold:.1f} top='{top}' ({sp[top]:.2f}) STRUCTURE warning="
            f"{any('STRUCTURE' in w for w in d.warnings)} | with executed changeouts: structural mismatch="
            f"{de.mismatch} chi2={de.best_chi2:.1f}")
    assert d.mismatch or any("STRUCTURE" in w for w in d.warnings)
    assert de.mismatch
