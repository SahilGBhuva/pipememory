"""Self check for this copy of PIPEMEMORY.

Runs four fixed cases and compares each answer with the reference stored in
REFERENCE_VALUES.  The two plain finite-difference cases (72-hour and
336-hour waits) use a small independent solver written from the textbook
equations; it does not call the app solver.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import numpy as np

from webapp import service as S

REPO = Path(__file__).resolve().parents[1]
PASS_MEANING = "A check passes when the answer is inside the expected range for this copy."

# Stored references for the four fixed cases.  Change a value only in a
# scratch copy when you test the failure path; never change the deployed copy.
REFERENCE_VALUES = {
    "epa_fig2b": dict(
        label="EPA Fig2b example", unit="mg/L", reference=2.37, tolerance_pct=5.0,
    ),
    "custom_example": dict(
        label="Custom example", unit="µg/L", reference=4.259, tolerance_pct=5.0,
    ),
    "plain_fd": dict(
        label="Plain finite-difference case (72-hour wait)", unit="µg/L", reference=3.393, tolerance_pct=1.0,
    ),
    "plain_fd_336": dict(
        label="Plain finite-difference case (336-hour wait)", unit="µg/L", reference=3.499, tolerance_pct=1.0,
    ),
}
CASE_KEYS = ("epa_fig2b", "custom_example", "plain_fd", "plain_fd_336")
FD_TARGET_TAU = 3.0
FD_TARGET_TAU_336 = 14.0

# Fixed plain finite-difference case: thin-wall HDPE, 21-day held exposure at
# 30 ug/L, five stagnation tests, day-30 forecast after a 72-hour wait.
FD_D_CM2_S = 2.3e-9
FD_D_CM2_DAY = FD_D_CM2_S * 86400.0
FD_K = 24.0
FD_C_EXP = 30.0
FD_T_EXP = 21.0
FD_RI = 0.794
FD_WALL = 0.160
FD_SCHEDULE = ((0.0, 3.0), (4.0, 1.0), (8.0, 3.0), (12.0, 2.0), (16.0, 3.0))
FD_FORECAST_DAY = 30.0
FD_N = 80
FD_DT = 0.00125

# Fixed custom example: the four placeholder rows from the CSV template and
# the measured HDPE A 3/4in pipe used by "Load an example".
CUSTOM_EXAMPLE_OBS = (
    dict(t_start=0.0, tau=3.0, value=12.5, dl=0.5, sampled=True),
    dict(t_start=4.0, tau=1.0, value=6.0, dl=0.5, sampled=True),
    dict(t_start=6.0, tau=1.0, value=None, dl=0.5, sampled=False),
    dict(t_start=8.0, tau=3.0, value=9.0, dl=0.5, sampled=True),
)


def _steps(days: float, dt: float) -> int:
    n = int(round(days / dt))
    assert abs(n * dt - days) < 1e-6 * max(1.0, days), (days, dt)
    return n


def _wall_update(Cp, D, h, dt, ri, inner_value):
    r = ri + h * np.arange(1, len(Cp) - 1)
    Cp[1:-1] += dt * D * (
        (Cp[2:] - 2.0 * Cp[1:-1] + Cp[:-2]) / (h * h)
        + (Cp[2:] - Cp[:-2]) / (2.0 * h * r)
    )
    Cp[0] = inner_value
    Cp[-1] = 0.0


def _stagnate(Cp, Cw, ri, h, dt, days):
    for _ in range(_steps(days, dt)):
        Cp[0] = FD_K * Cw
        dCp_dr = (-3.0 * Cp[0] + 4.0 * Cp[1] - Cp[2]) / (2.0 * h)
        dCw = (2.0 * FD_D_CM2_DAY / ri) * dCp_dr
        _wall_update(Cp, FD_D_CM2_DAY, h, dt, ri, FD_K * Cw)
        Cw += dt * dCw
        Cp[0] = FD_K * Cw
    return Cw


def plain_fd_forecast(target_tau: float = FD_TARGET_TAU) -> float:
    """Plain finite-difference answer (ug/L) for the fixed thin-wall case."""
    ri, wall, n, dt = FD_RI, FD_WALL, FD_N, FD_DT
    h = wall / n
    Cp = np.zeros(n + 1)
    Cp[0] = FD_K * FD_C_EXP
    Cp[-1] = 0.0
    for _ in range(_steps(FD_T_EXP, dt)):
        _wall_update(Cp, FD_D_CM2_DAY, h, dt, ri, FD_K * FD_C_EXP)
    Cp[0] = 0.0
    now, Cw = 0.0, 0.0
    for t_start, tau in FD_SCHEDULE:
        if t_start > now:
            Cw = _stagnate(Cp, Cw, ri, h, dt, t_start - now)
        Cw = 0.0
        Cp[0] = 0.0
        Cw = _stagnate(Cp, Cw, ri, h, dt, tau)
        now = t_start + tau
    if FD_FORECAST_DAY > now:
        Cw = _stagnate(Cp, Cw, ri, h, dt, FD_FORECAST_DAY - now)
    Cw = 0.0
    Cp[0] = 0.0
    return float(_stagnate(Cp, Cw, ri, h, dt, target_tau))


def _answer_epa_fig2b() -> float:
    r = S.epa_analyze("Fig2b", budget=3)
    return float(r["qoi"]["quantiles"]["q50"])


def _answer_custom_example() -> float:
    r = S.custom_analyze(
        [dict(o) for o in CUSTOM_EXAMPLE_OBS], budget=3, objective="qoi_var",
        threshold=S.MCL_FED_UGL, units="ug/L", material="HDPE",
        inner_radius_cm=1.028, wall_cm=0.308, forecast_day=57.0,
        flush_log_confirmed=True, forecast_stagnation_hours=72,
        defer_sensitivity=True,
    )
    return float(r["qoi"]["quantiles"]["q50"])


_ANSWERS = {
    "epa_fig2b": _answer_epa_fig2b,
    "custom_example": _answer_custom_example,
    "plain_fd": lambda: plain_fd_forecast(FD_TARGET_TAU),
    "plain_fd_336": lambda: plain_fd_forecast(FD_TARGET_TAU_336),
}


def build_commit() -> str:
    """Short commit of this copy: environment first, then git, else unknown."""
    env = (os.environ.get("PIPEMEMORY_COMMIT") or os.environ.get("VERCEL_GIT_COMMIT_SHA") or "").strip()
    if env:
        return env[:7].lower()
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short=7", "HEAD"], cwd=str(REPO),
            capture_output=True, text=True, timeout=2,
        )
        val = out.stdout.strip()
        if out.returncode == 0 and val:
            return val[:7].lower()
    except Exception:
        pass
    try:
        for line in (REPO / ".git_archival.txt").read_text(encoding="utf-8").splitlines():
            if line.startswith("node:"):
                val = line.split(":", 1)[1].strip()
                if len(val) >= 7 and all(ch in "0123456789abcdefABCDEF" for ch in val):
                    return val[:7].lower()
    except Exception:
        pass
    return "unknown"


def fail_message(version: str, build: str) -> str:
    return (
        "This copy may be broken. Send back the failing case line, "
        f"version {version}, build {build}, and a screenshot of this page."
    )


def evaluate_case(key: str, answer: float, reference: float | None = None,
                  tolerance_pct: float | None = None) -> dict:
    """Compare one answer with its stored reference and format the result line."""
    cfg = REFERENCE_VALUES[key]
    ref = float(cfg["reference"] if reference is None else reference)
    tol = float(cfg["tolerance_pct"] if tolerance_pct is None else tolerance_pct)
    unit = cfg["unit"]
    low, high = ref * (1.0 - tol / 100.0), ref * (1.0 + tol / 100.0)
    gap = 100.0 * (float(answer) - ref) / ref if ref else float("nan")
    passed = bool(low <= float(answer) <= high)
    status = "PASS" if passed else "FAIL"
    line = (
        f"{cfg['label']}: answer {float(answer):.3f} {unit}, reference {ref:.3f} {unit} "
        f"(expected range {low:.3f}–{high:.3f} {unit}), {status}, gap {gap:+.2f}%."
    )
    return dict(key=key, label=cfg["label"], unit=unit, answer=float(answer), reference=ref,
                tolerance_pct=tol, expected_low=low, expected_high=high, gap_pct=gap,
                passed=passed, status=status, line=line)


def run_case(key: str) -> dict:
    """Run one fixed case and return its result entry (the same entry as in run_selfcheck)."""
    if key not in CASE_KEYS:
        raise KeyError(key)
    cfg = REFERENCE_VALUES[key]
    try:
        answer = _ANSWERS[key]()
    except Exception:
        ref, unit = float(cfg["reference"]), cfg["unit"]
        return dict(
            key=key, label=cfg["label"], unit=unit, answer=None, reference=ref,
            tolerance_pct=float(cfg["tolerance_pct"]), expected_low=None, expected_high=None,
            gap_pct=None, passed=False, status="FAIL",
            line=f"{cfg['label']}: the answer could not be computed, reference {ref:.3f} {unit}, FAIL.",
        )
    return evaluate_case(key, answer)


def run_selfcheck() -> dict:
    """Run the four fixed cases and return one result line for each."""
    version, build = S.APP_VERSION, build_commit()
    results = [run_case(key) for key in CASE_KEYS]
    return dict(version=version, build=build, pass_meaning=PASS_MEANING,
                fail_message=fail_message(version, build),
                all_passed=all(r["passed"] for r in results), results=results)
