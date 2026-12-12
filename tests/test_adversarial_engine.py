"""Adversarial tests for the inference engine and the sampling designer.

Independent review of src/inference/ensemble.py and src/optimization/design.py
(committed version on this branch). Tests of correct behaviour pass normally.
Tests that expose a real defect are marked xfail(strict=True) with the reason
"FINDING: ..." so the suite stays green while the defect stays recorded; when
the owners fix a defect the strict xfail turns into a failure and should be
converted into a normal test.

Every number quoted in results/adversarial_engine_findings.md is printed by
these tests as a "MEASURE" line (run with `pytest -s`).

Numbers were measured against commit ab873e7 (pre-rewrite API). Helpers
(truth_pred, noisy_obs, coverage_trials, qoi_interval) isolate API calls for porting.

All synthetic truths are SIMULATED (model-generated); nothing here is a
measurement.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.inference.ensemble import (
    Ensemble, Prior, StagnationTest, build_ensemble, normalise_obs, obs_loglik,
    parameter_marginals, predict_field_tests, predictive_summary, update,
)
from src.optimization.design import (
    Designer, baseline_max_concentration, feasible,
)
from src.physics.pipe_wall import PipeGeometry, WallModel, cm2s_to_cm2day

GEOM = PipeGeometry(1.028, 0.308)  # 3/4" HDPE A, measured (Haupert et al. 2023 SI Table S1)
SIGMA = 0.15
N_CELLS = 20

# Field-mode observation schedule (flush + 3-day stagnation) and a forecast QoI.
OBS_SPECS = [StagnationTest(0, 3), StagnationTest(4, 3), StagnationTest(8, 3),
             StagnationTest(15, 3), StagnationTest(29, 3)]
QOI_D60 = StagnationTest(60, 3)            # 72-h stagnation at day 60
NEXT_7D = StagnationTest(33, 7)            # next, longer stagnation test
SPECS = OBS_SPECS + [QOI_D60, NEXT_7D]
J_OBS = list(range(len(OBS_SPECS)))
J_QOI = len(OBS_SPECS)
J_NEXT = J_QOI + 1


def measure(msg: str):
    print(f"MEASURE {msg}")


def truth_pred(D, K, T, C, specs=SPECS):
    """Noise-free model prediction for a hidden truth (same physics as the ensemble)."""
    m = WallModel(GEOM, cm2s_to_cm2day(D), K, n_cells=N_CELLS, grid_stretch=1.5)
    return C * predict_field_tests(m, T, specs)


def draw_truth(rng, prior: Prior, c_range=(100.0, 2.0e4)):
    D = float(np.exp(rng.uniform(*np.log(prior.D_cm2_s))))
    K = float(rng.uniform(*prior.K))
    T = float(np.exp(rng.uniform(*np.log(prior.T_exp_days))))
    C = float(np.exp(rng.uniform(*np.log(c_range))))
    return D, K, T, C


def noisy_obs(y, rng, sigma=SIGMA, dl=1e-3, idx=J_OBS):
    yo = y * np.exp(sigma * rng.standard_normal(len(y)))
    return [(j, float(yo[j]), dl) for j in idx]


def qoi_interval(ens, j=J_QOI):
    q = predictive_summary(ens, j, qs=(0.05, 0.95))["quantiles"]
    return q[0.05], q[0.95]


def coverage_trials(ens, n_trials, sigma, seed, n_obs=5):
    prior = Prior()
    rng = np.random.default_rng(seed)
    hits, ess, widths = 0, [], []
    for _ in range(n_trials):
        y = truth_pred(*draw_truth(rng, prior))
        d = update(ens, noisy_obs(y, rng, sigma, idx=J_OBS[:n_obs]), sigma)
        lo, hi = qoi_interval(ens)
        hits += lo <= y[J_QOI] <= hi
        ess.append(d.ess)
        widths.append(np.log(hi / lo))
    return hits / n_trials, float(np.median(ess)), float(np.median(widths))


@pytest.fixture(scope="module")
def ens80():
    return build_ensemble(GEOM, SPECS, n_phys=80, n_conc=60, seed=1, n_cells=N_CELLS)


# ---------------------------------------------------------------------------
# 1. Hidden-truth recovery (truth inside the prior, field mode)
# ---------------------------------------------------------------------------
def test_hidden_truth_qoi_coverage(ens80):
    cov, ess, width = coverage_trials(ens80, n_trials=20, sigma=SIGMA, seed=0)
    measure(f"probe1 coverage90={cov:.2f} (20 trials, n_phys=80, n_conc=60) median_ESS={ess:.1f} "
            f"median_log_width={width:.3f}")
    assert cov >= 0.7


# ---------------------------------------------------------------------------
# 2. Concentration-grid discretisation
# ---------------------------------------------------------------------------
def _single_physics_ensemble(n_conc, D=2e-9, K=24.0, T=20.0):
    u = truth_pred(D, K, T, 1.0)
    conc = np.exp(np.linspace(np.log(10.0), np.log(1e5), n_conc))
    ens = Ensemble(np.array([[D, K, T]]), conc, u[None, :], list(SPECS), GEOM, Prior())
    ens.log_w = np.zeros((1, n_conc))
    return ens, u


def test_conc_grid_isolated_discretisation():
    """Physics known exactly; only C_exp unknown. Isolates the conc-grid effect."""
    res = {}
    for n_conc in (60, 240):
        ens, u = _single_physics_ensemble(n_conc)
        rng = np.random.default_rng(3)
        hits, ess, med_err = 0, [], []
        for _ in range(400):
            C = float(np.exp(rng.uniform(np.log(100), np.log(2e4))))
            d = update(ens, noisy_obs(C * u, rng), SIGMA)
            lo, hi = qoi_interval(ens)
            hits += lo <= C * u[J_QOI] <= hi
            ess.append(d.ess)
            med = predictive_summary(ens, J_QOI, qs=(0.5,))["quantiles"][0.5]
            med_err.append(abs(np.log(med / (C * u[J_QOI]))))
        res[n_conc] = (hits / 400, float(np.median(ess)), float(np.median(med_err)))
        measure(f"probe2a n_conc={n_conc} spacing={np.log(1e4) / (n_conc - 1):.3f} coverage90={hits / 400:.3f} "
                f"median_ESS={np.median(ess):.2f} median_|log median err|={np.median(med_err):.4f}")
    # Posterior SD of log C with 5 obs is 0.15/sqrt(5)=0.067 < grid step 0.156: ESS collapses to ~1-2
    # levels at n_conc=60, but the 90% interval is NOT overconfident (it over-covers).
    assert res[60][1] < 3.0
    assert res[60][0] >= 0.85 and res[240][0] >= 0.85


def test_conc_grid_with_physics_spread_sigma015():
    """Realistic case: physics draws fill the gaps between concentration levels."""
    out = {}
    for n_conc in (60, 240):
        ens = build_ensemble(GEOM, SPECS, n_phys=60, n_conc=n_conc, seed=1, n_cells=N_CELLS)
        out[n_conc] = coverage_trials(ens, n_trials=100, sigma=SIGMA, seed=7)
        measure(f"probe2b sigma=0.15 n_phys=60 n_conc={n_conc} coverage90={out[n_conc][0]:.2f} "
                f"median_ESS={out[n_conc][1]:.1f} median_log_width={out[n_conc][2]:.3f}")
    assert abs(out[60][0] - out[240][0]) <= 0.08
    assert abs(out[60][2] - out[240][2]) <= 0.1 * out[240][2]


@pytest.mark.xfail(strict=True, reason="FINDING: with precise data (sigma=0.05) and a small ensemble "
                   "the 90% forecast interval under-covers (~0.7); only a generic 'coarse' warning")
def test_precise_data_small_ensemble_undercoverage():
    ens = build_ensemble(GEOM, SPECS, n_phys=60, n_conc=60, seed=1, n_cells=N_CELLS)
    cov, ess, width = coverage_trials(ens, n_trials=200, sigma=0.05, seed=7)
    measure(f"probe2c sigma=0.05 n_phys=60 n_conc=60 coverage90={cov:.3f} (200 trials) median_ESS={ess:.2f}")
    assert cov >= 0.80


# ---------------------------------------------------------------------------
# 3. Non-detects
# ---------------------------------------------------------------------------
def test_value_zero_or_below_dl_is_censored_not_zero():
    obs = normalise_obs([(0, 0.0, 0.5), (1, 0.3, 0.5), (2, 0.5, 0.5)])
    assert obs[0][1] is None and obs[1][1] is None
    assert obs[2][1] == 0.5  # exactly at DL counts as a detect
    pred = np.array([1e-6, 0.1, 0.49, 5.0])
    ll = obs_loglik(pred, None, 0.5, SIGMA)
    assert np.all(np.isfinite(ll)) and ll[0] > ll[-1]
    assert np.isclose(np.exp(ll[0]), 1.0)  # far below DL: certain non-detect, not "zero"


def test_high_dl_nondetects_do_not_claim_absence(ens80):
    """All non-detect at DL=50 ug/L (10x MCL) must leave a non-zero exceedance probability
    and be less reassuring than non-detects at DL=0.5."""
    res = {}
    prior = Prior(C_exp=(0.01, 1e5))  # allow low-contamination histories so DL=0.5 is explainable
    ens = build_ensemble(GEOM, SPECS, prior=prior, n_phys=60, n_conc=60, seed=1, n_cells=N_CELLS)
    for dl in (0.5, 50.0):
        update(ens, [(j, None, dl) for j in J_OBS], SIGMA)
        s = predictive_summary(ens, J_NEXT, threshold=5.0)
        res[dl] = s
        measure(f"probe3a prior C>=0.01 DL={dl} P(next 7d-stagnation > 5 ug/L)={s['p_exceed']:.4g} "
                f"q95={s['quantiles'][0.95]:.3g}")
    assert res[50.0]["p_exceed"] > 1e-3
    assert res[50.0]["p_exceed"] > res[0.5]["p_exceed"]
    assert res[50.0]["quantiles"][0.95] > 10 * res[0.5]["quantiles"][0.95]


def test_censoring_differs_from_dl_half_substitution(ens80):
    update(ens80, [(j, None, 50.0) for j in J_OBS], SIGMA)
    cens = predictive_summary(ens80, J_NEXT, threshold=5.0)
    update(ens80, [(j, 25.0, 1e-6) for j in J_OBS], SIGMA)
    sub = predictive_summary(ens80, J_NEXT, threshold=5.0)
    measure(f"probe3b DL=50 censored median={cens['quantiles'][0.5]:.3g} q95={cens['quantiles'][0.95]:.3g} "
            f"| DL/2 substitution median={sub['quantiles'][0.5]:.3g} q95={sub['quantiles'][0.95]:.3g}")
    # Censoring keeps a much wider predictive than the point substitution.
    assert cens["quantiles"][0.95] / cens["quantiles"][0.05] > 3 * sub["quantiles"][0.95] / sub["quantiles"][0.05]


@pytest.mark.xfail(strict=True, reason="FINDING: all-non-detect data are prior-dominated; P(exceed MCL) "
                   "changes >10x with the C_exp prior lower bound and no warning is emitted")
def test_all_nondetect_answer_is_prior_dominated_without_warning():
    p, warned = {}, {}
    for lo in (0.01, 1.0, 10.0, 100.0):
        ens = build_ensemble(GEOM, SPECS, prior=Prior(C_exp=(lo, 1e5)), n_phys=60, n_conc=60, seed=1,
                             n_cells=N_CELLS)
        d = update(ens, [(j, None, 50.0) for j in J_OBS], SIGMA)
        p[lo] = predictive_summary(ens, J_NEXT, threshold=5.0)["p_exceed"]
        warned[lo] = d.warnings
        measure(f"probe3c DL=50 C_exp_lo={lo} P(next>5)={p[lo]:.4g} edge_mass={d.edge_mass:.3f} "
                f"warnings={len(d.warnings)}")
    ratio = max(p.values()) / min(p.values())
    measure(f"probe3c max/min P(exceed) across priors = {ratio:.1f}")
    # Either the answer should be prior-robust, or every run must say the data are all censored.
    assert ratio < 3.0 or all(any("non-detect" in w.lower() or "censor" in w.lower() for w in ws)
                              for ws in warned.values())


@pytest.mark.xfail(strict=True, reason="FINDING: default prior (C_exp>=10) cannot explain clean-pipe "
                   "non-detects at DL=0.5 ug/L; the commonest real outcome is reported as MODEL MISMATCH")
def test_default_prior_handles_clean_pipe_nondetects(ens80):
    d = update(ens80, [(j, None, 0.5) for j in J_OBS], SIGMA)
    measure(f"probe3d default prior, 5 non-detects at DL=0.5: mismatch={d.mismatch} best_chi2={d.best_chi2:.1f} "
            f"thr={d.chi2_threshold:.1f} edge_mass={d.edge_mass:.3f} ESS={d.ess:.2f}")
    assert not d.mismatch


# ---------------------------------------------------------------------------
# 4. Inconsistent / out-of-prior observations
# ---------------------------------------------------------------------------
def _clean_obs(D=2e-9, K=24.0, T=20.0, C=2000.0, dl=0.5):
    y = truth_pred(D, K, T, C)
    return y, [(j, float(y[j]), dl) for j in J_OBS]


def test_clean_data_no_mismatch(ens80):
    _, obs = _clean_obs()
    d = update(ens80, obs, SIGMA)
    measure(f"probe4 clean: mismatch={d.mismatch} best_chi2={d.best_chi2:.2f} ESS={d.ess:.1f}")
    assert not d.mismatch


def test_single_1000x_outlier_flags_mismatch(ens80):
    _, obs = _clean_obs()
    obs[2] = (2, obs[2][1] * 1000, 0.5)
    d = update(ens80, obs, SIGMA)
    measure(f"probe4 1000x outlier: mismatch={d.mismatch} best_chi2={d.best_chi2:.1f}")
    assert d.mismatch


def test_wildly_inconsistent_series_flags_mismatch(ens80):
    y, _ = _clean_obs()
    f = [1, 5, 0.02, 50, 0.01]
    d = update(ens80, [(j, float(y[j] * f[j]), 0.5) for j in J_OBS], SIGMA)
    measure(f"probe4 zig-zag: mismatch={d.mismatch} best_chi2={d.best_chi2:.1f}")
    assert d.mismatch


def test_concentration_far_above_prior_flags(ens80):
    _, obs = _clean_obs(C=1e7)
    d = update(ens80, obs, SIGMA)
    measure(f"probe4 C=1e7: mismatch={d.mismatch} edge_mass={d.edge_mass:.3f}")
    assert d.mismatch and d.edge_mass > 0.2


@pytest.mark.xfail(strict=True, reason="FINDING: edge detection only checks C_exp; a truth with D 10x "
                   "below the prior fits silently (no mismatch, no range warning) with a biased C_exp")
def test_D_outside_prior_is_flagged(ens80):
    D_true, C_true = 2e-11, 2000.0
    y, obs = _clean_obs(D=D_true, C=C_true)
    d = update(ens80, obs, SIGMA)
    mg = parameter_marginals(ens80)
    lo, hi = qoi_interval(ens80)
    measure(f"probe4 D=2e-11 (prior 2e-10..6e-9): mismatch={d.mismatch} best_chi2={d.best_chi2:.2f} "
            f"warnings={d.warnings} C_exp90={mg['C_exp'][0]:.0f}..{mg['C_exp'][2]:.0f} (truth {C_true:.0f}) "
            f"D90={mg['D_cm2_s'][0]:.2e}..{mg['D_cm2_s'][2]:.2e} QoI90={lo:.3g}..{hi:.3g} truth={y[J_QOI]:.3g}")
    assert any("outside" in w for w in d.warnings)


@pytest.mark.xfail(strict=True, reason="FINDING: T_exp far above the prior (2000 d vs 60 d max) piles "
                   "weight at the T_exp upper edge without any range warning")
def test_T_exp_outside_prior_is_flagged(ens80):
    y, obs = _clean_obs(T=2000.0)
    d = update(ens80, obs, SIGMA)
    mg = parameter_marginals(ens80)
    w = ens80.weights().sum(axis=1)
    top = float(w[ens80.phys[:, 2] > 0.75 * Prior().T_exp_days[1]].sum())
    lo, hi = qoi_interval(ens80)
    measure(f"probe4 T_exp=2000: mismatch={d.mismatch} T90={mg['T_exp_days'][0]:.1f}..{mg['T_exp_days'][2]:.1f} "
            f"mass(T>45d)={top:.3f} warnings={d.warnings} QoI90={lo:.3g}..{hi:.3g} truth={y[J_QOI]:.3g}")
    assert any("outside" in w for w in d.warnings)


# ---------------------------------------------------------------------------
# 5. Numerical stability and input validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("value", [1e-30, 1e30, 1e300])
def test_extreme_values_tiny_sigma_finite_weights(ens80, value):
    d = update(ens80, [(0, value, 1e-40), (1, value, 1e-40)], 0.01)
    w = ens80.weights()
    assert np.all(np.isfinite(w)) and np.isclose(w.sum(), 1.0)
    assert np.isfinite(d.ess) and d.ess >= 1.0 and d.mismatch


def test_sigma_001_on_consistent_data_finite(ens80):
    _, obs = _clean_obs()
    d = update(ens80, obs, 0.01)
    w = ens80.weights()
    measure(f"probe5 sigma=0.01 clean data: ESS={d.ess:.3f} best_chi2={d.best_chi2:.1f} mismatch={d.mismatch}")
    assert np.all(np.isfinite(w)) and np.isclose(w.sum(), 1.0)


def test_all_predictions_below_floor_detected_value(ens80):
    tiny = [StagnationTest(0, 1e-9)]
    ens = build_ensemble(GEOM, tiny, n_phys=10, n_conc=10, seed=0, n_cells=N_CELLS)
    d = update(ens, [(0, 100.0, 0.5)], SIGMA)
    assert np.all(np.isfinite(ens.weights())) and d.mismatch


@pytest.mark.parametrize("obs,sigma", [
    ([(0, 1.0, 0.0)], SIGMA), ([(0, 1.0, -1.0)], SIGMA), ([(0, 1.0, np.nan)], SIGMA),
    ([(0, -1.0, 0.5)], SIGMA), ([(0, np.nan, 0.5)], SIGMA), ([(0, np.inf, 0.5)], SIGMA),
    ([(0, 1.0, 0.5)], 0.0), ([(0, 1.0, 0.5)], np.nan), ([(0, 1.0, 0.5)], -0.1), ([(0, 1.0, 0.5)], np.inf),
])
def test_invalid_inputs_raise(ens80, obs, sigma):
    with pytest.raises(ValueError):
        update(ens80, obs, sigma)


def test_out_of_range_spec_index_raises(ens80):
    with pytest.raises((ValueError, IndexError)):
        update(ens80, [(len(SPECS), 1.0, 0.5)], SIGMA)


# ---------------------------------------------------------------------------
# 6. Optimizer
# ---------------------------------------------------------------------------
INIT = [StagnationTest(0, 3), StagnationTest(4, 3)]
CANDS = [StagnationTest(t, tau) for t in (7, 10, 14, 21, 28, 35, 42) for tau in (1, 3, 7)]
UNINFORMATIVE = StagnationTest(50, 1e-4)  # ~zero stagnation, overlaps nothing: always a non-detect
CANDS_U = CANDS + [UNINFORMATIVE]
D_SPECS = INIT + CANDS_U + [QOI_D60]
D_QOI = len(D_SPECS) - 1
D_CI = list(range(len(INIT), len(INIT) + len(CANDS_U)))
NOW = 5.0


@pytest.fixture(scope="module")
def designer():
    ens = build_ensemble(GEOM, D_SPECS, n_phys=80, n_conc=40, seed=2, n_cells=N_CELLS)
    y = truth_pred(2e-9, 24.0, 20.0, 2000.0, D_SPECS)
    update(ens, [(0, float(y[0]), 0.5), (1, float(y[1]), 0.5)], SIGMA)
    return Designer(ens, D_QOI, SIGMA, 0.5, n_particles=600, n_futures=150, seed=0)


def _check_feasible(plan, budget, costs=None):
    tests = [s.test for s in plan.steps]
    assert sum(s.cost for s in plan.steps) <= budget + 1e-9
    assert all(t.t_start >= NOW for t in tests)
    assert len(set(tests)) == len(tests)
    for a in range(len(tests)):
        for b in range(a + 1, len(tests)):
            ta, tb = tests[a], tests[b]
            assert not (ta.t_start < tb.t_sample and tb.t_start < ta.t_sample), (ta, tb)


@pytest.mark.parametrize("budget", [0, 1, 3, 5])
def test_greedy_budget_and_feasibility(designer, budget):
    plan = designer.greedy(CANDS_U, D_CI, budget=budget, now=NOW)
    if budget == 0:
        assert plan.steps == []
    _check_feasible(plan, budget)
    assert len(plan.steps) <= budget


def test_greedy_respects_costs(designer):
    costs = [1.0 + (c.tau >= 7) * 2.0 for c in CANDS_U]  # 7-day tests cost 3
    plan = designer.greedy(CANDS_U, D_CI, budget=4.0, now=NOW, costs=costs)
    _check_feasible(plan, 4.0)
    assert all(s.cost == costs[CANDS_U.index(s.test)] for s in plan.steps)


def test_greedy_rejects_bad_inputs(designer):
    with pytest.raises(ValueError):
        designer.greedy(CANDS_U, D_CI, budget=-1, now=NOW)
    with pytest.raises(ValueError):
        designer.greedy(CANDS_U, D_CI, budget=np.inf, now=NOW)
    with pytest.raises(ValueError):
        designer.greedy(CANDS_U, D_CI, budget=2, now=NOW, costs=[0.0] * len(CANDS_U))


def test_nothing_before_now_and_overlaps_blocked():
    a, b, c = StagnationTest(10, 3), StagnationTest(11, 3), StagnationTest(13, 3)
    assert list(feasible([a, b, c], [], now=10.5)) == [False, True, True]
    assert list(feasible([a, b, c], [a], now=0.0)) == [False, False, True]  # [10,13) vs [13,16) touch only


def test_not_max_concentration_strawman(designer):
    plan = designer.greedy(CANDS_U, D_CI, budget=3, now=NOW)
    mc = baseline_max_concentration(designer, CANDS_U, D_CI, 3, NOW)
    chosen = [(s.test.t_start, s.test.tau) for s in plan.steps]
    strawman = [(CANDS_U[i].t_start, CANDS_U[i].tau) for i in mc]
    measure(f"probe6 greedy(3)={chosen} max-conc={strawman} prior_obj={plan.prior_objective:.4f} "
            f"after={plan.steps[-1].expected_objective:.4f}")
    assert set(chosen) != set(strawman)


@pytest.mark.xfail(strict=True, reason="FINDING: greedy keeps spending budget on tests with zero expected "
                   "reduction (no stopping rule for gain <= 0)")
def test_greedy_never_buys_zero_value_tests(designer):
    plan = designer.greedy(CANDS_U, D_CI, budget=len(CANDS_U), now=NOW)
    red = [(s.test.t_start, s.test.tau, s.reduction, s.eig_bits) for s in plan.steps]
    zero = [r for r in red if r[2] <= 1e-6]
    measure(f"probe6 budget={len(CANDS_U)}: {len(plan.steps)} steps, {len(zero)} with reduction<=1e-6: {zero}; "
            f"uninformative candidate first-step score={plan.candidate_scores[D_CI[-1]]:.3g}")
    assert not zero


def test_inverse_crime_expected_vs_realized():
    """Designer draws 'truth' from its own particles. Check the expected posterior variance of
    log QoI is not optimistic against truths simulated off the particle set (continuous prior)."""
    specs = [StagnationTest(0, 3), StagnationTest(4, 3), StagnationTest(14, 3), QOI_D60]
    idx, qi = [0, 1, 2], 3
    ens = build_ensemble(GEOM, specs, n_phys=80, n_conc=60, seed=2, n_cells=N_CELLS)
    des = Designer(ens, qi, SIGMA, 0.5, n_particles=1500, n_futures=400, seed=0)
    expected = des.expected_objective(idx)
    prior, rng = Prior(), np.random.default_rng(5)
    se = []
    for _ in range(150):
        y = truth_pred(*draw_truth(rng, prior, c_range=prior.C_exp), specs)
        update(ens, noisy_obs(y, rng, dl=0.5, idx=idx), SIGMA)
        w = ens.weights()
        lq = np.log(np.maximum(ens.pred(qi), 1e-12))
        se.append(((w * lq).sum() - np.log(max(y[qi], 1e-12))) ** 2)
    mse = float(np.mean(se))
    measure(f"probe6 inverse-crime: expected E[Var log QoI]={expected:.4f} realized MSE(log QoI, off-grid "
            f"truths, 150 trials)={mse:.4f} ratio={mse / expected:.2f}")
    assert mse < 1.5 * expected


# ---------------------------------------------------------------------------
# 7. Misleading confidence
# ---------------------------------------------------------------------------
def test_weights_track_chi_square(ens80):
    _, obs = _clean_obs()
    y = np.array([v for _, v, _ in obs])
    d = update(ens80, obs, SIGMA)
    chi = sum(((np.log(v) - np.log(np.maximum(ens80.pred(j), 1e-12))) / SIGMA) ** 2 for j, v, _ in obs)
    within1 = int((chi - chi.min() < 1.0).sum())
    within4 = int((chi - chi.min() < 4.0).sum())
    measure(f"probe7 n_scenarios={ens80.n_scenarios} ESS={d.ess:.1f} n(dchi2<1)={within1} n(dchi2<4)={within4}")
    assert d.ess >= 0.3 * within1


@pytest.mark.xfail(strict=True, reason="FINDING: ESS (and the 'only ~N effective scenarios' warning) "
                   "scales with concentration-grid resolution although the forecast is unchanged")
def test_ess_is_resolution_invariant():
    _, obs = _clean_obs()
    out = {}
    for n_conc in (60, 240):
        ens = build_ensemble(GEOM, SPECS, n_phys=60, n_conc=n_conc, seed=1, n_cells=N_CELLS)
        d = update(ens, obs, SIGMA)
        out[n_conc] = (d.ess, qoi_interval(ens), len(d.warnings))
        measure(f"probe7 n_conc={n_conc} ESS={d.ess:.1f} QoI90={out[n_conc][1][0]:.4g}..{out[n_conc][1][1]:.4g} "
                f"n_warnings={len(d.warnings)} warnings={d.warnings}")
    (e60, (l60, h60), _), (e240, (l240, h240), _) = out[60], out[240]
    assert abs(np.log(h60 / l60) - np.log(h240 / l240)) < 0.1  # same forecast...
    assert e240 / e60 < 1.5  # ...should mean the same effective sample size
