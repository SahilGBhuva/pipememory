"""Physics verification tests for src/physics/pipe_wall.py.

Parameters are physically plausible for a small polymer service line:
inner radius 0.8 cm, wall 0.2 cm, D in 1e-10..1e-8 cm^2/s, K in 10..100.
"""
from __future__ import annotations

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from src.physics.pipe_wall import (
    PipeGeometry,
    PipeState,
    WallModel,
    cm2s_to_cm2day,
    equilibrium_Cw,
    simulate_history,
)

RI = 0.8
WALL = 0.2
GEOM = PipeGeometry(RI, WALL)


def make_model(D_cm2_s=1e-9, K=30.0, n_cells=40, k_loss=0.0, stretch=1.0, outer_bc="noflux"):
    # Closed-system tests use a sealed outer wall; sink-specific tests pass outer_bc="sink".
    return WallModel(
        GEOM,
        cm2s_to_cm2day(D_cm2_s),
        K,
        n_cells=n_cells,
        k_loss_per_day=k_loss,
        grid_stretch=stretch,
        outer_bc=outer_bc,
    )


def ledger_residual(s: PipeState) -> float:
    lhs = s.mass_added - s.mass_removed - s.mass_lost
    scale = max(abs(s.mass_added), abs(s.total_mass()), 1e-300)
    return abs(lhs - s.total_mass()) / scale


COMPLEX_HISTORY = [
    ("expose", 2.0, 14.0),
    ("stagnate", 0.5),
    ("sample_flush",),
    ("stagnate", 3.0),
    ("sample",),
    ("fill", 0.7),
    ("stagnate", 10.0),
    ("sample_flush",),
    ("expose", 0.3, 2.0),
    ("flush",),
    ("stagnate", 0.25),
    ("sample_flush",),
    ("stagnate", 40.0),
    ("sample",),
]


# --------------------------------------------------------------------------
# Mass conservation
# --------------------------------------------------------------------------
@pytest.mark.parametrize("D", [1e-10, 1e-9, 1e-8])
@pytest.mark.parametrize("K", [10.0, 100.0])
@pytest.mark.parametrize("stretch", [1.0, 2.0])
def test_mass_ledger_closes_complex_history(D, K, stretch):
    m = make_model(D, K, stretch=stretch)
    _, s = simulate_history(m, COMPLEX_HISTORY)
    assert ledger_residual(s) < 1e-10
    # Without loss, the closed-system propagator must conserve mass on its own
    # (mass_lost is only round-off / clipping).
    assert abs(s.mass_lost) < 1e-10 * s.mass_added


def test_ledger_closes_after_every_operation():
    m = make_model(1e-9, 50.0)
    s = PipeState(m)
    ops = [
        lambda: s.expose(1.5, 7.0),
        lambda: s.stagnate(1.0),
        lambda: s.flush(),
        lambda: s.stagnate(2.0),
        lambda: s.fill(0.4),
        lambda: s.stagnate(5.0),
        lambda: s.expose(0.0, 3.0),
        lambda: s.stagnate(0.1),
    ]
    for op in ops:
        op()
        assert ledger_residual(s) < 1e-10


def test_stagnation_conserves_mass_exactly_without_loss():
    m = make_model(1e-9, 30.0)
    s = PipeState(m)
    s.expose(1.0, 20.0)
    s.flush()
    m0 = s.total_mass()
    for dt in [0.01, 0.3, 2.0, 50.0]:
        s.stagnate(dt)
        assert s.total_mass() == pytest.approx(m0, rel=1e-11)


def test_flush_removes_exactly_the_water_mass():
    m = make_model(1e-9, 30.0)
    s = PipeState(m)
    s.expose(1.0, 5.0)
    s.stagnate(1.0)
    water = s.water_mass()
    wall = s.wall_mass()
    removed0 = s.mass_removed
    s.flush()
    assert s.Cw == 0.0
    assert s.mass_removed - removed0 == pytest.approx(water, rel=1e-14)
    assert s.wall_mass() == wall  # wall untouched by flushing


@pytest.mark.parametrize("k_loss", [0.05, 1.0])
def test_first_order_loss_accounted(k_loss):
    m = make_model(1e-9, 30.0, k_loss=k_loss)
    _, s = simulate_history(m, COMPLEX_HISTORY)
    assert s.mass_lost > 0
    assert ledger_residual(s) < 1e-10


