"""Tests for the schedule-aware inference ensemble and the sampling designer."""
import numpy as np
import pytest

from src.inference.ensemble import (CONTINUOUS_WALL_STRUCTURES, SOAK, Prior, StagnationTest, build_ensemble,
                                    build_structural_ensemble, check_schedule, forecast, lab_chain_tests,
                                    normalise_obs, obs_loglik, parameter_marginals, predictive_summary,
                                    structure_posterior, update, weighted_quantiles)
from src.optimization.design import (Designer, baseline_conventional, baseline_max_concentration,
                                     baseline_max_variance, baseline_random, baseline_uniform, feasible)
from src.physics.pipe_wall import (PipeGeometry, PipeState, WallModel, cm2s_to_cm2day, extraction_history,
                                   simulate_history)

GEOM = PipeGeometry(1.028, 0.308)  # measured 3/4" HDPE (Haupert et al. 2023 SI Table S1)
SIGMA, DL = 0.15, 0.5


@pytest.fixture(scope="module")
def ens():
    return build_ensemble(GEOM, Prior(), n_phys=120, n_conc=40, seed=3)


def _reference_chain(D, K, T, sched, mode="held"):
    m = WallModel(GEOM, cm2s_to_cm2day(D), K, n_cells=30, grid_stretch=1.5)
    s = PipeState(m)
    (s.expose if mode == "held" else s.expose_batch)(1.0, T)
    s.flush()
    t, out = 0.0, {}
    for x in sorted(sched, key=lambda z: z.t_start):
        s.stagnate(x.t_start - t); s.flush(); s.stagnate(x.tau)
        out[x] = s.Cw
        t = x.t_sample
    return out


def test_unit_predict_matches_expm_reference(ens):
    sched = [StagnationTest(0, 3), StagnationTest(3, 1), StagnationTest(12, 3), StagnationTest(15, 0.25),
             StagnationTest(57, 3)]
    U = ens.unit_predict(sched)
    for p in range(0, ens.n_phys, 17):
        ref = _reference_chain(*ens.phys[p], sched)
        np.testing.assert_allclose(U[p], [ref[t] for t in sched], rtol=1e-8, atol=1e-14)


def test_column_order_follows_input(ens):
    a, b = StagnationTest(0, 3), StagnationTest(10, 1)
    np.testing.assert_allclose(ens.unit_predict([b, a])[:, ::-1], ens.unit_predict([a, b]))


def test_earlier_flush_lowers_later_value(ens):
    late = StagnationTest(30, 3)
    alone = ens.unit_predict([late])[:, 0]
    after = ens.unit_predict([StagnationTest(20, 3), late])[:, 1]
    assert np.all(after <= alone + 1e-12)


def test_lab_chain_matches_physics_extraction():
    days = [0, 1, 2, 3, 6, 7]
    prior = Prior(exposure_mode="batch", T_exp_days=(14.0, 14.0))
    e = build_ensemble(GEOM, prior, n_phys=5, n_conc=3, seed=1)
    tests = lab_chain_tests(days)
    U = e.unit_predict([SOAK] + tests)
    for p in range(5):
        D, K, T = e.phys[p]
        m = WallModel(GEOM, cm2s_to_cm2day(D), K, n_cells=30, grid_stretch=1.5)
        y, _ = simulate_history(m, extraction_history(1.0, T, days))
        np.testing.assert_allclose(U[p], y, rtol=1e-8)


def test_overlapping_schedule_rejected(ens):
    with pytest.raises(ValueError):
        check_schedule([StagnationTest(0, 3), StagnationTest(2, 1)])
    with pytest.raises(ValueError):
        ens.unit_predict([StagnationTest(0, 3), StagnationTest(2, 1)])


@pytest.mark.parametrize("bad", [dict(t_start=-1, tau=1), dict(t_start=0, tau=0), dict(t_start=np.nan, tau=1)])
def test_invalid_test_rejected(bad):
    with pytest.raises(ValueError):
        StagnationTest(**bad)


def test_invalid_prior_and_obs():
    with pytest.raises(ValueError):
        Prior(C_exp=(10, 1)).validate()
    with pytest.raises(ValueError):
        normalise_obs([(StagnationTest(0, 3), -1.0, 0.5)])
    with pytest.raises(ValueError):
        normalise_obs([(StagnationTest(0, 3), 1.0, 0.0)])
    with pytest.raises(ValueError):
        normalise_obs([("not a test", 1.0, 0.5)])


