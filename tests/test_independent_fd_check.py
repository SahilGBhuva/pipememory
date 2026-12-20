"""Independent finite-difference check of the app's forecast answer.

The solver in this file is deliberately written from the textbook equations
and does not import any application code.  It uses a vertex-centred explicit
finite-difference scheme on the pipe cross-section:

  * radial diffusion in the wall, dC/dt = D (d2C/dr2 + (1/r) dC/dr),
  * C = 0 at the outer wall (ventilated pipe),
  * C(inner wall) = K * Cw and a mass balance for the well-mixed water,
  * no decay (k_loss = 0).

A known held exposure at 30 ug/L (21 days, or 5 days in the short-exposure
case) gives a known starting wall amount.  The pipe is then flushed and held
stagnant through the test schedule; each test is one no-decay stagnation
period.  Synthetic observations from this independent solution are given to
the app, and the app's day-forecast median and 90% range are compared with the
plain finite-difference answer.  The app's forecast wait is swept from 24 h
to 2000 h; the long-stagnation case uses a 14-day stagnation test in the
observed history before that forecast.

Each case's convergence table halves both the radial step and the time step
twice: N = 20, 40, 80 nodes and dt = 0.005, 0.0025, 0.00125 days.  The scheme
is explicit, so every step is well inside its stability limit.
"""
from __future__ import annotations

import math

import numpy as np
import pytest


D_CM2_S = 2.3e-9
D_CM2_DAY = D_CM2_S * 86400.0
K = 24.0
C_EXP = 30.0          # ug/L; known contaminated-water concentration
T_EXP = 21.0          # days; default known held-exposure duration
TARGET_TAU = 3.0      # days; default forecast test is a 72-h stagnation

# The three requested cases.  Each schedule is (flush day, stagnation days).
# The last entry is the app forecast test that starts at forecast_day.
CASES = {
    "thin_wall": dict(
        ri=0.794, wall=0.160,
        schedule=[(0.0, 3.0), (4.0, 1.0), (8.0, 3.0), (12.0, 2.0), (16.0, 3.0)],
        forecast_day=30.0,
    ),
    "thick_wall": dict(
        ri=1.028, wall=0.500,
        schedule=[(0.0, 3.0), (4.0, 1.0), (8.0, 3.0), (12.0, 2.0), (16.0, 3.0)],
        forecast_day=30.0,
    ),
    "short_exposure": dict(
        ri=1.028, wall=0.308, T_exp=5.0,
        schedule=[(0.0, 3.0), (4.0, 1.0), (8.0, 3.0), (12.0, 2.0), (16.0, 3.0)],
        forecast_day=30.0,
    ),
    "long_stagnation": dict(
        ri=1.028, wall=0.308,
        schedule=[(0.0, 14.0), (20.0, 1.0), (24.0, 3.0), (28.0, 2.0), (32.0, 3.0)],
        forecast_day=45.0,
    ),
}

LEVELS = ((20, 0.005), (40, 0.0025), (80, 0.00125))


def _wall_update(Cp, D, h, dt, ri, inner_value):
    """One explicit step for the interior wall nodes."""
    r = ri + h * np.arange(1, len(Cp) - 1)
    Cp[1:-1] += dt * D * (
        (Cp[2:] - 2.0 * Cp[1:-1] + Cp[:-2]) / (h * h)
        + (Cp[2:] - Cp[:-2]) / (2.0 * h * r)
    )
    Cp[0] = inner_value
    Cp[-1] = 0.0


def _steps(days, dt):
    n = int(round(days / dt))
    # 2000 h is 250/3 days, so the last step can be a small fraction of dt.
    assert abs(n * dt - days) < 1e-3 * max(1.0, days), (days, dt)
    return n


def _expose_held(ri, wall, n, dt, T_exp=T_EXP):
    """Load the wall by a held 30 ug/L exposure for T_exp days, then flush."""
    h = wall / n
    Cp = np.zeros(n + 1)
    Cp[0] = K * C_EXP
    Cp[-1] = 0.0
    for _ in range(_steps(T_exp, dt)):
        _wall_update(Cp, D_CM2_DAY, h, dt, ri, K * C_EXP)
    # Flush the contaminated water and reset the inner surface to clean water.
    Cp[0] = 0.0
    return Cp