def test_loss_reduces_samples_relative_to_no_loss():
    hist = [("expose", 1.0, 10.0), ("flush",), ("stagnate", 2.0), ("sample",)]
    s0, _ = simulate_history(make_model(k_loss=0.0), hist)
    s1, st1 = simulate_history(make_model(k_loss=0.5), hist)
    assert 0 < s1[0] < s0[0]
    assert st1.mass_lost > 0


def test_loss_matches_pure_decay_for_water_only():
    # Fill clean wall with dosed water; for very short time the wall uptake is
    # negligible relative to the decay, check exact decay of total via ledger.
    k = 0.2
    m = make_model(1e-10, 10.0, k_loss=k)
    s = PipeState(m)
    s.fill(1.0)
    s.stagnate(5.0)
    # Water lost to decay is bounded above by pure-decay loss (wall uptake
    # shields mass from decay) and the ledger still closes.
    pure_decay_loss = s.d.V_w * (1 - np.exp(-k * 5.0))
    assert 0 < s.mass_lost <= pure_decay_loss * (1 + 1e-12)
    assert ledger_residual(s) < 1e-10


# --------------------------------------------------------------------------
# Nonnegativity over random histories
# --------------------------------------------------------------------------
def _random_history(rng, n_ops=25):
    hist = []
    for _ in range(n_ops):
        r = rng.integers(0, 6)
        if r == 0:
            hist.append(("expose", float(rng.uniform(0, 5)), float(rng.uniform(0, 30))))
        elif r == 1:
            hist.append(("fill", float(rng.uniform(0, 3))))
        elif r == 2:
            hist.append(("flush",))
        elif r == 3:
            hist.append(("stagnate", float(10 ** rng.uniform(-3, 2))))
        elif r == 4:
            hist.append(("sample",))
        else:
            hist.append(("sample_flush",))
    return hist


@pytest.mark.parametrize("seed", range(12))
def test_nonnegativity_and_ledger_random_histories(seed):
    rng = np.random.default_rng(seed)
    D = 10 ** rng.uniform(-10, -8)
    K = rng.uniform(10, 100)
    k_loss = float(rng.choice([0.0, rng.uniform(0, 0.5)]))
    stretch = float(rng.choice([1.0, 1.5, 3.0]))
    m = make_model(D, K, n_cells=int(rng.choice([20, 40, 60])), k_loss=k_loss, stretch=stretch)
    s = PipeState(m)
    samples = []
    for op in _random_history(rng):
        kind = op[0]
        if kind == "expose":
            s.expose(op[1], op[2])
        elif kind == "fill":
            s.fill(op[1])
        elif kind == "flush":
            s.flush()
        elif kind == "stagnate":
            s.stagnate(op[1])
        elif kind == "sample":
            samples.append(s.Cw)
        else:
            samples.append(s.Cw)
            s.flush()
        assert s.Cw >= 0.0
        assert np.all(s.Cp >= 0.0)
        assert np.all(np.isfinite(s.Cp)) and np.isfinite(s.Cw)
        assert ledger_residual(s) < 1e-10
    assert np.all(np.asarray(samples) >= 0.0)


def test_maximum_principle_closed_system():
    # In a closed batch the max of (Cw, Cp/K) can never increase.
    m = make_model(1e-9, 40.0)
    s = PipeState(m)
    s.expose(3.0, 5.0)
    s.fill(0.5)
    peak0 = max(s.Cw, s.Cp.max() / m.K)
    for dt in [0.01, 0.1, 1.0, 10.0]:
        s.stagnate(dt)
        assert max(s.Cw, s.Cp.max() / m.K) <= peak0 * (1 + 1e-10)


# --------------------------------------------------------------------------
# Zero contamination
# --------------------------------------------------------------------------
def test_zero_contamination_gives_exact_zero():
    m = make_model(1e-9, 50.0)
    hist = [
        ("expose", 0.0, 30.0),
        ("stagnate", 5.0),
        ("sample",),
        ("fill", 0.0),
        ("stagnate", 100.0),
        ("sample_flush",),
        ("flush",),
        ("stagnate", 0.5),
        ("sample",),
    ]
    samples, s = simulate_history(m, hist)
    assert np.all(samples == 0.0)
    assert np.all(s.Cp == 0.0)
    assert s.mass_added == 0.0 and s.mass_removed == 0.0 and s.mass_lost == 0.0