def test_value_below_dl_becomes_censored():
    assert normalise_obs([(StagnationTest(0, 3), 0.2, 0.5)])[0][1] is None


def _truth_obs(ens, p, c, tests, rng):
    U = ens.unit_predict(tests)[p] * ens.conc[c]
    return [(t, float(u * np.exp(SIGMA * rng.standard_normal())), DL) for t, u in zip(tests, U)], U


def test_multiple_histories_fit_sparse_data(ens):
    rng = np.random.default_rng(0)
    obs, _ = _truth_obs(ens, 10, 25, [StagnationTest(0, 3)], rng)
    d = update(ens, obs, SIGMA)
    assert not d.mismatch
    assert d.ess > 50  # many distinct histories remain compatible with one test
    m = parameter_marginals(ens)
    assert m["C_exp"][2] / m["C_exp"][0] > 3  # exposure concentration not identified


def test_new_observations_change_weights_and_narrow_forecast(ens):
    rng = np.random.default_rng(1)
    q = StagnationTest(57, 3)
    o1, _ = _truth_obs(ens, 10, 25, [StagnationTest(0, 3)], rng)
    update(ens, o1, SIGMA)
    s1 = predictive_summary(ens, q)
    w1 = ens.weights().copy()
    o2, _ = _truth_obs(ens, 10, 25, [StagnationTest(0, 3), StagnationTest(30, 3)], np.random.default_rng(1))
    update(ens, o2, SIGMA)
    s2 = predictive_summary(ens, q)
    assert not np.allclose(w1, ens.weights())
    width = lambda s: np.log(s["quantiles"][0.95] / s["quantiles"][0.05])
    assert width(s2) < width(s1)


def test_censored_obs_never_treated_as_zero(ens):
    obs = [(StagnationTest(0, 3), None, DL)]
    d = update(ens, obs, SIGMA)
    assert any("non-detect" in w.lower() for w in d.warnings)
    p = forecast(ens, StagnationTest(57, 3))
    assert (ens.weights() * p).sum() > 0


def test_model_mismatch_flagged(ens):
    # impossible data: a huge value long after a small one, with no re-exposure
    obs = [(StagnationTest(0, 3), 1.0, DL), (StagnationTest(30, 0.25), 5000.0, DL)]
    d = update(ens, obs, SIGMA)
    assert d.mismatch
    assert any("Model mismatch" in w for w in d.warnings)


def test_sigma_must_be_positive(ens):
    with pytest.raises(ValueError):
        update(ens, [], 0.0)


# ------------------------------------------------------------------ noise-scale flags (L19 experiment)
def _noise_ensemble():
    return build_ensemble(GEOM, Prior(), n_phys=120, n_conc=40, seed=3)


def _scattered_obs(ens, factor=0.3, seed=0):
    """Six 72-h tests for one history: half the results above the model, half below, by factor exp(factor)."""
    tests = [StagnationTest(float(t), 3) for t in (0, 9, 18, 27, 36, 45)]
    U = ens.unit_predict(tests)[10] * ens.conc[25]
    sign = np.where(np.arange(len(tests)) % 2 == 0, 1.0, -1.0)
    vals = U * np.exp(sign * factor)
    return [(t, float(v), DL) for t, v in zip(tests, vals)]


def test_noise_flags_are_off_by_default():
    """The default call and the explicit normal/fixed call follow the same path and give the same weights."""
    e1, e2 = _noise_ensemble(), _noise_ensemble()
    obs = _scattered_obs(e1)
    d1 = update(e1, obs, SIGMA)
    d2 = update(e2, obs, SIGMA, likelihood="normal", df=4.0, adaptive_sigma=False)
    np.testing.assert_array_equal(e1.log_w, e2.log_w)
    assert d1.sigma_used == SIGMA and d2.sigma_used == SIGMA
    assert d1.warnings == d2.warnings
    assert not any("Noise level estimated" in w for w in d1.warnings)


