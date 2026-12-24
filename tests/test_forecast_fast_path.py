"""Fast path vs old slow path: same forecast answer inside 0.1%, seed for seed, at every wait."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import app
from webapp import service as S

CUSTOM_OBS = [
    dict(t_start=0.0, tau=3.0, value=12.5, dl=0.5, sampled=True),
    dict(t_start=4.0, tau=1.0, value=6.0, dl=0.5, sampled=True),
    dict(t_start=6.0, tau=1.0, value=None, dl=0.5, sampled=False),
    dict(t_start=8.0, tau=3.0, value=9.0, dl=0.5, sampled=True),
]
CUSTOM_KW = dict(inner_radius_cm=1.028, wall_cm=0.308, forecast_day=57.0, flush_log_confirmed=True,
                 budget=3, objective="qoi_var", threshold=5.0, units="ug/L", material="HDPE",
                 defer_sensitivity=True)
WAITS = (24, 72, 168, 336, 720, 2000)


def _assert_close(a, b, path="", tol=1e-3):
    if isinstance(a, dict) and isinstance(b, dict):
        assert set(a) == set(b), (path, set(a) ^ set(b))
        for k in a:
            if k in ("runtime_s",):
                continue
            _assert_close(a[k], b[k], f"{path}.{k}", tol)
        return
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        assert len(a) == len(b), (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            _assert_close(x, y, f"{path}[{i}]", tol)
        return
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str) or isinstance(b, str):
        assert a == b, (path, a, b)
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        scale = max(abs(a), abs(b), 1e-12)
        assert abs(a - b) <= tol * scale + 1e-15, (path, a, b, abs(a - b) / scale)
        return
    raise AssertionError(f"Unhandled type at {path}: {type(a)} {type(b)}")


def _custom(hours, seed, slow):
    return S.custom_analyze([dict(o) for o in CUSTOM_OBS],
                            **{**CUSTOM_KW, "forecast_stagnation_hours": hours, "seed": seed, "slow_path": slow})


@pytest.mark.parametrize("seed", [0, 1])
def test_fast_matches_slow_on_three_scenarios(seed):
    slow = S.epa_analyze("Fig2a", [0, 1, 2, 3], budget=3, seed=seed, slow_path=True)
    fast = S.epa_analyze("Fig2a", [0, 1, 2, 3], budget=3, seed=seed, slow_path=False)
    _assert_close(slow, fast, "epa")

    slow = _custom(72, seed, True)
    fast = _custom(72, seed, False)
    _assert_close(slow, fast, "custom")

    slow = S.field_analyze(budget=3, seed=seed, slow_path=True)
    fast = S.field_analyze(budget=3, seed=seed, slow_path=False)
    _assert_close(slow, fast, "field")


def test_fast_matches_slow_at_every_wait_and_seed():
    for seed in (0, 1):
        for hours in WAITS:
            slow = _custom(hours, seed, True)
            fast = _custom(hours, seed, False)
            _assert_close(slow["qoi"], fast["qoi"], f"custom {hours}h seed {seed} qoi")
            _assert_close(slow["plan"], fast["plan"], f"custom {hours}h seed {seed} plan")
            _assert_close(slow["candidates"], fast["candidates"], f"custom {hours}h seed {seed} candidates")
            _assert_close(slow["strategies"], fast["strategies"], f"custom {hours}h seed {seed} strategies")
            assert slow["forecast_stagnation_hours"] == fast["forecast_stagnation_hours"] == hours


def test_slow_path_api_switch_is_off_by_default_and_optional():
    client = TestClient(app)
    body = dict(budget=0, forecast_stagnation_hours=72)
    default = client.post("/api/field/analyze", json=body)
    fast = client.post("/api/field/analyze", json={**body, "slow_path": False})
    slow = client.post("/api/field/analyze", json={**body, "slow_path": True})
    assert default.status_code == fast.status_code == slow.status_code == 200
    _assert_close(default.json()["qoi"], fast.json()["qoi"])
    _assert_close(fast.json()["qoi"], slow.json()["qoi"])
    assert client.post("/api/field/analyze", json={**body, "slow_path": "maybe"}).status_code == 422