# --------------------------------------------------------------------------
# Equilibrium
# --------------------------------------------------------------------------
@pytest.mark.parametrize("K", [10.0, 100.0])
def test_long_stagnation_converges_to_equilibrium(K):
    D = 1e-9
    m = make_model(D, K)
    s = PipeState(m)
    s.expose(1.0, 10.0)
    s.flush()
    expected = equilibrium_Cw(s)
    analytic = s.total_mass() / (np.pi * RI**2 + K * np.pi * ((RI + WALL) ** 2 - RI**2))
    assert expected == pytest.approx(analytic, rel=1e-12)
    # diffusion timescale L^2/D ~ 0.04 / 8.6e-5 ~ 460 d; use ~30 timescales
    s.stagnate(20000.0)
    assert s.Cw == pytest.approx(expected, rel=1e-6)
    assert np.allclose(s.Cp, K * expected, rtol=1e-6)


def test_equilibrium_from_dosed_water_and_clean_wall():
    K = 20.0
    m = make_model(1e-8, K)
    s = PipeState(m)
    s.fill(1.0)
    s.stagnate(5000.0)
    V = np.pi * RI**2
    Vwall = np.pi * ((RI + WALL) ** 2 - RI**2)
    assert s.Cw == pytest.approx(V / (V + K * Vwall), rel=1e-6)


def test_equilibrium_state_is_stationary():
    K = 30.0
    m = make_model(1e-9, K)
    s = PipeState(m, Cw=0.2, Cp=np.full(m.n_cells, K * 0.2))
    s.stagnate(37.0)
    assert s.Cw == pytest.approx(0.2, rel=1e-10)
    assert np.allclose(s.Cp, K * 0.2, rtol=1e-10)


# --------------------------------------------------------------------------
# Spatial convergence
# --------------------------------------------------------------------------
@pytest.mark.parametrize("D", [1e-9, 1e-8])
def test_spatial_convergence(D):
    hist = [("expose", 1.0, 30.0), ("flush",), ("stagnate", 1.0), ("sample_flush",),
            ("stagnate", 8.0), ("sample",)]
    ns = [20, 40, 80, 160]
    vals = np.array([simulate_history(make_model(D, 30.0, n_cells=n), hist)[0] for n in ns])
    for col in range(vals.shape[1]):
        v = vals[:, col]
        d = np.abs(np.diff(v))
        assert d[0] > d[1] > d[2] > 0
        orders = np.log2(d[:-1] / d[1:])
        assert np.all(orders > 1.0), orders
        assert abs(v[1] - v[3]) / abs(v[3]) < 0.02


# --------------------------------------------------------------------------
# Exact-in-time consistency
# --------------------------------------------------------------------------
@pytest.mark.parametrize("a,b", [(0.3, 1.7), (2.0, 5.0), (0.001, 10.0)])
@pytest.mark.parametrize("k_loss", [0.0, 0.1])
def test_stagnation_semigroup(a, b, k_loss):
    m = make_model(1e-9, 30.0, k_loss=k_loss)
    s1 = PipeState(m)
    s1.expose(1.0, 10.0)
    s1.fill(0.2)
    s2 = s1.copy()
    s1.stagnate(a)
    s1.stagnate(b)
    s2.stagnate(a + b)
    assert s1.Cw == pytest.approx(s2.Cw, rel=1e-10, abs=1e-14)
    np.testing.assert_allclose(s1.Cp, s2.Cp, rtol=1e-10, atol=1e-14)
    # mass_lost is a difference of totals: compare at round-off of the total.
    assert s1.mass_lost == pytest.approx(s2.mass_lost, rel=1e-8, abs=1e-12 * s1.mass_added)


def test_exposure_semigroup():
    m = make_model(1e-9, 30.0)
    s1 = PipeState(m)
    s2 = PipeState(m)
    s1.expose(1.0, 4.0)
    s1.expose(1.0, 6.0)
    s2.expose(1.0, 10.0)
    np.testing.assert_allclose(s1.Cp, s2.Cp, rtol=1e-10, atol=1e-14)
    assert ledger_residual(s1) < 1e-10


def test_stagnation_curve_matches_stagnate_and_is_pure():
    m = make_model(1e-9, 30.0)
    s = PipeState(m)
    s.expose(1.0, 10.0)
    s.flush()
    snap = s.copy()
    times = [0.0, 0.5, 1.0, 4.0]
    curve = s.stagnation_curve(times)
    assert s.Cw == snap.Cw and np.array_equal(s.Cp, snap.Cp)
    for t, c in zip(times, curve):
        x = snap.copy()
        x.stagnate(t)
        assert c == pytest.approx(x.Cw, rel=1e-12, abs=1e-15)