def test_student_t_likelihood_is_heavier_tailed_and_handles_censoring():
    z = 4.0 * SIGMA
    p = np.array([1.0])
    assert obs_loglik(p, float(np.exp(z)), DL, SIGMA, "student_t", 4.0)[0] > obs_loglik(p, float(np.exp(z)), DL, SIGMA)[0]
    assert obs_loglik(p, 0.05, DL, SIGMA, "student_t", 4.0)[0] < obs_loglik(p, 0.4, DL, SIGMA, "student_t", 4.0)[0]
    e = _noise_ensemble()
    obs = _scattered_obs(e)
    obs[-1] = (obs[-1][0], None, DL)  # a censored result must work too
    d = update(e, obs, SIGMA, likelihood="student_t", df=4.0)
    assert np.all(np.isfinite(e.log_w)) and d.sigma_used == SIGMA
    e2 = _noise_ensemble()
    update(e2, obs, SIGMA)
    assert not np.allclose(e.log_w, e2.log_w)  # the t weighting differs from the normal one
    with pytest.raises(ValueError):
        update(e, obs, SIGMA, likelihood="cauchy")
    with pytest.raises(ValueError):
        update(e, obs, SIGMA, likelihood="student_t", df=2.0)


def test_adaptive_sigma_raises_sigma_and_widens_the_interval_on_scattered_data():
    e1, e2 = _noise_ensemble(), _noise_ensemble()
    obs = _scattered_obs(e1, factor=0.3)
    d1 = update(e1, obs, SIGMA)
    d2 = update(e2, obs, SIGMA, adaptive_sigma=True)
    assert d2.sigma_used > SIGMA
    assert d1.sigma_used == SIGMA
    assert any("Noise level estimated from the residuals" in w for w in d2.warnings)
    q = StagnationTest(57, 3)
    w1 = predictive_summary(e1, q)["quantiles"]
    w2 = predictive_summary(e2, q)["quantiles"]
    assert np.log(w2[0.95] / w2[0.05]) > np.log(w1[0.95] / w1[0.05])


def test_adaptive_sigma_uses_leave_one_out_residuals():
    """The residual estimate holds each detected result out, so it is not shrunk by the in-sample fit."""
    e = _noise_ensemble()
    obs = _scattered_obs(e, factor=0.3)
    tests = [o[0] for o in obs]
    P = e.unit_predict(tests)[:, None, :] * e.conc[None, :, None]
    # Old in-sample estimate: each residual uses the fit that already includes that result.
    ll = [obs_loglik(P[:, :, k], v, dl, SIGMA) for k, (_, v, dl) in enumerate(obs)]
    total = sum(ll[1:], ll[0])
    w = np.exp(total - total.max())
    w /= w.sum()
    r_in = np.array([np.log(v) - np.log(weighted_quantiles(P[:, :, k], w, [0.5])[0])
                     for k, (_, v, _) in enumerate(obs)])
    in_sample = float(np.sqrt(np.sum(r_in ** 2) / (len(r_in) - 1)))
    # Manual leave-one-out estimate with the finite-sample adjustment.
    r_loo = []
    for k, (_, v, _) in enumerate(obs):
        lw = total - ll[k]
        wk = np.exp(lw - lw.max())
        wk /= wk.sum()
        med = weighted_quantiles(P[:, :, k], wk, [0.5])[0]
        r_loo.append(np.log(v) - np.log(med))
    r_loo = np.asarray(r_loo)
    loo = float(np.sqrt(np.mean(r_loo ** 2)) * np.sqrt((len(r_loo) - 1) / len(r_loo)))
    d = update(_noise_ensemble(), obs, SIGMA, adaptive_sigma=True)
    assert d.sigma_used == pytest.approx(loo, rel=1e-9)
    assert d.sigma_used > in_sample


def test_adaptive_sigma_never_shrinks_and_needs_three_detections():
    e = _noise_ensemble()
    tests = [StagnationTest(float(t), 3) for t in (0, 9, 18, 27)]
    U = e.unit_predict(tests)[10] * e.conc[25]
    exact = [(t, float(v), DL) for t, v in zip(tests, U)]
    d = update(e, exact, SIGMA, adaptive_sigma=True)
    assert d.sigma_used == SIGMA  # never below the assumed sigma, even with a perfect fit
    censored = [(tests[0], float(U[0]), DL), (tests[1], float(U[1]), DL)] + [(t, None, DL) for t in tests[2:]]
    d2 = update(e, censored, SIGMA, adaptive_sigma=True)
    assert d2.sigma_used == SIGMA  # only two detections: keep the assumed sigma


