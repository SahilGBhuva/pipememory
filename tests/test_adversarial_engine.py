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


@pytest.mark.xfail(strict=True, reason="FINDING: Designer does not apply the sigma floor that update() applies; "
                   "with a user sigma below 0.142 the designer's expected posterior variance is ~2x optimistic")
def test_designer_uses_same_sigma_as_update():
    pr = Prior(C_exp=(10.0, 1e5))  # all futures detectable: isolates the sigma effect
    ens = build_ensemble(GEOM, pr, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
    expected = Designer(ens, QOI, 0.05, 0.5, n_particles=1500, n_futures=400, seed=0,
                        past=[]).expected_posterior_objective(PLAN3)
    rng, se = np.random.default_rng(5), []
    for _ in range(150):
        yo, yq = truth_obs_and_qoi(*draw_truth(rng, pr, c_range=pr.C_exp), obs_tests=PLAN3)
        d = update(ens, noisy(yo, PLAN3, rng, sigma=0.05, dl=0.5), 0.05)
        lq = np.log(np.maximum(forecast(ens, QOI), 1e-12))
        se.append(((ens.weights() * lq).sum() - np.log(yq)) ** 2)
    realized = float(np.mean(se))
    measure(f"verify-sigma designer(sigma=0.05) expected={expected:.4f} realized MSE (update used sigma "
            f"{d.sigma_used})={realized:.4f} ratio={realized / expected:.2f}")
    assert realized < 1.5 * expected


def test_inverse_crime_split_by_detectability():
    """The 1.3-1.5 ratio comes from all-non-detect futures (new 0.01 floor); detectable cases are ~calibrated."""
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
        lq = np.log(np.maximum(forecast(ens, QOI), 1e-12))
        se.append(((ens.weights() * lq).sum() - np.log(max(yq, 1e-12))) ** 2)
        dets.append(any(v >= 0.5 for _, v, _ in ob))
    se, dets = np.array(se), np.array(dets)
    measure(f"verify-invcrime raw={raw:.4f} info-only J={info:.4f} realized={se.mean():.4f} "
            f"ratio(raw)={se.mean() / raw:.2f} | designer P(detect)={det.mean():.2f} exp|det={per[det].mean():.4f} "
            f"exp|ND={per[~det].mean():.3f} share_of_obj_from_ND={per[~det].sum() / per.sum():.2f} | "
            f"truth P(detect)={dets.mean():.2f} real|det={se[dets].mean():.4f} "
            f"ratio|det={se[dets].mean() / per[det].mean():.2f} real|ND={se[~dets].mean():.3f}")
    assert se[dets].mean() < 1.3 * per[det].mean()


@pytest.mark.xfail(strict=True, reason="FINDING: with the 0.01 C_exp floor the qoi_var design objective is "
                   "dominated by decision-irrelevant uncertainty among all-non-detect (sub-ug/L) futures")
def test_qoi_var_objective_not_dominated_by_subdetection_futures():
    ens = build_ensemble(GEOM, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
    des = Designer(ens, QOI, SIGMA, 0.5, n_particles=1500, n_futures=400, seed=0, past=[])
    F, q = des._forward([])
    tiny = np.exp(q[des.truth]) < 0.05  # true QoI 100x below the MCL and 10x below the DL
    var_all = float(q.var())
    measure(f"verify-objective prior Var(log QoI)={var_all:.2f}; share of futures with QoI<0.05 ug/L="
            f"{tiny.mean():.2f}; Var(log QoI) restricted to QoI>=0.05: {q[np.exp(q) >= 0.05].var():.2f}")
    assert tiny.mean() < 0.2


def test_info_vs_raw_scoring_realized():
    """Does F4b information-only scoring pick different tests, and are they better on realized error?"""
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


@pytest.mark.xfail(strict=True, reason="FINDING: information-only score J(A) is reported as 'expected_objective' "
                   "but can be negative (reduction > 100% of prior uncertainty)")
def test_reported_expected_objective_is_valid(designer):
    plan = designer.greedy(CANDS_U, budget=3, now=NOW)
    measure(f"verify-J prior={plan.prior_objective:.4f} steps expected_objective="
            f"{[round(s.expected_objective, 4) for s in plan.steps]} cumulative reduction="
            f"{plan.prior_objective - plan.steps[-1].expected_objective:.4f}")
    assert all(s.expected_objective >= 0 for s in plan.steps)


def test_f4_unspent_and_stop_reason_reported(designer):
    plan = designer.greedy(CANDS_U, budget=len(CANDS_U), now=NOW)
    measure(f"verify-F4 budget={len(CANDS_U)} steps={len(plan.steps)} unspent={plan.unspent} "
            f"stop_reason='{plan.stop_reason}'")
    assert plan.unspent == pytest.approx(len(CANDS_U) - len(plan.steps))
    assert plan.stop_reason


@pytest.mark.xfail(strict=True, reason="FINDING: greedy still buys a zero-information test (EIG = 0) late in the "
                   "plan: the information-only correction is exact for a single test but not for a set, so the "
                   "flush's effect on how well OTHER tests predict the QoI is credited as information")
def test_greedy_never_buys_zero_information_test(designer):
    plan = designer.greedy(CANDS_U, budget=len(CANDS_U), now=NOW)
    steps = [(i + 1, s.test.t_start, s.test.tau, round(s.reduction, 5), round(s.eig_bits, 4))
             for i, s in enumerate(plan.steps)]
    bad = [x for x in steps if x[4] < 1e-6]
    measure(f"verify-F4 zero-information steps bought (step, t, tau, reduction, EIG bits): {bad}; "
            f"first-step score of that test={plan.candidate_scores[UNINFORMATIVE]:.3g}; "
            f"prior objective={plan.prior_objective:.4f}")
    assert not bad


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