# --------------------------------------------------------------------------
# Rebound plausibility
# --------------------------------------------------------------------------
def _rebound(K=30.0, D=1e-9, exp_days=14.0, stag_days=1.0, C_exp=1.0):
    m = make_model(D, K)
    hist = [("expose", C_exp, exp_days), ("flush",), ("stagnate", stag_days), ("sample",)]
    return simulate_history(m, hist)[0][0]


def test_rebound_monotone_for_uniformly_loaded_wall():
    # Saturated (spatially uniform) wall: Cw rises monotonically to equilibrium.
    m = make_model(1e-9, 30.0)
    s = PipeState(m)
    C_exp = 1.0
    s.expose(C_exp, 20000.0)
    s.flush()
    t = np.concatenate([[0.0], np.logspace(-3, 4, 80)])
    c = s.stagnation_curve(t)
    assert c[0] == 0.0
    assert np.all(np.diff(c) >= -1e-9 * C_exp)  # expm round-off at t~1e4 d
    assert np.all(c < C_exp)
    assert np.all(c <= equilibrium_Cw(s) * (1 + 1e-9))
    assert c[-1] == pytest.approx(equilibrium_Cw(s), rel=1e-4)


def test_rebound_partial_penetration_rises_then_relaxes():
    # 14-day exposure loads only ~0.03 cm of a 0.2 cm wall. After a flush the
    # water first rebounds monotonically (until K*Cw matches the near-surface
    # Cp), then the contaminant keeps diffusing into the clean deep wall and
    # Cw relaxes down to the closed-system equilibrium. The overshoot is
    # physical (confirmed by the independent reference below), so the
    # "monotone rise" property only holds up to the peak.
    m = make_model(1e-9, 30.0)
    s = PipeState(m)
    C_exp = 1.0
    s.expose(C_exp, 14.0)
    s.flush()
    t = np.concatenate([[0.0], np.logspace(-3, 4.5, 200)])
    c = s.stagnation_curve(t)
    ipk = int(np.argmax(c))
    assert c[0] == 0.0
    assert 1.0 < t[ipk] < 10.0  # peak after a few days
    assert np.all(np.diff(c[: ipk + 1]) >= -1e-10)  # monotone rise to peak
    assert np.all(np.diff(c[ipk:]) <= 1e-10)  # monotone relaxation after
    assert np.all(c < C_exp)
    assert c[-1] == pytest.approx(equilibrium_Cw(s), rel=1e-3)
    assert c[ipk] > equilibrium_Cw(s)


def test_rebound_increases_with_K():
    r = [_rebound(K=K) for K in (10.0, 30.0, 100.0)]
    assert r[0] < r[1] < r[2]


def test_rebound_increases_with_exposure_duration():
    r = [_rebound(exp_days=d) for d in (1.0, 7.0, 30.0, 180.0)]
    assert all(x < y for x, y in zip(r, r[1:]))


def test_rebound_increases_with_stagnation_duration():
    # Within the rising branch (peak is at ~4 d for the 14-day exposure).
    r = [_rebound(stag_days=d) for d in (0.01, 0.1, 0.5, 1.0, 2.0, 3.0)]
    assert all(x < y for x, y in zip(r, r[1:]))


def test_rebound_linear_in_exposure_concentration():
    a = _rebound(C_exp=1.0)
    b = _rebound(C_exp=3.5)
    assert b == pytest.approx(3.5 * a, rel=1e-10)


# --------------------------------------------------------------------------
# Exposure saturation
# --------------------------------------------------------------------------
@pytest.mark.parametrize("K", [10.0, 100.0])
def test_long_exposure_saturates_wall(K):
    C_exp = 2.0
    m = make_model(1e-9, K)
    s = PipeState(m)
    s.expose(C_exp, 20000.0)
    np.testing.assert_allclose(s.Cp, K * C_exp, rtol=1e-6)
    assert s.Cw == C_exp
    assert ledger_residual(s) < 1e-10


def test_exposure_profile_decreases_into_wall():
    m = make_model(1e-9, 30.0)
    s = PipeState(m)
    s.expose(1.0, 10.0)
    assert np.all(np.diff(s.Cp) <= 0)
    assert s.Cp[0] < 30.0 * 1.0
    assert s.Cp[0] > 0