# ------------------------------------------------------------------ designer
def _cands(end=48.0):
    return [StagnationTest(float(t), tau) for t in np.arange(3, end, 3) for tau in (0.25, 1, 3) if t + tau <= end]


@pytest.fixture()
def designer(ens):
    rng = np.random.default_rng(5)
    obs, _ = _truth_obs(ens, 30, 25, [StagnationTest(0, 3)], rng)
    update(ens, obs, SIGMA)
    return Designer(ens, StagnationTest(57, 3), SIGMA, DL, n_particles=400, n_futures=60, seed=2)


def test_plan_respects_budget_feasibility_and_reduces_objective(designer):
    plan = designer.greedy(_cands(), budget=4, now=3)
    assert 1 <= len(plan.steps) <= 4
    tests = plan.tests
    assert all(t.t_start >= 3 for t in tests)
    check_schedule([StagnationTest(0, 3)] + tests)  # no overlaps, including with the past test
    objs = [plan.prior_objective] + [s.expected_objective for s in plan.steps]
    assert all(b <= a + 1e-12 for a, b in zip(objs, objs[1:]))
    assert all(s.eig_bits >= -1e-9 for s in plan.steps)


def test_cost_weighted_budget(designer):
    c = _cands()
    costs = [3.0 if t.tau == 3 else 1.0 for t in c]
    plan = designer.greedy(c, budget=4, now=3, costs=costs)
    assert sum(s.cost for s in plan.steps) <= 4 + 1e-9


def test_zero_budget_and_invalid_budget(designer):
    assert designer.greedy(_cands(), budget=0, now=3).steps == []
    with pytest.raises(ValueError):
        designer.greedy(_cands(), budget=-1)
    with pytest.raises(ValueError):
        designer.greedy(_cands(), budget=2, costs=[0.0] * len(_cands()))


def test_plan_reproducible(ens, designer):
    p1 = designer.greedy(_cands(), budget=3, now=3).tests
    d2 = Designer(ens, StagnationTest(57, 3), SIGMA, DL, n_particles=400, n_futures=60, seed=2)
    assert d2.greedy(_cands(), budget=3, now=3).tests == p1


def test_common_random_numbers_score_identically(designer):
    plan = [StagnationTest(9, 1), StagnationTest(30, 3)]
    assert designer.expected_objective(plan) == designer.expected_objective(list(reversed(plan)))


def test_exceed_objective_runs(ens):
    d = Designer(ens, StagnationTest(57, 3), SIGMA, DL, n_particles=300, n_futures=40, seed=1,
                 objective="exceed", threshold=5.0)
    assert len(d.greedy(_cands(24), budget=2, now=3).steps) <= 2
    with pytest.raises(ValueError):
        Designer(ens, StagnationTest(57, 3), SIGMA, DL, objective="exceed")


def test_baselines_same_budget_and_feasible(designer):
    c, past = _cands(), [StagnationTest(0, 3)]
    for picks in (baseline_conventional(c, 4, 3, past=past), baseline_uniform(c, 4, 3, 48, past=past),
                  baseline_random(c, 4, 3, seed=1, past=past), baseline_max_variance(designer, c, 4, 3, past=past),
                  baseline_max_concentration(designer, c, 4, 3, past=past)):
        assert len(picks) == 4
        check_schedule(past + picks)
    conv = baseline_conventional(c, 3, 3, past=past)
    assert [t.t_start for t in conv] == [3, 6, 9] and all(t.tau == 3 for t in conv)


def test_feasible_blocks_overlap_and_past():
    c = [StagnationTest(3, 3), StagnationTest(4, 1), StagnationTest(6, 1), StagnationTest(1, 1)]
    ok = feasible(c, [StagnationTest(3, 3)], now=2)
    assert list(ok) == [False, False, True, False]