def _stagnate(Cp, Cw, ri, h, dt, days):
    """Advance a stagnant, well-mixed water column and the wall."""
    nsteps = _steps(days, dt)
    for _ in range(nsteps):
        Cp[0] = K * Cw
        # Second-order one-sided derivative at the inner wall.
        dCp_dr = (-3.0 * Cp[0] + 4.0 * Cp[1] - Cp[2]) / (2.0 * h)
        dCw = (2.0 * D_CM2_DAY / ri) * dCp_dr
        _wall_update(Cp, D_CM2_DAY, h, dt, ri, K * Cw)
        Cw += dt * dCw
        Cp[0] = K * Cw
    return Cw


def plain_fd_result(case, n, dt, target_tau=TARGET_TAU):
    """Plain finite-difference answer (observations and forecast) for a case."""
    ri, wall = case["ri"], case["wall"]
    h = wall / n
    Cp = _expose_held(ri, wall, n, dt, case.get("T_exp", T_EXP))
    now = 0.0
    Cw = 0.0
    observations = []
    for t_start, tau in case["schedule"]:
        # The line is stagnant between tests, with the previous water present.
        if t_start > now:
            Cw = _stagnate(Cp, Cw, ri, h, dt, t_start - now)
        # Flush at the start of each test; clean water fills the pipe.
        Cw = 0.0
        Cp[0] = 0.0
        Cw = _stagnate(Cp, Cw, ri, h, dt, tau)
        observations.append(Cw)
        now = t_start + tau
    # Idle stagnant period until the forecast test starts, then its flush/test.
    if case["forecast_day"] > now:
        Cw = _stagnate(Cp, Cw, ri, h, dt, case["forecast_day"] - now)
    Cw = 0.0
    Cp[0] = 0.0
    forecast = _stagnate(Cp, Cw, ri, h, dt, target_tau)
    return dict(observations=observations, forecast=forecast)


def _convergence_rows():
    rows = []
    for name, case in CASES.items():
        values = []
        for n, dt in LEVELS:
            values.append(plain_fd_result(case, n, dt)["forecast"])
        d_coarse = values[1] - values[0]
        d_fine = values[2] - values[1]
        order = math.log2(abs(d_coarse / d_fine)) if d_fine else float("inf")
        rows.append(dict(
            case=name, n=[x[0] for x in LEVELS], dt=[x[1] for x in LEVELS],
            values=values, d_coarse=d_coarse, d_fine=d_fine,
            fine_minus_medium=d_fine, observed_order=order,
        ))
    return rows


def test_plain_fd_convergence_table():
    """Both steps are halved twice; the table must converge for all cases."""
    rows = _convergence_rows()
    lines = [
        "Independent plain finite-difference convergence (ug/L):",
        "case              N=20       N=40       N=80      "
        "medium-coarse   fine-medium   order",
    ]
    for row in rows:
        lines.append(
            f"{row['case']:<16} {row['values'][0]:10.5f} {row['values'][1]:10.5f} "
            f"{row['values'][2]:10.5f} {row['d_coarse']:14.5f} "
            f"{row['d_fine']:12.5f} {row['observed_order']:6.2f}"
        )
    print("\n" + "\n".join(lines))
    for row in rows:
        # The fine change must be much smaller than the coarse change.
        assert abs(row["d_fine"]) < 0.35 * abs(row["d_coarse"]), row
        assert abs(row["d_fine"]) < 0.02 * row["values"][2], row
        assert row["observed_order"] > 1.3, row


@pytest.mark.parametrize("name", list(CASES))
def test_app_forecast_against_plain_finite_difference(name):
    """Give the app synthetic observations from the plain FD case and compare."""
    from webapp import service as S

    case = CASES[name]
    fine_n, fine_dt = LEVELS[-1]
    plain = plain_fd_result(case, fine_n, fine_dt)
    rows = [
        dict(t_start=float(t_start), tau=float(tau), value=float(value), dl=0.1)
        for (t_start, tau), value in zip(case["schedule"], plain["observations"])
    ]
    result = S.custom_analyze(
        rows,
        material="HDPE",
        inner_radius_cm=case["ri"],
        wall_cm=case["wall"],
        forecast_day=case["forecast_day"],
        units="ug/L",
        budget=0,
        flush_log_confirmed=True,
    )
    q = result["qoi"]["quantiles"]
    plain_value = plain["forecast"]
    median = q["q50"]
    lo, hi = q["q05"], q["q95"]
    percent = 100.0 * (median - plain_value) / plain_value
    print(
        f"\n{name}: plain={plain_value:.4f} app median={median:.4f} "
        f"90%=[{lo:.4f}, {hi:.4f}] covers={lo <= plain_value <= hi} "
        f"median difference={percent:+.2f}%"
    )
    assert result["qoi"]["t_start"] == case["forecast_day"]
    assert result["qoi"]["tau"] == TARGET_TAU
    assert lo <= plain_value <= hi, (name, plain_value, lo, hi)
    assert abs(percent) < 20.0, (name, percent)
    # A clean synthetic case from the app's supported model family must not
    # trigger the model-mismatch flag.
    assert result["diagnostics"]["mismatch"] is False