# --------------------------------------------------------------------------
# Independent reference solution (vertex-centred FD + BDF)
# --------------------------------------------------------------------------
def _reference_vertex_fd(D_day, K, M, history, k_loss=0.0):
    """Independent vertex-centred finite-difference model.

    Nodes r_k = ri + k h, k = 0..M. Node 0 sits on the inner surface where
    Cp0 = K Cw (local equilibrium); its half control volume is lumped into the
    water storage. Outer node has a half control volume and a no-flux face.
    Time integration with scipy solve_ivp(BDF), tight tolerances.
    """
    ri, ro = RI, RI + WALL
    h = (ro - ri) / M
    r = ri + h * np.arange(M + 1)
    rf = 0.5 * (r[:-1] + r[1:])  # face radii between nodes
    cv = np.empty(M + 1)
    cv[0] = np.pi * (rf[0] ** 2 - ri**2)
    cv[1:M] = np.pi * (rf[1:] ** 2 - rf[:-1] ** 2)
    cv[M] = np.pi * (ro**2 - rf[-1] ** 2)
    Vw = np.pi * ri**2
    G = D_day * 2 * np.pi * rf / h  # conductances between node k and k+1

    def flux_div(c):
        f = G * (c[1:] - c[:-1])  # flux from k+1 into k
        div = np.zeros_like(c)
        div[:-1] += f
        div[1:] -= f
        return div

    def rhs_stag(t, y):
        # y = [Cw, C1..CM]
        c = np.concatenate([[K * y[0]], y[1:]])
        div = flux_div(c)
        dCw = (div[0] - k_loss * Vw * y[0]) / (Vw + K * cv[0])
        return np.concatenate([[dCw], div[1:] / cv[1:]])

    def rhs_exp(t, y, Cexp):
        c = np.concatenate([[K * Cexp], y])
        return flux_div(c)[1:] / cv[1:]

    Cw = 0.0
    Cp = np.zeros(M)
    out = []
    from scipy.sparse import diags

    def tri(n):
        return diags([np.ones(n - 1), np.ones(n), np.ones(n - 1)], [-1, 0, 1])

    kw = dict(method="BDF", rtol=1e-10, atol=1e-13)
    for op in history:
        if op[0] == "expose":
            sol = solve_ivp(rhs_exp, (0, op[2]), Cp, args=(op[1],),
                            jac_sparsity=tri(M), **kw)
            Cp = sol.y[:, -1]
            Cw = op[1]
        elif op[0] == "flush":
            Cw = 0.0
        elif op[0] == "stagnate":
            sol = solve_ivp(rhs_stag, (0, op[1]), np.concatenate([[Cw], Cp]),
                            jac_sparsity=tri(M + 1), **kw)
            Cw, Cp = sol.y[0, -1], sol.y[1:, -1]
        elif op[0] == "sample":
            out.append(Cw)
    return np.array(out)


@pytest.mark.parametrize(
    "D,K,k_loss",
    [(1e-9, 30.0, 0.0), (5e-9, 80.0, 0.0), (1e-9, 30.0, 0.2)],
)
def test_agrees_with_independent_reference(D, K, k_loss):
    hist = [
        ("expose", 1.0, 21.0),
        ("flush",),
        ("stagnate", 0.5),
        ("sample",),
        ("flush",),
        ("stagnate", 6.0),
        ("sample",),
    ]
    Dd = cm2s_to_cm2day(D)
    r1 = _reference_vertex_fd(Dd, K, 200, hist, k_loss=k_loss)
    r2 = _reference_vertex_fd(Dd, K, 400, hist, k_loss=k_loss)
    r4 = _reference_vertex_fd(Dd, K, 800, hist, k_loss=k_loss)
    # The reference converges (empirically ~first order on these steep
    # early-time profiles); estimate its order and Richardson-extrapolate.
    p = np.log2(np.abs(r2 - r1) / np.abs(r4 - r2))
    assert np.all(p > 0.8), p
    ref = r4 + (r4 - r2) / (2.0 ** p - 1.0)
    got, _ = simulate_history(make_model(D, K, n_cells=80, k_loss=k_loss), hist)
    assert np.all(ref > 0)
    np.testing.assert_allclose(got, ref, rtol=0.01)
    # Even the raw fine reference (no extrapolation) is within 2%.
    np.testing.assert_allclose(got, r4, rtol=0.02)