@pytest.mark.parametrize("objective", ["eig", "history_var"])
def test_history_objectives_plan_within_budget(ens, objective):
    rng = np.random.default_rng(5)
    obs, _ = _truth_obs(ens, 30, 30, [StagnationTest(0, 3)], rng)
    update(ens, obs, SIGMA)
    d = Designer(ens, StagnationTest(57, 3), SIGMA, DL, n_particles=300, n_futures=60, seed=1, objective=objective)
    plan = d.greedy(_cands(), budget=3, now=3)
    assert 1 <= len(plan.steps) <= 3 and plan.unspent >= 0
    check_schedule([StagnationTest(0, 3)] + plan.tests)
    assert all(s.reduction > 0 for s in plan.steps)


def test_clean_pipe_nondetects_not_mismatch():
    e = build_ensemble(GEOM, Prior(), n_phys=60, n_conc=60, seed=2)
    d = update(e, [(StagnationTest(t, 3), None, DL) for t in (0, 4, 8)], SIGMA)
    assert not d.mismatch
    assert any("not proof of absence" in w.lower() for w in d.warnings)


def test_sigma_floor_applied_and_reported(ens):
    d = update(ens, [(StagnationTest(0, 3), 50.0, DL)], 0.01)
    assert d.sigma_used == pytest.approx(0.142)
    assert any("floor" in w for w in d.warnings)


def test_flowing_structure_matches_independent_simulator():
    from src.validation.benchmark import Truth, truth_chain
    e = build_ensemble(GEOM, Prior(), n_phys=4, n_conc=3, seed=4, between="flow")
    sched = [StagnationTest(0, 3), StagnationTest(10, 1), StagnationTest(30, 3)]
    U = e.unit_predict(sched)
    for p in range(4):
        D, K, T = e.phys[p]
        ch = truth_chain(Truth(D, K, T, 1.0, GEOM, "sink", "held", SIGMA, "x", "flow"), sched)
        np.testing.assert_allclose(U[p], [ch[t] for t in sched], rtol=0.03)  # 30 vs 40 cells (grid error, also present when stagnant)
    stag = build_ensemble(GEOM, Prior(), n_phys=4, n_conc=3, seed=4).unit_predict(sched)
    assert np.all(U[:, 1:] < stag[:, 1:])  # flowing use depletes the wall faster


def test_structural_ensemble_weights_and_warning():
    from src.inference.ensemble import build_structural_ensemble, structure_posterior
    e = build_structural_ensemble(GEOM, Prior(), n_phys_per=40, n_conc=40, seed=1)
    sp = structure_posterior(e)
    assert len(sp) == 7 and abs(sum(sp.values()) - 1) < 1e-9
    # data from a flowing-use pipe: the flowing structure should gain weight
    f = build_ensemble(GEOM, Prior(), n_phys=2, n_conc=2, seed=9, between="flow")
    sched = [StagnationTest(0, 3), StagnationTest(9, 3), StagnationTest(20, 3), StagnationTest(35, 3)]
    y = f.unit_predict(sched)[0] * 2000.0
    update(e, [(t, float(v), DL) for t, v in zip(sched, y)], SIGMA)
    sp = structure_posterior(e)
    assert max(sp, key=sp.get).startswith("flowing")


def test_designer_applies_sigma_floor_and_qoi_floor(ens):
    d = Designer(ens, StagnationTest(57, 3), 0.01, DL, n_particles=200, n_futures=30, seed=1)
    assert d.sigma == pytest.approx(0.142)
    assert d.qoi_floor_log == pytest.approx(np.log(0.05))


def test_few_detects_warn_model_check_not_possible(ens):
    d = update(ens, [(StagnationTest(0, 3), 50.0, DL), (StagnationTest(4, 3), 20.0, DL)], SIGMA)
    assert any("cannot be detected" in w for w in d.warnings)


def test_continuous_wall_factor_drawn_and_nominal_by_default():
    e = build_ensemble(GEOM, Prior(), n_phys=40, n_conc=8, seed=5, wall_factor_range=(0.25, 3.0))
    assert e.wall_factor.shape == (40,)
    assert e.wall_factor.min() >= 0.25 and e.wall_factor.max() <= 3.0
    assert np.ptp(e.wall_factor) > 1.0  # a continuum, not a point value
    assert np.allclose(build_ensemble(GEOM, Prior(), n_phys=10, n_conc=4, seed=5).wall_factor, 1.0)


