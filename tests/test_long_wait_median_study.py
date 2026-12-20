"""Hold the long-wait median finding: the seed 0 low middle is ensemble sampling noise, not physics.

The study in results/long_wait_median_study.md shows:
  * the app physics at the true values matches the plain finite-difference answer;
  * default seed 0 is a low draw at 2000 h on the thin wall;
  * the median over many seeds at 2000 h is not low;
  * the existing larger-history-ensemble option moves default seed 0 closer to the plain answer.
"""
from __future__ import annotations

import numpy as np

from src.inference.ensemble import StagnationTest, update, weighted_quantiles
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day
from tests.test_independent_fd_check import CASES, plain_fd_result


def _thin_plain_and_obs():
    case = CASES["thin_wall"]
    base = plain_fd_result(case, 80, 0.00125)
    plain = float(plain_fd_result(case, 80, 0.00125, 2000 / 24.0)["forecast"])
    tests = [StagnationTest(float(a), float(b)) for a, b in case["schedule"]]
    obs = [(t, float(v), 0.1) for t, v in zip(tests, base["observations"])]
    return case, plain, tests, obs


def test_long_wait_seed_noise_is_not_a_physics_bias():
    from webapp import service as S

    case, plain, tests, obs = _thin_plain_and_obs()
    q50s = []
    for seed in range(20):
        ens = S._copy_ens(S._custom_ensemble(case["ri"], case["wall"], 300, seed, False, 90))
        update(ens, obs, S.SIGMA, executed=tests)
        qoi = StagnationTest(case["forecast_day"], 2000 / 24.0)
        uq = ens.unit_predict(tests + [qoi])[:, -1]
        p = uq[:, None] * ens.conc[None, :]
        q50s.append(float(weighted_quantiles(p, ens.weights(), [0.5])[0]))
    seed0_gap = 100.0 * (q50s[0] - plain) / plain
    median_gap = 100.0 * (float(np.median(q50s)) - plain) / plain
    assert seed0_gap < -15.0, (seed0_gap, q50s[0], plain)
    assert median_gap > -2.0, (median_gap, q50s, plain)
    assert max(q50s) - min(q50s) > 0.25, (q50s, plain)
    # The app's own large-ensemble option at seed 0 is closer to the plain answer.
    obs_tuples = [(t.t_start, t.tau, v, dl) for t, v, dl in obs]
    q0, q50, _ = S._forecast_q((case["ri"], case["wall"]), obs_tuples, [True] * len(obs_tuples),
                               case["forecast_day"], 300, 0, large=True, forecast_stagnation_hours=2000)
    large_gap = 100.0 * (q50 - plain) / plain
    assert abs(large_gap) < 5.0, (large_gap, q50, plain)
    assert abs(large_gap) < abs(seed0_gap), (large_gap, seed0_gap)


def test_app_physics_at_truth_matches_plain_fd_at_long_wait():
    case, plain, _, _ = _thin_plain_and_obs()
    state = PipeState(WallModel(PipeGeometry(case["ri"], case["wall"]), cm2s_to_cm2day(2.3e-9), 24.0,
                                n_cells=30, grid_stretch=1.5, outer_bc="sink"))
    state.expose(30.0, 21.0)
    state.flush()
    now = 0.0
    for a, b in case["schedule"]:
        if a > now:
            state.stagnate(a - now)
        state.flush()
        state.stagnate(b)
        now = a + b
    if case["forecast_day"] > now:
        state.stagnate(case["forecast_day"] - now)
    state.flush()
    state.stagnate(2000 / 24.0)
    gap_pct = 100.0 * (state.Cw - plain) / plain
    assert abs(gap_pct) < 0.1, (gap_pct, state.Cw, plain)