def test_matches_bdf_on_same_semidiscrete_system():
    # Checks the matrix-exponential time integration against BDF on A_stag.
    m = make_model(1e-9, 30.0)
    s = PipeState(m)
    s.expose(1.0, 10.0)
    s.flush()
    x0 = np.concatenate([[s.Cw], s.Cp, [0.0]])  # last state: cumulative loss accumulator
    A = s.d.A_stag
    sol = solve_ivp(lambda t, y: A @ y, (0, 3.0), x0, method="BDF",
                    jac=A, rtol=1e-10, atol=1e-14)
    s.stagnate(3.0)
    assert s.Cw == pytest.approx(sol.y[0, -1], rel=1e-6)
    np.testing.assert_allclose(s.Cp, sol.y[1:-1, -1], rtol=1e-5, atol=1e-10)


# --------------------------------------------------------------------------
# Invalid inputs
# --------------------------------------------------------------------------
@pytest.mark.parametrize("ri,w", [(-0.8, 0.2), (0.0, 0.2), (0.8, -0.2), (0.8, 0.0)])
def test_invalid_geometry(ri, w):
    with pytest.raises(ValueError):
        PipeGeometry(ri, w)


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(D_cm2_day=-1e-4, K=30.0),
        dict(D_cm2_day=0.0, K=30.0),
        dict(D_cm2_day=1e-4, K=-30.0),
        dict(D_cm2_day=1e-4, K=0.0),
        dict(D_cm2_day=1e-4, K=30.0, n_cells=2),
        dict(D_cm2_day=1e-4, K=30.0, k_loss_per_day=-0.1),
    ],
)
def test_invalid_model(kwargs):
    with pytest.raises(ValueError):
        WallModel(GEOM, **kwargs)


def test_invalid_operations():
    m = make_model()
    s = PipeState(m)
    with pytest.raises(ValueError):
        s.stagnate(-1.0)
    with pytest.raises(ValueError):
        s.expose(-1.0, 1.0)
    with pytest.raises(ValueError):
        s.expose(1.0, -1.0)
    with pytest.raises(ValueError):
        s.fill(-0.5)
    with pytest.raises(ValueError):
        simulate_history(m, [("stagnate", -2.0)])
    with pytest.raises(ValueError):
        simulate_history(m, [("expose", -1.0, 1.0)])
    with pytest.raises(ValueError):
        simulate_history(m, [("fill", -1.0)])
    with pytest.raises(ValueError, match="Unknown operation"):
        simulate_history(m, [("flush",), ("boil", 3.0)])


def test_failed_operation_does_not_corrupt_state():
    m = make_model()
    s = PipeState(m)
    s.expose(1.0, 5.0)
    snap = s.copy()
    for bad in (lambda: s.stagnate(-1.0), lambda: s.fill(-1.0), lambda: s.expose(-1.0, 1.0)):
        with pytest.raises(ValueError):
            bad()
        assert s.Cw == snap.Cw and np.array_equal(s.Cp, snap.Cp)
        assert s.mass_added == snap.mass_added and s.mass_removed == snap.mass_removed


# --------------------------------------------------------------------------
# Outer-sink boundary (Haupert et al. 2023 default)
# --------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["batch", "held"])
def test_sink_ledger_closes_and_loses_mass(mode):
    m = make_model(2e-9, 24.0, outer_bc="sink")
    s = PipeState(m)
    if mode == "batch":
        s.expose_batch(300.0, 14.0)
    else:
        s.expose(300.0, 14.0)
    for d in (1, 1, 3, 1, 1):
        s.flush()
        s.stagnate(d)
        assert ledger_residual(s) < 1e-10
    assert s.mass_lost > 0
    assert s.Cw >= 0 and np.all(s.Cp >= 0)


def test_sink_eventually_empties_wall():
    m = make_model(5e-9, 24.0, outer_bc="sink")
    s = PipeState(m)
    s.expose_batch(100.0, 14.0)
    s.flush()
    s.stagnate(20000.0)
    assert s.total_mass() < 1e-6 * s.mass_added


def test_sink_rebound_below_noflux_rebound():
    def run(bc):
        s = PipeState(make_model(2e-9, 24.0, outer_bc=bc))
        s.expose_batch(100.0, 14.0)
        s.flush()
        s.stagnate(3.0)
        return s.Cw
    assert run("sink") <= run("noflux") + 1e-12


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_nonfinite_inputs_rejected(bad):
    with pytest.raises(ValueError):
        WallModel(GEOM, bad, 24.0)
    s = PipeState(make_model())
    with pytest.raises(ValueError):
        s.stagnate(float("nan"))
    with pytest.raises(ValueError):
        s.fill(float("nan"))