def test_continuous_wall_factor_rejects_bad_range():
    for bad in ((0.0, 1.0), (2.0, 1.0), (float("nan"), 1.0)):
        with pytest.raises(ValueError):
            build_ensemble(GEOM, Prior(), n_phys=6, n_conc=4, seed=0, wall_factor_range=bad)


def test_wall_thickness_changes_the_forecast():
    """The drawn wall must reach the physics: a thin and a thick wall cannot give the same forecast."""
    q, obs = StagnationTest(57.0, 3.0), [(StagnationTest(0.0, 3.0), 5.0, DL)]
    med = {}
    for factor in (0.4, 2.5):
        e = build_ensemble(GEOM, Prior(), n_phys=60, n_conc=30, seed=7, wall_factor_range=(factor, factor))
        update(e, obs, SIGMA)
        med[factor] = predictive_summary(e, q, qs=(0.5,))["quantiles"][0.5]
    assert abs(np.log(med[2.5] / med[0.4])) > 0.02


def test_continuous_wall_structure_member():
    e = build_structural_ensemble(GEOM, Prior(), structures=CONTINUOUS_WALL_STRUCTURES, n_phys_per=8, n_conc=6,
                                  seed=0)
    sp = structure_posterior(e)
    assert len(sp) == len(CONTINUOUS_WALL_STRUCTURES)
    assert e.wall_factor.size == e.n_phys
    assert np.allclose(e.wall_factor[e.struct == 0], 1.0)  # the fixed members still use the nominal wall
    assert np.ptp(e.wall_factor[e.struct == len(CONTINUOUS_WALL_STRUCTURES) - 1]) > 1.0


def test_flow_fraction_endpoints_match_stagnant_and_flow():
    """Optional fractional flowing use: f=0 is exactly stagnant and f=1 is exactly full-gap flow."""
    from copy import copy
    sched = [StagnationTest(0, 3), StagnationTest(10, 1), StagnationTest(30, 3)]
    stag = build_ensemble(GEOM, Prior(), n_phys=4, n_conc=3, seed=4)
    flow = build_ensemble(GEOM, Prior(), n_phys=4, n_conc=3, seed=4, between="flow")
    assert stag.flow_frac is None and stag.flow_order == "first"  # defaults unchanged

    def with_frac(ens, f, order):
        e = copy(ens)
        e.flow = None
        e.flow_frac = np.full(e.n_phys, float(f))
        e.flow_order = order
        return e

    p_stag = stag.unit_predict(sched)
    p_flow = flow.unit_predict(sched)
    for order in ("first", "last"):
        np.testing.assert_allclose(with_frac(stag, 0.0, order).unit_predict(sched), p_stag, rtol=1e-12)
        np.testing.assert_allclose(with_frac(flow, 1.0, order).unit_predict(sched), p_flow, rtol=1e-12)
    # a half-flowing gap depends on whether flow is first or last
    a = with_frac(stag, 0.5, "first").unit_predict(sched)
    b = with_frac(stag, 0.5, "last").unit_predict(sched)
    assert np.max(np.abs(a - b) / np.maximum(p_stag, 1e-30)) > 0.01


def test_flow_fraction_matches_independent_simulator():
    """The fractional-flow draw f is applied at the end of each gap: stagnant (1-f)dt, then flow f*dt."""
    from src.inference.ensemble import build_ensemble as be
    e = be(GEOM, Prior(), n_phys=4, n_conc=3, seed=4, flow_fraction_range=(0.0, 1.0), flow_order="last")
    assert e.flow is None and e.flow_frac is not None and e.flow_frac.size == 4
    assert 0 <= e.flow_frac.min() < e.flow_frac.max() <= 1
    sched = [StagnationTest(0, 3), StagnationTest(10, 1), StagnationTest(30, 3)]
    U = e.unit_predict(sched)
    D, K, T = e.phys[0]
    f = float(e.flow_frac[0])
    m = WallModel(GEOM, cm2s_to_cm2day(D), K, n_cells=30, grid_stretch=1.5, outer_bc="sink")
    s = PipeState(m)
    s.expose(1.0, T)
    s.flush()
    t, ref = 0.0, []
    for x in sched:
        if x.t_start > t:
            gap = x.t_start - t
            if gap * (1 - f) > 0:
                s.stagnate(gap * (1 - f))
            if gap * f > 0:
                s.expose(0.0, gap * f)
        s.flush()
        s.stagnate(x.tau)
        ref.append(s.Cw)
        t = x.t_sample
    np.testing.assert_allclose(U[0], ref, rtol=1e-4)