def test_long_stagnation_wait_72_vs_336_against_plain_fd():
    """The long-stagnation case at 72 h and 336 h must both contain the plain FD answer."""
    from webapp import service as S

    case = CASES["long_stagnation"]
    fine_n, fine_dt = LEVELS[-1]
    base = plain_fd_result(case, fine_n, fine_dt)
    rows = [
        dict(t_start=float(t_start), tau=float(tau), value=float(value), dl=0.1)
        for (t_start, tau), value in zip(case["schedule"], base["observations"])
    ]
    results = []
    for hours in (72, 336):
        plain = plain_fd_result(case, fine_n, fine_dt, hours / 24.0)["forecast"]
        result = S.custom_analyze(
            rows,
            material="HDPE",
            inner_radius_cm=case["ri"],
            wall_cm=case["wall"],
            forecast_day=case["forecast_day"],
            forecast_stagnation_hours=hours,
            units="ug/L",
            budget=0,
            flush_log_confirmed=True,
        )
        q = result["qoi"]["quantiles"]
        print(
            f"\nlong_stagnation {hours} h: plain={plain:.4f} app median={q['q50']:.4f} "
            f"90%=[{q['q05']:.4f}, {q['q95']:.4f}] "
            f"covers={q['q05'] <= plain <= q['q95']} "
            f"median difference={100.0 * (q['q50'] - plain) / plain:+.2f}%"
        )
        assert result["forecast_stagnation_hours"] == hours
        assert result["qoi"]["tau"] == pytest.approx(hours / 24.0)
        assert result["qoi"]["stagnation_hours"] == hours
        assert q["q05"] <= plain <= q["q95"], (hours, plain, q)
        long_warn = any("Past 168 hours the middle from one random sample can sit low" in w for w in result["diagnostics"]["warnings"])
        assert long_warn is (hours > 168)
        results.append((hours, plain, q["q50"], q["q05"], q["q95"]))
    assert results[1][2] > results[0][2]


def test_sample_wait_sweep_against_plain_fd():
    """Sweep 24 h to 2000 h on thin-wall, thick-wall, short-exposure and long-stagnation cases."""
    from webapp import service as S

    fine_n, fine_dt = LEVELS[-1]
    waits = (24, 72, 168, 336, 720, 2000)
    rows_out = []
    for name in ("thin_wall", "thick_wall", "short_exposure", "long_stagnation"):
        case = CASES[name]
        base = plain_fd_result(case, fine_n, fine_dt)
        rows = [
            dict(t_start=float(a), tau=float(b), value=float(v), dl=0.1)
            for (a, b), v in zip(case["schedule"], base["observations"])
        ]
        for hours in waits:
            plain = plain_fd_result(case, fine_n, fine_dt, hours / 24.0)["forecast"]
            result = S.custom_analyze(
                rows, material="HDPE", inner_radius_cm=case["ri"], wall_cm=case["wall"],
                forecast_day=case["forecast_day"], forecast_stagnation_hours=hours, units="ug/L",
                budget=0, flush_log_confirmed=True, defer_sensitivity=True,
            )
            q = result["qoi"]["quantiles"]
            gap = 100.0 * (q["q50"] - plain) / plain
            covers = q["q05"] <= plain <= q["q95"]
            warns = any("Past 168 hours the middle from one random sample can sit low" in w for w in result["diagnostics"]["warnings"])
            rows_out.append((name, hours, plain, q["q50"], q["q05"], q["q95"], gap, covers, warns))
            print(
                f"\n{name} {hours} h: plain={plain:.4f} app median={q['q50']:.4f} "
                f"90%=[{q['q05']:.4f}, {q['q95']:.4f}] gap={gap:+.2f}% covers={covers} warns={warns}"
            )
            assert result["forecast_stagnation_hours"] == hours
            assert result["qoi"]["tau"] == pytest.approx(hours / 24.0)
            assert covers, (name, hours, plain, q)
            assert warns is (hours > 168)
    for name in ("thin_wall", "long_stagnation"):
        gap_2000 = next(x[6] for x in rows_out if x[0] == name and x[1] == 2000)
        assert abs(gap_2000) > 15.0
    for name in ("thick_wall", "short_exposure"):
        gap_2000 = next(x[6] for x in rows_out if x[0] == name and x[1] == 2000)
        assert abs(gap_2000) < 8.0