def test_flow_fraction_validation_and_structural_mixture():
    for bad in ((-0.1, 0.5), (0.2, 0.1), (0.0, 1.1), (float("nan"), 1.0)):
        with pytest.raises(ValueError, match="flow_fraction_range"):
            build_ensemble(GEOM, Prior(), n_phys=6, n_conc=4, seed=0, flow_fraction_range=bad)
    with pytest.raises(ValueError, match="cannot be combined"):
        build_ensemble(GEOM, Prior(), n_phys=6, n_conc=4, seed=0, between="flow", flow_fraction_range=(0.0, 1.0))
    with pytest.raises(ValueError, match="flow_order"):
        build_ensemble(GEOM, Prior(), n_phys=6, n_conc=4, seed=0, flow_order="middle")
    stag = dict(name="stagnant gaps", mode="held", outer_bc="sink", wall_factor=1.0)
    full = dict(name="full-gap flow", mode="held", outer_bc="sink", wall_factor=1.0, between="flow")
    part = dict(name="partial flow fraction", mode="held", outer_bc="sink", wall_factor=1.0,
                flow_fraction_range=(0.0, 1.0), flow_order="last")
    e = build_structural_ensemble(GEOM, Prior(), structures=[stag, full, part], n_phys_per=8, n_conc=6, seed=3)
    assert e.n_phys == 24 and e.struct is not None and len(structure_posterior(e)) == 3
    assert e.flow is None and e.flow_frac is not None and e.flow_order == "last"
    assert np.all(e.flow_frac[e.struct == 0] == 0.0) and np.all(e.flow_frac[e.struct == 1] == 1.0)
    fp = e.flow_frac[e.struct == 2]
    assert fp.min() >= 0 and fp.max() <= 1 and np.ptp(fp) > 0.2
    pred = e.unit_predict([StagnationTest(0, 3), StagnationTest(10, 3)])
    assert np.all(np.isfinite(pred)) and pred.shape == (24, 2)


def test_flow_ramp_validation_and_structural_mixture():
    """Steady ramp: validation, slope=0 equals constant fraction, clipping, and mixed-order structural members."""
    with pytest.raises(ValueError, match="requires flow_fraction_range"):
        build_ensemble(GEOM, Prior(), n_phys=6, n_conc=4, seed=0, flow_slope_range=(0.0, 0.2))
    for bad in ((0.2, 0.1), (float("nan"), 0.2), (0.0, float("inf"))):
        with pytest.raises(ValueError, match="flow_slope_range"):
            build_ensemble(GEOM, Prior(), n_phys=6, n_conc=4, seed=0, flow_fraction_range=(0.0, 0.3),
                           flow_slope_range=bad)
    from copy import copy
    sched = [StagnationTest(0, 3), StagnationTest(10, 1), StagnationTest(30, 3)]
    zero = build_ensemble(GEOM, Prior(), n_phys=8, n_conc=4, seed=4, flow_fraction_range=(0.0, 0.8),
                          flow_slope_range=(0.0, 0.0), flow_order="first")
    assert np.all(zero.flow_slope == 0.0)
    u_zero = zero.unit_predict(sched)
    zero.flow_slope = None  # constant-fraction branch
    np.testing.assert_allclose(zero.unit_predict(sched), u_zero, rtol=1e-12)
    # clipping: a full start + slope stays at full flow (same draws)
    sat = build_ensemble(GEOM, Prior(), n_phys=6, n_conc=3, seed=4, flow_fraction_range=(1.0, 1.0),
                         flow_slope_range=(0.05, 0.05), flow_order="first")
    full = copy(sat)
    full.flow_frac = full.flow_slope = None
    full.flow = np.ones(sat.n_phys, bool)
    np.testing.assert_allclose(sat.unit_predict(sched), full.unit_predict(sched), rtol=1e-12)
    stag = dict(name="stagnant gaps", mode="held", outer_bc="sink", wall_factor=1.0)
    flow = dict(name="full-gap flow", mode="held", outer_bc="sink", wall_factor=1.0, between="flow")
    part = dict(name="partial flow fraction", mode="held", outer_bc="sink", wall_factor=1.0,
                flow_fraction_range=(0.0, 1.0), flow_order="last")
    ramp = dict(name="steady rising ramp", mode="held", outer_bc="sink", wall_factor=1.0,
                flow_fraction_range=(0.0, 0.3), flow_slope_range=(0.05, 0.28), flow_order="first")
    e = build_structural_ensemble(GEOM, Prior(), structures=[stag, flow, part, ramp], n_phys_per=8, n_conc=6, seed=3)
    assert e.n_phys == 32 and e.struct is not None and len(structure_posterior(e)) == 4
    assert e.flow is None and e.flow_slope is not None and e.flow_order_last is not None
    assert np.all(e.flow_slope[e.struct != 3] == 0.0)
    assert e.flow_slope[e.struct == 3].min() >= 0.05 and e.flow_slope[e.struct == 3].max() <= 0.28
    assert e.flow_frac[e.struct == 3].min() >= 0.0 and e.flow_frac[e.struct == 3].max() <= 0.3
    assert np.array_equal(e.flow_order_last, e.struct == 2)  # partial member last, ramp member first
    pred = e.unit_predict([StagnationTest(0, 3), StagnationTest(12, 3)])
    assert np.all(np.isfinite(pred)) and pred.shape == (32, 2)
    # optional unbalanced structure prior weights (default equal when None)
    assert e.log_prior_phys is None
    with pytest.raises(ValueError, match="structure_weights"):
        build_structural_ensemble(GEOM, Prior(), structures=[stag, flow, part, ramp], n_phys_per=4,
                                  n_conc=4, seed=3, structure_weights=(1.0, 1.0, 1.0))
    for bad in ((1.0, 1.0, 1.0, 0.0), (1.0, 1.0, 1.0, -1.0), (1.0, 1.0, 1.0, float("nan"))):
        with pytest.raises(ValueError, match="structure_weights"):
            build_structural_ensemble(GEOM, Prior(), structures=[stag, flow, part, ramp], n_phys_per=4,
                                      n_conc=4, seed=3, structure_weights=bad)
    e2 = build_structural_ensemble(GEOM, Prior(), structures=[stag, flow, part, ramp], n_phys_per=8,
                                   n_conc=6, seed=3, structure_weights=(1.0, 1.0, 1.0, 3.0))
    sp = structure_posterior(e2)
    assert list(sp.values()) == pytest.approx([1 / 6, 1 / 6, 1 / 6, 0.5])
    assert e2.log_w.shape == (32, 6) and e2.log_prior_phys.shape == (32,)
    assert np.allclose(e2.log_prior_phys[e2.struct == 3], np.log(0.5) - np.log(1 / 6) + e2.log_prior_phys[e2.struct == 0])


def test_flow_ramp_matches_independent_simulator():
    """A ramp draw: fraction clip(f0 + slope*i, 0, 1), flow first then stagnant in each positive gap."""
    e = build_ensemble(GEOM, Prior(), n_phys=4, n_conc=3, seed=4, flow_fraction_range=(0.0, 0.3),
                       flow_slope_range=(0.05, 0.28), flow_order="first")
    sched = [StagnationTest(0, 3), StagnationTest(10, 1), StagnationTest(15, 1), StagnationTest(24, 2)]
    U = e.unit_predict(sched)
    D, K, T = e.phys[0]
    f0, sl = float(e.flow_frac[0]), float(e.flow_slope[0])
    m = WallModel(GEOM, cm2s_to_cm2day(D), K, n_cells=30, grid_stretch=1.5, outer_bc="sink")
    s = PipeState(m)
    s.expose(1.0, T)
    s.flush()
    t, gi, ref = 0.0, 0, []
    for x in sched:
        if x.t_start > t:
            gap = x.t_start - t
            f = min(1.0, max(0.0, f0 + sl * gi))
            if gap * f > 0:
                s.expose(0.0, gap * f)
            if gap * (1 - f) > 0:
                s.stagnate(gap * (1 - f))
            gi += 1
        s.flush()
        s.stagnate(x.tau)
        ref.append(s.Cw)
        t = x.t_sample
    np.testing.assert_allclose(U[0], ref, rtol=1e-4)
