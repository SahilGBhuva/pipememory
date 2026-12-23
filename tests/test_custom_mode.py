"""Custom investigation mode: user-provided measurements on a user-specified polyethylene line.

Covers CSV parsing, unit conversion, custom geometry, invalid inputs, non-detects, the configurable forecast day,
labelling of user data vs simulated forecasts, and the export. Field mode must be unaffected (checked against it).
"""
from __future__ import annotations

import copy
import json
import re
from html import unescape
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import app
from src.inference.ensemble import (WALL_CHECK_PENDING, StagnationTest, update, wall_check_result,
                                    weighted_quantiles)
from src.optimization.design import Designer
from webapp import report as RPT
from webapp import selfcheck as SC
from webapp import service as S

OBS = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=4, tau=1, value=None, dl=0.5),
       dict(t_start=7, tau=3, value=6.1, dl=0.5)]
BASE = dict(inner_radius_cm=0.95, wall_cm=0.22, forecast_day=40, flush_log_confirmed=True)
ROOT = Path(__file__).resolve().parents[1]
EPA2B_KW = dict(units="mg/L", material="HDPE", inner_radius_cm=0.794, wall_cm=0.239, forecast_day=24.0,
                flush_log_confirmed=True, budget=0)
HUANG_KW = dict(units="ug/L", material="HDPE", inner_radius_cm=1.045, wall_cm=0.3, forecast_day=27.0,
                flush_log_confirmed=True, budget=0)


def epa_fig2b_rows():
    """Real EPA Fig2b lab extractions before the day-27 target, entered as Custom rows."""
    c = S.epa_case("Fig2b")
    rows, prev = [], 0
    for d, v in zip(c["days"], c["measured_mgL"]):
        if d == 0 or d == S.EPA_QOI_DAY:
            continue
        rows.append(dict(t_start=float(prev), tau=float(d - prev), value=float(v), dl=S.LAB_DL_MGL, sampled=True))
        prev = d
    return rows


def huang_hdpe_rows():
    """Real Huang 2018 HDPE 0.05% crude-oil-water rows, 3-day changeout schedule."""
    df = pd.read_csv(ROOT / "data" / "external" / "huang2018_benzene.csv", comment="#")
    s = df[(df.condition == "0.05pct") & (df["pipe"] == "HDPE")].set_index("day")
    vals = s["benzene_ug_L"].to_dict()
    rows = []
    for start in range(0, 27, 3):
        end = start + 3
        sampled = end in (3, 6, 9, 15)
        rows.append(dict(t_start=float(start), tau=3.0, value=float(vals[end]) if sampled else None,
                         dl=0.24, sampled=sampled))
    return rows


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def res():
    return S.custom_analyze(OBS, **BASE)


def req(**kw):
    d = dict(observations=OBS, budget=3, objective="qoi_var", threshold=5, units="ug/L", material="HDPE",
             inner_radius_cm=0.95, wall_cm=0.22, forecast_day=40, flush_log_confirmed=True)
    d.update(kw)
    return d


# ---------------------------------------------------------------- labelling and basic output
def test_labels_user_data_and_simulated_forecast(res):
    assert res["mode"] == "custom" and res["evidence"] == "USER"
    assert "USER-PROVIDED" in res["kind"] and "SIMULATED" in res["kind"]
    assert res["units"] == "ug/L" and res["input_units"] == "ug/L"
    assert res["flush_log_confirmed"] is True
    assert any("SIMULATED" in a for a in res["assumptions"])


def test_forecast_day_sets_target_and_window(res):
    q = res["qoi"]
    assert q["t_start"] == 40 and q["tau"] == 3
    assert q["stagnation_hours"] == 72
    assert q["label"] == ("day-40 forecast; How long the water stands before you take the sample: 72 hours; "
                          "first draw on day 43")
    assert res["forecast_stagnation_hours"] == 72
    assert res["candidate_grid"]["window_end"] == 37
    assert res["candidates"]
    for c in res["candidates"]:
        assert c["t_start"] >= res["now"] - 1e-9 and c["t_start"] + c["tau"] <= 37 + 1e-9
    for d in res["display"]:
        assert d["tau"] == q["tau"]
        assert d["t_start"] >= res["now"] - 1e-9 and d["t_start"] + d["tau"] <= 40 + 3 + 1e-9
    assert all("day-40" in p["why"] for p in res["plan"])


def test_sample_wait_valid_bounds_and_warning():
    for hours in (1, 72, 168, 169, 336, 2000):
        r = S.custom_analyze(OBS, budget=0, defer_sensitivity=True,
                             **{**BASE, "forecast_stagnation_hours": hours})
        assert r["forecast_stagnation_hours"] == hours
        assert r["qoi"]["tau"] == pytest.approx(hours / 24.0)
        assert r["qoi"]["stagnation_hours"] == hours
        assert S.SAMPLE_WAIT_LABEL in r["qoi"]["label"] and f"{hours} hours" in r["qoi"]["label"]
        assert r["candidate_grid"]["window_end"] == 37
        warns = r["diagnostics"]["warnings"]
        expected_warn = S._sample_wait_warning(hours)
        assert S._sample_wait_warning(169) == S.SAMPLE_WAIT_WARNING
        assert S.SAMPLE_WAIT_WARNING == ("Past 168 hours the middle can sit low in one run. It is not low on average. "
                                         "Treat the range as the answer.")
        assert (expected_warn in warns) is (hours > S.SAMPLE_WAIT_WARN_ABOVE_HOURS)
        assert any(a.startswith(f"{S.SAMPLE_WAIT_LABEL}: {hours} hours") for a in r["assumptions"])


def test_sample_wait_defaults_and_differs_at_336():
    a = S.custom_analyze(OBS, budget=0, defer_sensitivity=True, **BASE)
    b = S.custom_analyze(OBS, budget=0, defer_sensitivity=True,
                         **{**BASE, "forecast_stagnation_hours": 336})
    assert a["forecast_stagnation_hours"] == S.SAMPLE_WAIT_DEFAULT_HOURS == 72
    assert a["qoi"]["tau"] == 3 and b["qoi"]["tau"] == 14
    assert b["qoi"]["quantiles"]["q50"] > a["qoi"]["quantiles"]["q50"]
    assert a["display"][0]["tau"] == 3 and b["display"][0]["tau"] == 14
    assert any(d["t_start"] == 40 for d in b["display"])


def test_sample_wait_refused_when_not_whole_hours_1_to_2000():
    rule = ("How long the water stands before you take the sample must be a whole number of hours from 1 to 2000.")
    for bad in (0, 2001, -1, 12.5, "abc", "", None, float("inf"), float("nan"), True):
        with pytest.raises(ValueError, match=re.escape(rule)):
            S.custom_analyze(OBS, **{**BASE, "forecast_stagnation_hours": bad})


def test_sample_wait_api_refusal_words(client):
    rule = ("Invalid input. How long the water stands before you take the sample: "
            "must be a whole number of hours from 1 to 2000.")
    for bad in (0, 2001, -1, 12.5, "abc", "", None, 10**9):
        r = client.post("/api/custom/analyze", json=req(forecast_stagnation_hours=bad))
        assert r.status_code == 422, (bad, r.text)
        assert r.json()["detail"] == rule, bad
    m = client.get("/api/meta").json()["custom"]
    assert m["sample_wait_label"] == S.SAMPLE_WAIT_LABEL
    assert m["default_forecast_stagnation_hours"] == 72
    assert m["forecast_stagnation_warn_above_hours"] == 168
    assert m["limits"]["forecast_stagnation_hours"] == [1, 2000]
    sw = client.get("/api/meta").json()["sample_wait"]
    assert sw == dict(label=S.SAMPLE_WAIT_LABEL, default_hours=72, warn_above_hours=168,
                      checked_up_to_hours=2000, limits=[1, 2000])


def test_sample_wait_api_report_export_print_and_warning(client):
    body = req(budget=0, forecast_stagnation_hours=336, defer_sensitivity=True)
    resp = client.post("/api/custom/analyze", json=body)
    assert resp.status_code == 200, resp.text
    r = resp.json()
    warn = ("Past 168 hours the middle can sit low in one run. It is not low on average. "
            "Treat the range as the answer.")
    assert r["forecast_stagnation_hours"] == 336
    assert r["qoi"]["tau"] == 14
    assert warn in r["diagnostics"]["warnings"]
    assert ("How long the water stands before you take the sample: 336 hours" in r["answer_rests_on"]["forecast_line"])
    md = client.post("/api/export", json={"state": r}).text
    assert "How long the water stands before you take the sample: 336 hours." in md
    assert warn in md
    page = client.post("/api/report", json={"state": r}).text
    text = report_text(page)
    assert "How long the water stands before you take the sample 336 hours" in text
    assert warn in text
    _report_block_matches_screen(page, r)


def test_option_check_uses_sample_wait_hours():
    a = S.custom_analyze(OBS, budget=0, defer_sensitivity=True, n_phys=100, seed=0,
                         **{**BASE, "forecast_stagnation_hours": 72})
    b = S.custom_analyze(OBS, budget=0, n_phys=100, seed=0,
                         **{**BASE, "forecast_stagnation_hours": 336})
    base = b["answer_rests_on"]["sensitivity"]["baseline"]
    assert base["q50"] == pytest.approx(b["qoi"]["quantiles"]["q50"], abs=0.001)
    assert base["q50"] != pytest.approx(a["qoi"]["quantiles"]["q50"], abs=0.001)
    assert b["answer_rests_on"]["sensitivity"]["line"].startswith("In a one-at-a-time check")


def test_plan_respects_budget_and_feasibility(res):
    assert 0 < len(res["plan"]) <= 3
    tests = [(p["t_start"], p["tau"]) for p in res["plan"]]
    assert len(set(tests)) == len(tests)
    ivs = sorted((a, a + b) for a, b in tests)
    assert all(ivs[i][1] <= ivs[i + 1][0] + 1e-9 for i in range(len(ivs) - 1))
    assert all(a >= res["now"] - 1e-9 for a, _ in tests)
    assert {s["key"] for s in res["strategies"]} >= {"optimizer", "conventional"}


def test_forecast_quantiles_ordered(res):
    q = res["qoi"]["quantiles"]
    assert 0 <= q["q05"] <= q["q25"] <= q["q50"] <= q["q75"] <= q["q95"]


def test_matches_field_engine_for_same_pipe_and_day():
    """Custom mode with a preset's geometry and day 57 gives the same forecast as field mode (same engine)."""
    c = S.custom_analyze(OBS, inner_radius_cm=1.028, wall_cm=0.308, forecast_day=57, flush_log_confirmed=True)
    f = S.field_analyze(OBS, geometry="HDPE A 3/4in")
    assert c["qoi"]["quantiles"] == f["qoi"]["quantiles"]
    assert c["diagnostics"]["ess"] == f["diagnostics"]["ess"]


def test_later_forecast_day_changes_forecast():
    a = S.custom_analyze(OBS, **{**BASE, "forecast_day": 30})
    b = S.custom_analyze(OBS, **{**BASE, "forecast_day": 90})
    assert a["qoi"]["t_start"] == 30 and b["qoi"]["t_start"] == 90
    assert a["qoi"]["quantiles"]["q50"] != b["qoi"]["quantiles"]["q50"]


# ---------------------------------------------------------------- units
def test_mg_per_l_is_converted_exactly(res):
    mg = [dict(o, value=None if o["value"] is None else o["value"] / 1000, dl=o["dl"] / 1000) for o in OBS]
    r = S.custom_analyze(mg, units="mg/L", **BASE)
    assert r["input_units"] == "mg/L" and r["unit_factor"] == 1000 and r["units"] == "ug/L"
    assert r["qoi"]["quantiles"] == res["qoi"]["quantiles"]
    assert r["observations"][0]["value"] == pytest.approx(12.0)
    assert r["observations"][1]["dl"] == pytest.approx(0.5)


def test_unknown_units_rejected():
    with pytest.raises(ValueError, match="Units"):
        S.custom_analyze(OBS, units="ppm", **BASE)


def test_above_solubility_rejected_points_at_units():
    with pytest.raises(ValueError, match="solubility"):
        S.custom_analyze([dict(t_start=0, tau=3, value=5000, dl=1)], units="mg/L", **BASE)


# ---------------------------------------------------------------- geometry
def test_custom_geometry_rounded_and_reported(res):
    g = res["geometry"]
    assert g["inner_radius_cm"] == 0.95 and g["wall_cm"] == 0.22 and g["material"] == "HDPE"
    assert g["in_measured_range"] is True
    assert not any(w.startswith("OUTSIDE") for w in res["diagnostics"]["warnings"])


def test_geometry_changes_physics():
    thin = S.custom_analyze(OBS, **{**BASE, "wall_cm": 0.16})
    thick = S.custom_analyze(OBS, **{**BASE, "wall_cm": 0.33})
    assert thin["qoi"]["quantiles"] != thick["qoi"]["quantiles"]


def test_outside_measured_range_warns():
    r = S.custom_analyze(OBS, **{**BASE, "inner_radius_cm": 2.0, "wall_cm": 0.5})
    w = [x for x in r["diagnostics"]["warnings"] if x.startswith("OUTSIDE MEASURED RANGE")]
    assert len(w) == 2 and r["geometry"]["in_measured_range"] is False


# ---------------------------------------------------------------- wall-thickness uncertainty (L17, opt-in)
def test_wall_uncertain_is_off_by_default(res):
    """Default stays the fixed nominal wall: every physics draw has wall_factor 1.0."""
    ens = S._custom_ensemble(0.95, 0.22, 60, 0)
    assert np.all(ens.wall_factor == 1.0)
    assert res["geometry"]["wall_uncertain"] is False
    assert not any("wall thickness is treated as uncertain" in a.lower() for a in res["assumptions"])


def test_wall_uncertain_option_varies_wall_and_forecast(res):
    ens = S._custom_ensemble(0.95, 0.22, 120, 0, True)
    assert ens.wall_factor.min() >= S.WALL_UNCERTAINTY_SPAN[0] - 1e-12
    assert ens.wall_factor.max() <= S.WALL_UNCERTAINTY_SPAN[1] + 1e-12
    assert np.ptp(ens.wall_factor) > 0.2
    r = S.custom_analyze(OBS, **BASE, wall_uncertain=True)
    assert r["geometry"]["wall_uncertain"] is True and r["geometry"]["wall_cm"] == 0.22
    assert any("wall thickness is treated as uncertain" in a.lower() for a in r["assumptions"])
    assert r["qoi"]["quantiles"] != res["qoi"]["quantiles"]


def test_wall_uncertain_stays_near_entered_wall_on_real_epa_case():
    """EPA Fig2b (real measured wall 0.239 cm): draws stay within 0.8-1.25 x and inside the real pipe range."""
    ens = S._custom_ensemble(0.794, 0.239, 300, 0, True)
    assert ens.wall_factor.min() >= S.WALL_UNCERTAINTY_SPAN[0] - 1e-12
    assert ens.wall_factor.max() <= S.WALL_UNCERTAINTY_SPAN[1] + 1e-12
    wall_cm = ens.wall_factor * 0.239
    lo, hi = S.MEASURED_RANGE["wall_cm"]
    assert lo <= wall_cm.min() and wall_cm.max() <= hi
    r = S.custom_analyze(epa_fig2b_rows(), **EPA2B_KW, wall_uncertain=True)
    assert r["geometry"]["wall_uncertain"] is True and r["geometry"]["wall_cm"] == 0.239
    assert any("between 0.8 and 1.25 times" in a for a in r["assumptions"])
    assert any("wrong wall entry gives a wrong result" in a for a in r["assumptions"])
    assert any("cannot rescue a wall typed far wrong" in a for a in r["assumptions"])
    assert any("reports the three forecast answers and their spread" in a for a in r["assumptions"])
    wc = r["diagnostics"]["wall_check"]
    assert wc["status"] == "done" and set(wc["answers_ug_L"]) == {"0.8", "1.0", "1.25"}
    assert wc["line"].startswith("WALL CHECK: with the wall 20% thinner the answer is ")
    assert "as entered it is" in wc["line"] and "25% thicker it is" in wc["line"]
    assert f"The spread is {wc['spread_percent']:.2f}% of the entered answer." in wc["line"]
    assert not any("WALL RESULT DEPENDS" in w for w in r["diagnostics"]["warnings"])
    q = r["qoi"]["quantiles"]
    assert q["q05"] <= 2804.0 <= q["q95"]  # measured day-27 truth 2.804 mg/L stays inside


def test_wall_check_result_builds_plain_line_without_a_cutoff():
    """Every wall check is reported as numbers; even a large spread is not a warning."""
    wc = wall_check_result(10.0, 12.0, 14.0)
    assert wc == dict(
        status="done", answers_ug_L={"0.8": 10.0, "1.0": 12.0, "1.25": 14.0},
        spread_percent=100.0 * 4.0 / 12.0,
        line="WALL CHECK: with the wall 20% thinner the answer is 10.0 ug/L, as entered it is 12.0 ug/L, "
             "25% thicker it is 14.0 ug/L. The spread is 33.33% of the entered answer.")
    large = wall_check_result(100.0, 100.0, 200.0)
    assert large["status"] == "done" and large["spread_percent"] == 100.0
    assert "warning" not in large["line"].lower()
    with pytest.raises(ValueError, match="finite"):
        wall_check_result(float("nan"), 1.0, 2.0)


def test_wall_check_done_on_real_huang_case():
    """Huang 2018 wall-only fit moves only 0.78% across the three walls; the plain line is still shown."""
    rows = huang_hdpe_rows()
    on = S.custom_analyze(rows, **HUANG_KW, wall_uncertain=True)
    wc = on["diagnostics"]["wall_check"]
    assert wc["status"] == "done"
    assert wc["spread_percent"] == pytest.approx(0.78, abs=0.05)
    assert "The spread is" in wc["line"] and "of the entered answer." in wc["line"]
    assert not any("WALL RESULT DEPENDS" in w for w in on["diagnostics"]["warnings"])
    md = S.export_markdown(on)
    assert wc["line"] in md and "WARNING: WALL CHECK" not in md


def test_wall_check_runs_only_when_on_and_exports_the_line(monkeypatch):
    meds = {0.8: 10.0, 1.0: 12.0, 1.25: 14.0}
    calls = []
    monkeypatch.setattr(S, "_wall_sensitivity_medians", lambda *a, **k: calls.append(1) or meds)
    off = S.custom_analyze(OBS, **BASE)
    assert not calls and "wall_check" not in off["diagnostics"]
    md_off = S.export_markdown(off)
    assert "WALL CHECK:" not in md_off
    on = S.custom_analyze(OBS, **BASE, wall_uncertain=True)
    assert len(calls) == 1
    wc = on["diagnostics"]["wall_check"]
    assert wc == wall_check_result(10.0, 12.0, 14.0)
    assert not any("WALL RESULT DEPENDS" in w for w in on["diagnostics"]["warnings"])
    md = S.export_markdown(on)
    assert md.count(wc["line"]) == 1 and "WARNING: WALL CHECK" not in md


def test_wall_check_can_fill_after_a_checking_line(client, monkeypatch):
    meds = {0.8: 10.0, 1.0: 12.0, 1.25: 14.0}
    calls = []
    monkeypatch.setattr(S, "_wall_sensitivity_medians", lambda *a, **k: calls.append(1) or meds)
    pending = client.post("/api/custom/analyze", json=req(wall_uncertain=True, defer_wall_check=True))
    assert pending.status_code == 200, pending.text
    wc = pending.json()["diagnostics"]["wall_check"]
    assert wc == {"status": "checking", "line": WALL_CHECK_PENDING} and not calls
    assert f"- {WALL_CHECK_PENDING}" in S.export_markdown(pending.json())
    done = client.post("/api/custom/wall_check", json=req(wall_uncertain=True))
    assert done.status_code == 200, done.text
    assert done.json()["wall_check"] == wall_check_result(10.0, 12.0, 14.0) and len(calls) == 1
    assert client.post("/api/custom/wall_check", json=req(wall_uncertain=False)).status_code == 422


def test_wall_check_is_cached_for_repeat_runs():
    S.clear_wall_check_cache()
    a = S.custom_analyze(OBS, **BASE, wall_uncertain=True)
    info1 = S._wall_sensitivity_medians_cached.cache_info()
    b = S.custom_analyze(OBS, **BASE, wall_uncertain=True)
    info2 = S._wall_sensitivity_medians_cached.cache_info()
    assert a["diagnostics"]["wall_check"] == b["diagnostics"]["wall_check"]
    assert info1.misses == 1 and info2.misses == 1 and info2.hits == info1.hits + 1
    S.clear_wall_check_cache()


def test_custom_option_text_shows_clamped_wall_range_and_plain_check_text():
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert "Vary the wall at random from 0.8× to 1.25× the value entered" in js
    assert "The estimate stays close to the wall you entered, so a wrong wall entry gives a wrong result." in js
    assert "The switch mostly helps when the wall you entered is close to the real wall, and it cannot rescue a wall typed far wrong." in js
    assert "no warning banner and no cut-off" in js
    assert "shows one line in step 3 Diagnostics and one field in the export" in js
    assert "WALL CHECK: checking the three wall answers..." in js
    assert "defer_wall_check: true" in js
    assert "If changing the wall by plus or minus 25% moves the middle forecast by more than 5%, the app warns that the forecast depends on the wall you entered." not in js
    assert "If the wall result is stuck at the limit of this range, the app warns that the entered wall may be off." not in js
    assert "If the wall result sits near the edge of this range, the app warns that the entered wall may be off." not in js
    assert "0.25× to 3×" not in js and "0.25–3×" not in js
    assert "wall drawn 0.8×–1.25× entered" in js
    assert "A high noise estimate can also mean the model fits your data badly" in js
    assert "starting noise level, so raising sigma does not remove it" in js
    assert "uses the starting noise level, not the fitted noise estimate" in js
    assert "flow answer is not supported by this protocol" in js
    assert "the app blocks the flow option and shows the stagnant answer as the one to use" in js
    assert "Flow answer blocked" in js
    assert "the stagnant answer here is the one to use" in js
    assert "the app adds a warning in step 3 that flow may not be real" not in js
    assert "this option is not used and a warning says so" in js
    assert "a warning says that a falling flow is not modelled" in js
    assert "An option was not used" in js and "wall option not used" in js and "noise option not used" in js
    assert "larger ensemble option not used" in js


WALL_FAR_MSG = ("WALL OPTION NOT USED. The entered wall thickness (0.6 cm) is too far from the measured lab-pipe range "
                "0.16-0.337 cm: the 0.8-1.25x wall range (0.48-0.75 cm) cannot reach it. The wall option did not "
                "apply; the forecast and the plan kept the entered wall fixed. The switch stays on.")


def test_wall_option_not_used_for_far_off_wall(client):
    """Wall option on with a far-off wall: block it, keep fixed wall, warn in step 3 and export."""
    far = S.custom_analyze(OBS, **{**BASE, "wall_cm": 0.6}, wall_uncertain=True, budget=0)
    off = S.custom_analyze(OBS, **{**BASE, "wall_cm": 0.6}, budget=0)
    assert far["wall_blocked"] is True and far["geometry"]["wall_uncertain"] is True
    assert far["geometry"]["wall_uncertain_used"] is False and "wall_check" not in far["diagnostics"]
    assert WALL_FAR_MSG in far["diagnostics"]["warnings"]
    assert far["options_not_used"]["wall_uncertain"] == WALL_FAR_MSG
    assert far["qoi"]["quantiles"] == off["qoi"]["quantiles"] and far["plan"] == off["plan"]
    assert not any("wall thickness is treated as uncertain" in a.lower() for a in far["assumptions"])
    md = S.export_markdown(far)
    assert f"WARNING: {WALL_FAR_MSG}" in md and "WALL CHECK:" not in md
    thin = S.custom_analyze(OBS, **{**BASE, "wall_cm": 0.12}, wall_uncertain=True, budget=0)
    assert thin["wall_blocked"] is True
    assert "0.8-1.25x wall range (0.096-0.15 cm) cannot reach it" in thin["options_not_used"]["wall_uncertain"]
    edge = S.custom_analyze(OBS, **{**BASE, "wall_cm": 0.34}, wall_uncertain=True, budget=0)
    assert edge["wall_blocked"] is False and edge["geometry"]["wall_uncertain_used"] is True
    assert "wall_check" in edge["diagnostics"]
    with pytest.raises(ValueError, match="Enter the wall thickness in cm"):
        S.custom_analyze(OBS, **{**BASE, "wall_cm": None}, wall_uncertain=True)
    api = client.post("/api/custom/analyze", json=req(wall_cm=0.6, wall_uncertain=True, budget=0))
    assert api.status_code == 200
    body = api.json()
    assert body["wall_blocked"] is True and WALL_FAR_MSG in body["diagnostics"]["warnings"]
    assert "wall_check" not in body["diagnostics"]
    bad = client.post("/api/custom/wall_check", json=req(wall_cm=0.6, wall_uncertain=True))
    assert bad.status_code == 422 and "WALL OPTION NOT USED" in bad.json()["detail"]


def test_api_wall_uncertain_flag(client):
    on = client.post("/api/custom/analyze", json=req(wall_uncertain=True))
    assert on.status_code == 200, on.text
    body = on.json()
    assert body["geometry"]["wall_uncertain"] is True
    assert body["diagnostics"]["wall_check"]["status"] == "done"
    off = client.post("/api/custom/analyze", json=req())
    assert off.status_code == 200 and off.json()["geometry"]["wall_uncertain"] is False
    assert "wall_check" not in off.json()["diagnostics"]


def test_export_reports_uncertain_wall_and_wall_check(client):
    state = client.post("/api/custom/analyze", json=req(wall_uncertain=True)).json()
    md = client.post("/api/export", json={"state": state}).text
    assert "Wall thickness treated as uncertain" in md
    assert "0.8 to 1.25 times the entered value" in md
    assert "0.25 to 3 times the entered value" not in md
    wc = state["diagnostics"]["wall_check"]
    assert wc["status"] == "done"
    assert md.count(wc["line"]) == 1 and "WALL RESULT DEPENDS" not in md


# ---------------------------------------------------------------- noise-scale option (L19 option 2, opt-in)
SCATTER = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=4, tau=1, value=1.5, dl=0.5),
           dict(t_start=7, tau=3, value=10.0, dl=0.5), dict(t_start=11, tau=3, value=1.0, dl=0.5)]


def test_adaptive_sigma_is_off_by_default(res):
    """Default keeps sigma = 0.15 for the fit and the plan; the option is reported off with no extra warning."""
    assert res["adaptive_sigma"] is False
    assert res["diagnostics"]["sigma"] == S.SIGMA
    assert res["diagnostics"]["plan_sigma"] == S.SIGMA
    assert not any("Noise level estimated" in w for w in res["diagnostics"]["warnings"])
    assert not any("Lab error scale" in a for a in res["assumptions"])
    explicit = S.custom_analyze(OBS, **BASE, adaptive_sigma=False)
    assert explicit["adaptive_sigma"] is False and explicit["diagnostics"]["sigma"] == S.SIGMA
    assert explicit["diagnostics"]["plan_sigma"] == S.SIGMA
    assert explicit["qoi"]["quantiles"] == res["qoi"]["quantiles"]


def test_adaptive_sigma_option_raises_sigma_and_widens_the_interval():
    off = S.custom_analyze(SCATTER, **BASE)
    on = S.custom_analyze(SCATTER, **BASE, adaptive_sigma=True)
    assert off["diagnostics"]["sigma"] == S.SIGMA and off["adaptive_sigma"] is False
    assert on["adaptive_sigma"] is True
    assert on["diagnostics"]["sigma"] > S.SIGMA
    assert any("Noise level estimated from the residuals" in w for w in on["diagnostics"]["warnings"])
    assert any("Lab error scale" in a for a in on["assumptions"])
    q0, q1 = off["qoi"]["quantiles"], on["qoi"]["quantiles"]
    assert np.log(q1["q95"] / q1["q05"]) > np.log(q0["q95"] / q0["q05"])
    # the plan is scored with the fitted sigma, not the fixed 0.15
    assert off["diagnostics"]["plan_sigma"] == S.SIGMA
    assert on["diagnostics"]["plan_sigma"] == on["diagnostics"]["sigma"] > S.SIGMA


def test_adaptive_sigma_keeps_mismatch_warning_on_real_huang_case():
    """Huang 2018 (real independent lab): raising sigma must not clear the MODEL MISMATCH warning."""
    rows = huang_hdpe_rows()
    off = S.custom_analyze(rows, **HUANG_KW)
    on = S.custom_analyze(rows, **HUANG_KW, adaptive_sigma=True)
    assert off["diagnostics"]["mismatch"] is True
    assert on["diagnostics"]["mismatch"] is True
    assert on["diagnostics"]["sigma"] > S.SIGMA
    assert on["diagnostics"]["plan_sigma"] == on["diagnostics"]["sigma"]
    assert on["diagnostics"]["best_chi2"] == pytest.approx(off["diagnostics"]["best_chi2"], rel=1e-9)
    noise = [w for w in on["diagnostics"]["warnings"] if w.startswith("Noise level estimated from the residuals")]
    mismatch = [w for w in on["diagnostics"]["warnings"] if w.startswith("MODEL MISMATCH")]
    assert len(noise) == 1 and len(mismatch) == 1  # two separate messages
    assert "A high noise estimate can also mean the model fits the data badly" in noise[0]
    assert "starting noise level (sigma = 0.15)" in mismatch[0]
    assert any("The model-mismatch warning is still checked at the starting noise level" in a
               for a in on["assumptions"])


def test_adaptive_sigma_plan_uses_the_estimated_sigma():
    """Option on with raised sigma: the picked tests and the plan's expected objective change."""
    off = S.custom_analyze(SCATTER, **BASE)
    on = S.custom_analyze(SCATTER, **BASE, adaptive_sigma=True)
    picked = lambda r: [(p["t_start"], p["tau"]) for p in r["plan"]]  # noqa: E731
    assert picked(off) and picked(on)
    assert picked(on) != picked(off)
    assert on["current_objective"] > off["current_objective"]
    assert on["strategies"][0]["expected_objective"] != off["strategies"][0]["expected_objective"]


def test_plan_sigma_is_fixed_when_option_off():
    """Default and explicit off score the plan with sigma = 0.15 and give the same plan."""
    a = S.custom_analyze(SCATTER, **BASE)
    b = S.custom_analyze(SCATTER, **BASE, adaptive_sigma=False)
    assert a["plan"] and a["plan"] == b["plan"]
    assert a["strategies"] == b["strategies"]
    assert a["current_objective"] == b["current_objective"]
    assert a["diagnostics"]["plan_sigma"] == a["diagnostics"]["sigma"] == S.SIGMA


def test_adaptive_sigma_needs_three_detected_results():
    """With two detected results (one non-detect) the assumed sigma and the plan stay unchanged."""
    off = S.custom_analyze(OBS, **BASE)
    on = S.custom_analyze(OBS, **BASE, adaptive_sigma=True)
    assert on["adaptive_sigma"] is True and on["diagnostics"]["sigma"] == S.SIGMA
    assert on["diagnostics"]["plan_sigma"] == S.SIGMA
    assert on["qoi"]["quantiles"] == off["qoi"]["quantiles"]
    assert [(p["t_start"], p["tau"]) for p in on["plan"]] == [(p["t_start"], p["tau"]) for p in off["plan"]]
    assert not any("Noise level estimated" in w for w in on["diagnostics"]["warnings"])


NOISE_ONE_MSG = ("NOISE OPTION NOT USED. Only 1 detected result was entered. At least 3 detected results are needed "
                 "to estimate the lab noise level, so sigma stayed at 0.15 for the forecast and the plan. The switch "
                 "stays on.")


def test_noise_option_not_used_with_single_result(client):
    """Noise option on with one detected result: not used, sigma fixed, warning in step 3 and export."""
    one = [dict(t_start=0, tau=3, value=12.0, dl=0.5)]
    on = S.custom_analyze(one, **BASE, adaptive_sigma=True, budget=0)
    off = S.custom_analyze(one, **BASE, budget=0)
    assert on["adaptive_sigma"] is True and on["adaptive_sigma_blocked"] is True
    assert on["adaptive_sigma_used"] is False and on["diagnostics"]["sigma"] == S.SIGMA
    assert NOISE_ONE_MSG in on["diagnostics"]["warnings"]
    assert on["options_not_used"]["adaptive_sigma"] == NOISE_ONE_MSG
    assert on["qoi"]["quantiles"] == off["qoi"]["quantiles"] and on["plan"] == off["plan"]
    assert not any("Lab error scale" in a for a in on["assumptions"])
    md = S.export_markdown(on)
    assert f"WARNING: {NOISE_ONE_MSG}" in md
    assert "estimated from the residuals of the entered results, each result held out in turn" not in md
    two = S.custom_analyze(OBS, **BASE, adaptive_sigma=True, budget=0)
    assert two["adaptive_sigma_blocked"] is True and two["adaptive_sigma_used"] is False
    assert ("NOISE OPTION NOT USED. Only 2 detected results were entered." in
            two["options_not_used"]["adaptive_sigma"])
    api = client.post("/api/custom/analyze", json=req(observations=one, adaptive_sigma=True, budget=0))
    assert api.status_code == 200
    body = api.json()
    assert body["adaptive_sigma"] is True and body["adaptive_sigma_blocked"] is True
    assert NOISE_ONE_MSG in body["diagnostics"]["warnings"]


def test_api_adaptive_sigma_flag(client):
    on = client.post("/api/custom/analyze", json=req(observations=SCATTER, adaptive_sigma=True))
    assert on.status_code == 200, on.text
    body = on.json()
    assert body["adaptive_sigma"] is True and body["diagnostics"]["sigma"] > S.SIGMA
    assert body["diagnostics"]["plan_sigma"] == body["diagnostics"]["sigma"]
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER))
    assert off.status_code == 200 and off.json()["adaptive_sigma"] is False
    assert off.json()["diagnostics"]["sigma"] == S.SIGMA
    assert off.json()["diagnostics"]["plan_sigma"] == S.SIGMA


def test_export_reports_adaptive_sigma(client):
    state = client.post("/api/custom/analyze", json=req(observations=SCATTER, adaptive_sigma=True)).json()
    md = client.post("/api/export", json={"state": state}).text
    assert "estimated from the residuals of the entered results, each result held out in turn" in md
    assert "Lab error scale (sigma) is estimated from the residuals" in md
    assert "each detected result is compared with a fit that leaves that result out" in md
    assert "The same sigma is used when the plan scores candidate tests." in md
    assert "The model-mismatch warning is still checked at the starting noise level" in md
    assert "mismatch test uses the starting noise level, not the higher fitted noise estimate" in md
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER)).json()
    md_off = client.post("/api/export", json={"state": off}).text
    assert "estimated from the residuals" not in md_off


# ---------------------------------------------------------------- larger history ensemble (opt-in)
def _no_timing(r):
    return {k: v for k, v in r.items() if k != "runtime_s"}


def test_large_ensemble_is_off_by_default(res):
    """Default keeps the 300x90 ensemble and reports it; explicit off equals the default byte-for-byte (timing aside)."""
    assert res["large_ensemble"] is False
    d = res["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["n_scenarios"], d["ensemble"]) == (300, 90, 27000, "300x90")
    assert not any("larger history ensemble" in a.lower() for a in res["assumptions"])
    explicit = S.custom_analyze(OBS, **BASE, large_ensemble=False)
    assert json.dumps(_no_timing(explicit), sort_keys=True) == json.dumps(_no_timing(res), sort_keys=True)
    assert explicit["qoi"]["quantiles"] == res["qoi"]["quantiles"]
    assert explicit["plan"] == res["plan"] and explicit["strategies"] == res["strategies"]
    assert explicit["current_objective"] == res["current_objective"]
    ens = S._custom_ensemble(0.95, 0.22, 300, 0, False, 90)
    assert (ens.n_phys, len(ens.conc), ens.n_scenarios) == (300, 90, 27000)


def test_large_ensemble_used_for_forecast_plan_and_diagnostics():
    """Option on: forecast and plan come from the 900x270 posterior, and the diagnostics report it."""
    off = S.custom_analyze(SCATTER, **BASE)
    on = S.custom_analyze(SCATTER, **BASE, large_ensemble=True)
    assert on["large_ensemble"] is True and on["adaptive_sigma"] is False
    d = on["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["n_scenarios"], d["ensemble"]) == (900, 270, 243000, "900x270")
    assert any("larger history ensemble" in a.lower() for a in on["assumptions"])
    assert on["qoi"]["quantiles"] != off["qoi"]["quantiles"]
    ens0 = S._custom_ensemble(0.95, 0.22, 900, 0, False, 270)
    assert (ens0.n_phys, len(ens0.conc), ens0.n_scenarios) == (900, 270, 243000)
    # forecast: matches a direct engine refit on the same 900x270 posterior
    ens = S._copy_ens(ens0)
    tests = [StagnationTest(o["t_start"], o["tau"]) for o in SCATTER]
    update(ens, [(t, o["value"], o["dl"]) for t, o in zip(tests, SCATTER)], S.SIGMA, executed=tests)
    qoi = StagnationTest(float(on["qoi"]["t_start"]), float(on["qoi"]["tau"]))
    Pq = ens.unit_predict(tests + [qoi])[:, -1][:, None] * ens.conc[None, :]
    q = weighted_quantiles(Pq, ens.weights(), S.QUANTS)
    assert [on["qoi"]["quantiles"][k] for k in S.QKEYS] == pytest.approx(list(q), rel=2e-3)
    # plan: the same 900x270 posterior scores the candidates (recomputed with the Designer)
    grid = on["candidate_grid"]
    cand = [StagnationTest(float(a), float(b)) for a in grid["starts"] for b in grid["taus"]
            if a >= on["now"] - 1e-9 and a + b <= grid["window_end"] + 1e-9]
    des = Designer(ens, qoi, S.SIGMA, 0.5, n_particles=1000, n_futures=150, seed=0, objective="qoi_var")
    plan = des.greedy(cand, 3, now=float(on["now"]))
    assert [(t.t_start, t.tau) for t in plan.tests] == [(p["t_start"], p["tau"]) for p in on["plan"]]
    assert on["current_objective"] == pytest.approx(des.expected_objective([]), rel=2e-3)
    assert on["plan"][-1]["expected_objective_after"] == pytest.approx(plan.steps[-1].expected_objective, rel=2e-3)
    assert on["current_objective"] != off["current_objective"]


LARGE_ONE_MSG = ("LARGER ENSEMBLE OPTION NOT USED. Only 1 test was entered. At least 3 tests with lab results are "
                 "needed before the larger 900x270 history ensemble is used, so the forecast and the plan used the "
                 "default 300x90 ensemble instead. The switch stays on.")


def test_larger_ensemble_not_used_with_few_tests(client):
    """Larger ensemble on with 1 or 2 tests: not used, default 300x90 kept, warning in step 3 and export."""
    one = [dict(t_start=0, tau=3, value=12.0, dl=0.5)]
    on = S.custom_analyze(one, **BASE, large_ensemble=True, budget=0)
    off = S.custom_analyze(one, **BASE, budget=0)
    assert on["large_ensemble"] is True and on["large_ensemble_blocked"] is True
    assert on["large_ensemble_used"] is False
    d = on["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["n_scenarios"], d["ensemble"]) == (300, 90, 27000, "300x90")
    assert LARGE_ONE_MSG in d["warnings"] and on["options_not_used"]["large_ensemble"] == LARGE_ONE_MSG
    assert on["qoi"]["quantiles"] == off["qoi"]["quantiles"] and on["plan"] == off["plan"]
    assert not any("larger history ensemble" in a.lower() for a in on["assumptions"])
    md = S.export_markdown(on)
    assert f"WARNING: {LARGE_ONE_MSG}" in md
    assert "History ensemble size: 300 physics draws x 90 concentration levels = 27000 scenarios" in md
    assert "History ensemble size: 900 physics draws x 270" not in md
    two_rows = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=4, tau=3, value=6.0, dl=0.5)]
    two = S.custom_analyze(two_rows, **BASE, large_ensemble=True, budget=0)
    assert two["large_ensemble_blocked"] is True
    assert ("LARGER ENSEMBLE OPTION NOT USED. Only 2 tests were entered." in
            two["options_not_used"]["large_ensemble"])
    three = S.custom_analyze(OBS, **BASE, large_ensemble=True, budget=0)
    assert three["large_ensemble_blocked"] is False and three["large_ensemble_used"] is True
    assert three["diagnostics"]["ensemble"] == "900x270"
    api = client.post("/api/custom/analyze", json=req(observations=one, large_ensemble=True, budget=0))
    assert api.status_code == 200
    body = api.json()
    assert body["large_ensemble"] is True and body["large_ensemble_blocked"] is True
    assert body["diagnostics"]["ensemble"] == "300x90" and LARGE_ONE_MSG in body["diagnostics"]["warnings"]


def test_both_options_use_the_larger_ensemble_and_estimated_sigma():
    large = S.custom_analyze(SCATTER, **BASE, large_ensemble=True)
    both = S.custom_analyze(SCATTER, **BASE, adaptive_sigma=True, large_ensemble=True)
    assert both["adaptive_sigma"] is True and both["large_ensemble"] is True
    d = both["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["ensemble"]) == (900, 270, "900x270")
    assert d["sigma"] > S.SIGMA and d["plan_sigma"] == d["sigma"]
    assert any("Lab error scale" in a for a in both["assumptions"])
    assert any("larger history ensemble" in a.lower() for a in both["assumptions"])
    assert both["qoi"]["quantiles"] != large["qoi"]["quantiles"]
    w_large = np.log(large["qoi"]["quantiles"]["q95"] / large["qoi"]["quantiles"]["q05"])
    w_both = np.log(both["qoi"]["quantiles"]["q95"] / both["qoi"]["quantiles"]["q05"])
    assert w_both > w_large


def test_api_large_ensemble_flag(client):
    on = client.post("/api/custom/analyze", json=req(observations=SCATTER, large_ensemble=True))
    assert on.status_code == 200, on.text
    body = on.json()
    assert body["large_ensemble"] is True
    assert (body["diagnostics"]["n_phys"], body["diagnostics"]["n_conc"],
            body["diagnostics"]["ensemble"]) == (900, 270, "900x270")
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER))
    assert off.status_code == 200 and off.json()["large_ensemble"] is False
    assert off.json()["diagnostics"]["ensemble"] == "300x90"


# ---------------------------------------------------------------- flowing use between tests (opt-in)
def test_flow_uncertain_is_off_by_default(res):
    """Default keeps stagnant gaps and the old diagnostics; explicit off equals the default (timing aside)."""
    assert res["flow_uncertain"] is False and res["flow_blocked"] is False
    assert "structures" not in res["diagnostics"] and "mean_flow_fraction" not in res["diagnostics"]
    assert not any("Water may have been used between tests" in a for a in res["assumptions"])
    assert any("Between tests the line is assumed stagnant" in a for a in res["assumptions"])
    explicit = S.custom_analyze(OBS, **BASE, flow_uncertain=False)
    assert json.dumps(_no_timing(explicit), sort_keys=True) == json.dumps(_no_timing(res), sort_keys=True)
    assert explicit["qoi"]["quantiles"] == res["qoi"]["quantiles"]
    assert explicit["plan"] == res["plan"] and explicit["strategies"] == res["strategies"]
    ens = S._custom_ensemble(0.95, 0.22, 300, 0, False, 90)
    assert ens.struct is None and ens.flow_frac is None


def test_flow_uncertain_mixture_forecast_diagnostics_match_engine():
    """Option on: three equal structures, forecast comes from that mixture, diagnostics report weights and fraction."""
    off = S.custom_analyze(SCATTER, **BASE)
    on = S.custom_analyze(SCATTER, **BASE, flow_uncertain=True)
    assert on["flow_uncertain"] is True and on["flow_blocked"] is False and on["adaptive_sigma"] is False and on["large_ensemble"] is False
    d = on["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["n_scenarios"], d["ensemble"]) == (300, 90, 27000, "300x90")
    assert set(d["structures"]) == {"stagnant gaps (default)", "full-gap flowing use",
                                    "partial flowing use (fraction of each gap)"}
    assert sum(d["structures"].values()) == pytest.approx(1.0, abs=1e-3)
    assert 0 <= d["mean_flow_fraction"] <= 1
    assert any("Water may have been used between tests" in a for a in on["assumptions"])
    assert not any("Between tests the line is assumed stagnant" in a for a in on["assumptions"])
    assert on["qoi"]["quantiles"] != off["qoi"]["quantiles"]
    ens0 = S._custom_ensemble(0.95, 0.22, 300, 0, False, 90, True)
    assert ens0.struct is not None and ens0.struct_names == ["stagnant gaps (default)", "full-gap flowing use",
                                                             "partial flowing use (fraction of each gap)"]
    assert len(set(ens0.struct.tolist())) == 3 and ens0.flow_frac is not None
    assert np.all(ens0.flow_frac[ens0.struct == 0] == 0.0) and np.all(ens0.flow_frac[ens0.struct == 1] == 1.0)
    assert np.ptp(ens0.flow_frac[ens0.struct == 2]) > 0.2
    # forecast: matches a direct engine refit on the same three-structure posterior
    ens = S._copy_ens(ens0)
    tests = [StagnationTest(o["t_start"], o["tau"]) for o in SCATTER]
    update(ens, [(t, o["value"], o["dl"]) for t, o in zip(tests, SCATTER)], S.SIGMA, executed=tests)
    qoi = StagnationTest(float(on["qoi"]["t_start"]), float(on["qoi"]["tau"]))
    Pq = ens.unit_predict(tests + [qoi])[:, -1][:, None] * ens.conc[None, :]
    q = weighted_quantiles(Pq, ens.weights(), S.QUANTS)
    assert [on["qoi"]["quantiles"][k] for k in S.QKEYS] == pytest.approx(list(q), rel=2e-3)


def test_flow_uncertain_combines_with_large_wall_and_estimated_sigma():
    r = S.custom_analyze(SCATTER, **BASE, flow_uncertain=True, wall_uncertain=True, adaptive_sigma=True,
                         large_ensemble=True, budget=0)
    assert r["flow_uncertain"] is True and r["geometry"]["wall_uncertain"] is True
    assert r["adaptive_sigma"] is True and r["large_ensemble"] is True
    d = r["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["n_scenarios"], d["ensemble"]) == (900, 270, 243000, "900x270")
    assert len(d["structures"]) == 3 and abs(sum(d["structures"].values()) - 1) < 1e-2
    assert d["sigma"] > S.SIGMA and d["plan_sigma"] == d["sigma"]
    assert 0 <= d["mean_flow_fraction"] <= 1
    for txt in ("Water may have been used between tests", "wall thickness is treated as uncertain",
                "Lab error scale", "larger history ensemble"):
        assert any(txt.lower() in a.lower() for a in r["assumptions"])
    ens = S._custom_ensemble(0.95, 0.22, 900, 0, True, 270, True)
    assert ens.n_phys == 900 and ens.flow_frac is not None
    assert ens.wall_factor.min() >= S.WALL_UNCERTAINTY_SPAN[0] - 1e-12
    assert ens.wall_factor.max() <= S.WALL_UNCERTAINTY_SPAN[1] + 1e-12
    assert np.ptp(ens.wall_factor[ens.struct == 0]) > 0.1  # wall uncertainty inside each structure


def test_api_flow_uncertain_flag(client):
    on = client.post("/api/custom/analyze", json=req(observations=SCATTER, flow_uncertain=True, budget=0))
    assert on.status_code == 200, on.text
    body = on.json()
    assert body["flow_uncertain"] is True and len(body["diagnostics"]["structures"]) == 3
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER, budget=0))
    assert off.status_code == 200 and off.json()["flow_uncertain"] is False
    assert "structures" not in off.json()["diagnostics"]


def test_export_reports_flow_uncertain(client):
    state = client.post("/api/custom/analyze",
                        json=req(observations=SCATTER, flow_uncertain=True, budget=0)).json()
    md = client.post("/api/export", json={"state": state}).text
    assert "flowing use between tests allowed" in md
    assert "unknown flowing fraction" in md
    assert "Water may have been used between tests" in md
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER, budget=0)).json()
    md_off = client.post("/api/export", json={"state": off}).text
    assert "flowing use between tests allowed" not in md_off
    assert "Water may have been used between tests" not in md_off


# ---------------------------------------------------------------- steady flow ramp (opt-in)
def test_flow_ramp_is_off_by_default(res):
    """Default keeps the old path; explicit off equals default."""
    assert res["flow_ramp"] is False
    assert "structures" not in res["diagnostics"] and "mean_flow_slope" not in res["diagnostics"]
    assert not any("steadily rising pattern" in a for a in res["assumptions"])
    explicit = S.custom_analyze(OBS, **BASE, flow_ramp=False)
    assert explicit["qoi"]["quantiles"] == res["qoi"]["quantiles"]
    assert explicit["plan"] == res["plan"] and explicit["strategies"] == res["strategies"]
    ens = S._custom_ensemble(0.95, 0.22, 300, 0, False, 90)
    assert ens.struct is None and ens.flow_slope is None


def test_flow_ramp_four_structure_forecast_diagnostics_match_engine():
    """Option on: four structures with prior weights 1/6, 1/6, 1/6 and 1/2 (stagnant, full, partial, rising ramp), forecast from that mixture."""
    off = S.custom_analyze(SCATTER, **BASE)
    on = S.custom_analyze(SCATTER, **BASE, flow_ramp=True)
    assert on["flow_ramp"] is True and on["flow_uncertain"] is False and on["flow_blocked"] is False
    assert on["adaptive_sigma"] is False and on["large_ensemble"] is False
    d = on["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["n_scenarios"], d["ensemble"]) == (300, 90, 27000, "300x90")
    names = {"stagnant gaps (default)", "full-gap flowing use", "partial flowing use (fraction of each gap)",
             "steady rising flow ramp (start fraction and slope per gap)"}
    assert set(d["structures"]) == names
    assert sum(d["structures"].values()) == pytest.approx(1.0, abs=1e-3)
    assert 0 <= d["mean_flow_fraction"] <= 1 and 0 <= d["mean_flow_slope"] <= 0.28
    assert any("steadily rising pattern" in a for a in on["assumptions"])
    assert not any("Between tests the line is assumed stagnant" in a for a in on["assumptions"])
    assert on["qoi"]["quantiles"] != off["qoi"]["quantiles"]
    ens0 = S._custom_ensemble(0.95, 0.22, 300, 0, False, 90, False, True)
    assert ens0.struct is not None and ens0.struct_names == [
        "stagnant gaps (default)", "full-gap flowing use", "partial flowing use (fraction of each gap)",
        "steady rising flow ramp (start fraction and slope per gap)"]
    assert len(set(ens0.struct.tolist())) == 4 and ens0.flow_slope is not None
    assert np.all(ens0.flow_slope[ens0.struct != 3] == 0.0)
    assert np.all(ens0.flow_frac[ens0.struct == 0] == 0.0) and np.all(ens0.flow_frac[ens0.struct == 1] == 1.0)
    assert ens0.flow_slope[ens0.struct == 3].min() >= 0.05 and ens0.flow_slope[ens0.struct == 3].max() <= 0.28
    assert ens0.flow_frac[ens0.struct == 3].min() >= 0.0 and ens0.flow_frac[ens0.struct == 3].max() <= 0.30
    assert np.all(ens0.flow_order_last[ens0.struct == 2]) and not np.any(ens0.flow_order_last[ens0.struct == 3])
    assert ens0.log_prior_phys is not None
    p0 = np.exp(ens0.log_prior_phys - ens0.log_prior_phys.max())
    for i, expected in enumerate((1 / 6, 1 / 6, 1 / 6, 0.5)):
        assert p0[ens0.struct == i].sum() / p0.sum() == pytest.approx(expected)
    # forecast matches a direct engine refit on the same four-structure posterior
    ens = S._copy_ens(ens0)
    tests = [StagnationTest(o["t_start"], o["tau"]) for o in SCATTER]
    update(ens, [(t, o["value"], o["dl"]) for t, o in zip(tests, SCATTER)], S.SIGMA, executed=tests)
    qoi = StagnationTest(float(on["qoi"]["t_start"]), float(on["qoi"]["tau"]))
    Pq = ens.unit_predict(tests + [qoi])[:, -1][:, None] * ens.conc[None, :]
    q = weighted_quantiles(Pq, ens.weights(), S.QUANTS)
    assert [on["qoi"]["quantiles"][k] for k in S.QKEYS] == pytest.approx(list(q), rel=2e-3)


def test_flow_ramp_combines_with_large_wall_sigma_and_flow_option():
    r = S.custom_analyze(SCATTER, **BASE, flow_ramp=True, flow_uncertain=True, wall_uncertain=True,
                         adaptive_sigma=True, large_ensemble=True, budget=0)
    assert r["flow_ramp"] is True and r["flow_uncertain"] is True
    assert r["geometry"]["wall_uncertain"] is True and r["adaptive_sigma"] is True and r["large_ensemble"] is True
    d = r["diagnostics"]
    assert (d["n_phys"], d["n_conc"], d["n_scenarios"], d["ensemble"]) == (900, 270, 243000, "900x270")
    assert len(d["structures"]) == 4 and abs(sum(d["structures"].values()) - 1) < 1e-2
    assert d["sigma"] > S.SIGMA and d["plan_sigma"] == d["sigma"]
    assert 0 <= d["mean_flow_fraction"] <= 1 and 0 <= d["mean_flow_slope"] <= 0.28
    assert "ramp alternative is given half the prior weight" in S.FLOW_RAMP_ASSUMPTION
    for txt in ("steadily rising pattern", "wall thickness is treated as uncertain", "Lab error scale",
                "larger history ensemble"):
        assert any(txt.lower() in a.lower() for a in r["assumptions"])
    ens = S._custom_ensemble(0.95, 0.22, 900, 0, True, 270, True, True)
    assert ens.n_phys == 900 and ens.flow_slope is not None and len(set(ens.struct.tolist())) == 4
    assert ens.wall_factor.min() >= S.WALL_UNCERTAINTY_SPAN[0] - 1e-12
    assert ens.wall_factor.max() <= S.WALL_UNCERTAINTY_SPAN[1] + 1e-12
    assert np.ptp(ens.wall_factor[ens.struct == 0]) > 0.1  # wall uncertainty inside each structure


FALLING_SOAK = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=3, tau=3, value=6.0, dl=0.5),
                dict(t_start=6, tau=3, value=3.0, dl=0.5), dict(t_start=9, tau=3, value=1.8, dl=0.5)]


def test_flow_options_blocked_on_real_lab_soak_schedules(client):
    """Both real lab schedules (EPA Fig2b, Huang 2018) have no idle gap: flow is blocked and the stagnant answer is used."""
    cases = [("epa_fig2b", epa_fig2b_rows(), EPA2B_KW), ("huang", huang_hdpe_rows(), HUANG_KW)]
    for name, rows, kw in cases:
        off = S.custom_analyze(rows, **kw)
        assert off["flow_blocked"] is False, name
        assert not any("STAGNANT" in w for w in off["diagnostics"]["warnings"]), name
        for flag in ("flow_uncertain", "flow_ramp"):
            r = S.custom_analyze(rows, **kw, **{flag: True})
            assert r["flow_blocked"] is True and r["diagnostics"]["flow_blocked"] is True, (name, flag)
            hits = [x for x in r["diagnostics"]["warnings"] if x.startswith("STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED")]
            assert len(hits) == 1, (name, flag)
            assert "flow answer is not supported by this protocol" in hits[0]
            assert "blocked the flow option and used the stagnant answer instead" in hits[0]
            assert "Use the stagnant answer, not a flow estimate" in hits[0]
            assert "flow switch stays on" in hits[0]
            assert "structures" not in r["diagnostics"] and "mean_flow_fraction" not in r["diagnostics"]
            assert r["qoi"]["quantiles"] == off["qoi"]["quantiles"], (name, flag)
            assert any("Flow option chosen by the user, but the entered tests form a stagnant soak protocol" in a
                       for a in r["assumptions"])
            assert not any("steadily rising pattern" in a or "Water may have been used between tests" in a
                           for a in r["assumptions"])
        r = S.custom_analyze(rows, **kw, wall_uncertain=True, adaptive_sigma=True, large_ensemble=True,
                             flow_uncertain=True, flow_ramp=True)
        same_no_flow = S.custom_analyze(rows, **kw, wall_uncertain=True, adaptive_sigma=True, large_ensemble=True)
        assert r["flow_blocked"] is True and "structures" not in r["diagnostics"]
        assert r["qoi"]["quantiles"] == same_no_flow["qoi"]["quantiles"]
        assert r["geometry"]["wall_uncertain"] is True and r["adaptive_sigma"] is True and r["large_ensemble"] is True
        md = client.post("/api/export", json={"state": r}).text
        assert "STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED" in md, name
        assert "Flow option blocked" in md and "flow answer is not supported" in md
        assert "steady rising flow ramp allowed between tests" not in md
        assert "Mean flow fraction:" not in md


def test_simulated_falling_soak_blocks_flow_options():
    """A pure simulated falling series on a back-to-back soak schedule is blocked, like the real lab schedules."""
    off = S.custom_analyze(FALLING_SOAK, **BASE)
    for flags in (dict(flow_uncertain=True), dict(flow_ramp=True)):
        r = S.custom_analyze(FALLING_SOAK, **BASE, **flags)
        assert r["flow_blocked"] is True
        assert "structures" not in r["diagnostics"] and "mean_flow_fraction" not in r["diagnostics"]
        assert r["qoi"]["quantiles"] == off["qoi"]["quantiles"]
        assert any(w.startswith("STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED") for w in r["diagnostics"]["warnings"])


def test_flow_option_stagnant_block_not_triggered_with_idle_gaps():
    """Ordinary schedules with idle gaps are not blocked: the flow mixture still runs."""
    r = S.custom_analyze(OBS, **BASE, flow_ramp=True)
    assert r["flow_blocked"] is False and "structures" in r["diagnostics"]
    assert not any("STAGNANT SOAK PROTOCOL" in w for w in r["diagnostics"]["warnings"])
    r2 = S.custom_analyze(SCATTER, **BASE, flow_uncertain=True, budget=0)
    assert r2["flow_blocked"] is False and "structures" in r2["diagnostics"]
    assert not any("STAGNANT SOAK PROTOCOL" in w for w in r2["diagnostics"]["warnings"])


RAMP_FALL_MSG = ("RAMP OPTION LIMIT. The ramp option only models a rising flow fraction between tests; it has no "
                  "falling-ramp case. For a falling flow the ramp option does not apply, and a flow answer is not "
                  "supported. The four-case mixture still runs.")
FALLING_GAPS = [dict(t_start=0, tau=3, value=20.0, dl=0.5), dict(t_start=4, tau=3, value=10.0, dl=0.5),
                dict(t_start=8, tau=3, value=5.0, dl=0.5), dict(t_start=12, tau=3, value=2.5, dl=0.5)]


def test_ramp_option_limit_warning_on_falling_data(client):
    """Ramp option on a falling series with idle gaps: mixture still runs, plain limit line in step 3 and export."""
    r = S.custom_analyze(FALLING_GAPS, **BASE, flow_ramp=True, budget=0)
    assert r["flow_blocked"] is False and "structures" in r["diagnostics"]
    assert RAMP_FALL_MSG in r["diagnostics"]["warnings"]
    assert not any("RAMP OPTION" in v for v in r["options_not_used"].values())
    md = S.export_markdown(r)
    assert f"WARNING: {RAMP_FALL_MSG}" in md
    assert RAMP_FALL_MSG not in S.custom_analyze(SCATTER, **BASE, flow_ramp=True, budget=0)["diagnostics"]["warnings"]
    api = client.post("/api/custom/analyze", json=req(observations=FALLING_GAPS, flow_ramp=True, budget=0))
    assert api.status_code == 200
    assert RAMP_FALL_MSG in api.json()["diagnostics"]["warnings"]


def test_general_model_limit_line_in_step3_and_export_for_every_mode(client):
    """Batch exposure and sealed outer wall are always stated as model limits, with no extra switch."""
    msg = S.MODEL_LIMIT_LINE
    assert "batch exposure" in msg and "sealed outer pipe wall" in msg and "No switch" in msg
    custom = S.custom_analyze(OBS, **BASE, budget=0)
    field = S.field_analyze(budget=0)
    epa = S.epa_analyze(budget=0)
    for r in (custom, field, epa):
        assert msg in r["diagnostics"]["warnings"]
        md = S.export_markdown(r)
        assert f"- WARNING: {msg}" in md
    api = client.post("/api/custom/analyze", json=req(budget=0))
    assert api.status_code == 200 and msg in api.json()["diagnostics"]["warnings"]
    exp = client.post("/api/export", json={"state": api.json()})
    assert exp.status_code == 200 and f"- WARNING: {msg}" in exp.text
    assert "batch" not in [k.lower() for k in api.json()["options_not_used"]]
    assert "sealed" not in [k.lower() for k in api.json()["options_not_used"]]


def test_api_flow_ramp_flag(client):
    on = client.post("/api/custom/analyze", json=req(observations=SCATTER, flow_ramp=True, budget=0))
    assert on.status_code == 200, on.text
    body = on.json()
    assert body["flow_ramp"] is True and len(body["diagnostics"]["structures"]) == 4
    assert "mean_flow_slope" in body["diagnostics"]
    flow3 = client.post("/api/custom/analyze", json=req(observations=SCATTER, flow_uncertain=True, budget=0))
    assert flow3.status_code == 200 and len(flow3.json()["diagnostics"]["structures"]) == 3
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER, budget=0))
    assert off.status_code == 200 and off.json()["flow_ramp"] is False
    assert "structures" not in off.json()["diagnostics"]


def test_export_reports_flow_ramp(client):
    state = client.post("/api/custom/analyze",
                        json=req(observations=SCATTER, flow_ramp=True, budget=0)).json()
    md = client.post("/api/export", json={"state": state}).text
    assert "steady rising flow ramp allowed between tests" in md
    assert "steady rising ramp across gaps" in md
    assert "Water may have been used between tests in a steadily rising pattern" in md
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER, budget=0)).json()
    md_off = client.post("/api/export", json={"state": off}).text
    assert "steady rising flow ramp allowed between tests" not in md_off
    assert "steadily rising pattern" not in md_off


def test_export_reports_ensemble_sigma_structure_and_flow_fields(client):
    """Export shows the ensemble size, plan sigma, structure list and mean flow fraction/slope for each option."""
    state = client.post("/api/custom/analyze", json=req(observations=SCATTER, flow_ramp=True, flow_uncertain=True,
                                                           adaptive_sigma=True, budget=0)).json()
    md = client.post("/api/export", json={"state": state}).text
    d = state["diagnostics"]
    assert (f"History ensemble size: {d['n_phys']} physics draws x {d['n_conc']} concentration levels = "
            f"{d['n_scenarios']} scenarios") in md
    assert f"forecast sigma = {d['sigma']}" in md and f"plan sigma = {d['plan_sigma']}" in md
    assert "Structure list (posterior weights):" in md
    for name in d["structures"]:
        assert f"{name}:" in md
    assert f"Mean flow fraction: {d['mean_flow_fraction']}" in md
    assert f"mean flow slope per gap: {d['mean_flow_slope']}" in md
    assert "the ramp gets half the prior weight and the other three one-sixth each (not equal weights)." in md
    assert "this ramp mixture replaces it" in md
    # Three-structure flow option: lists the three structures and fraction; slope is marked not modelled.
    flow3 = client.post("/api/custom/analyze", json=req(observations=SCATTER, flow_uncertain=True, budget=0)).json()
    md3 = client.post("/api/export", json={"state": flow3}).text
    d3 = flow3["diagnostics"]
    assert "Structure list (posterior weights):" in md3 and "steady rising flow ramp" not in md3
    assert f"Mean flow fraction: {d3['mean_flow_fraction']}" in md3
    assert "mean flow slope per gap: not modelled (no ramp structure)" in md3
    # Default: no flow structures, but ensemble size and plan sigma are still reported.
    state0 = client.post("/api/custom/analyze", json=req(observations=SCATTER, budget=0)).json()
    md0 = client.post("/api/export", json={"state": state0}).text
    assert (f"History ensemble size: 300 physics draws x 90 concentration levels = 27000 scenarios.") in md0
    assert f"plan sigma = {state0['diagnostics']['plan_sigma']}" in md0
    assert "Structure list: stagnant gaps only (default)" in md0
    assert "Mean flow fraction:" not in md0


def test_export_reports_large_ensemble(client):
    state = client.post("/api/custom/analyze", json=req(observations=SCATTER, large_ensemble=True)).json()
    md = client.post("/api/export", json={"state": state}).text
    assert "larger history ensemble" in md
    assert "900 physics draws x 270 concentration levels" in md
    off = client.post("/api/custom/analyze", json=req(observations=SCATTER)).json()
    md_off = client.post("/api/export", json={"state": off}).text
    assert "Options chosen by the user: the forecast and the sampling plan use a larger history ensemble" not in md_off
    assert "History ensemble size: 300 physics draws x 90 concentration levels = 27000 scenarios" in md_off


@pytest.mark.parametrize("kw,msg", [
    (dict(material="PVC"), "polyethylene"),
    (dict(material="copper"), "polyethylene"),
    (dict(inner_radius_cm=0.1), "Inner radius"),
    (dict(inner_radius_cm=4.0), "Inner radius"),
    (dict(wall_cm=0.05), "Wall"),
    (dict(wall_cm=1.5), "Wall"),
    (dict(inner_radius_cm=float("nan")), "Inner radius"),
])
def test_invalid_geometry_rejected(kw, msg):
    with pytest.raises(ValueError, match=msg):
        S.custom_analyze(OBS, **{**BASE, **kw})


# ---------------------------------------------------------------- forecast day and schedule
@pytest.mark.parametrize("day,msg", [(0, "Forecast day"), (400, "Forecast day"), (40.5, "whole day"),
                                     (8, "finish by day 8"), (float("inf"), "Forecast day")])
def test_invalid_forecast_day(day, msg):
    with pytest.raises(ValueError, match=msg):
        S.custom_analyze(OBS, **{**BASE, "forecast_day": day})


def test_no_room_for_tests_warns_but_still_forecasts():
    r = S.custom_analyze(OBS, **{**BASE, "forecast_day": 12})
    assert r["plan"] == [] and any("NO ROOM" in w for w in r["diagnostics"]["warnings"])
    assert r["qoi"]["quantiles"]["q95"] > 0


def test_long_horizon_warns():
    r = S.custom_analyze(OBS, **{**BASE, "forecast_day": 200})
    assert any("LONG HORIZON" in w for w in r["diagnostics"]["warnings"])


def test_overlap_message_names_rows():
    bad = [dict(t_start=0, tau=3, value=1, dl=0.5), dict(t_start=2, tau=1, value=1, dl=0.5)]
    with pytest.raises(ValueError, match="Rows 1 and 2 overlap"):
        S.custom_analyze(bad, **BASE)


def test_flush_log_confirmation_required():
    with pytest.raises(ValueError, match="Confirm"):
        S.custom_analyze(OBS, **{**BASE, "flush_log_confirmed": False})


def test_detection_limit_required_for_sampled_rows():
    with pytest.raises(ValueError, match="detection limit"):
        S.custom_analyze([dict(t_start=0, tau=3, value=5)], **BASE)


def test_unsampled_flush_needs_no_dl_and_changes_result(res):
    extra = OBS + [dict(t_start=10, tau=1, value=None, dl=None, sampled=False)]
    r = S.custom_analyze(extra, **BASE)
    assert r["observations"][-1]["sampled"] is False
    assert r["now"] == 11 and r["qoi"]["quantiles"] != res["qoi"]["quantiles"]


def test_all_unsampled_rejected():
    with pytest.raises(ValueError, match="sampled"):
        S.custom_analyze([dict(t_start=0, tau=3, value=None, dl=None, sampled=False)], **BASE)


def test_empty_observations_rejected():
    with pytest.raises(ValueError, match="at least one"):
        S.custom_analyze([], **BASE)


# ---------------------------------------------------------------- non-detects
def test_non_detect_is_censored_not_zero():
    nd = S.custom_analyze([dict(t_start=0, tau=3, value=None, dl=0.5)], **BASE)
    zero = S.custom_analyze([dict(t_start=0, tau=3, value=0.0, dl=0.5)], **BASE)
    assert nd["observations"][0]["value"] is None
    assert nd["qoi"]["quantiles"]["q95"] > 0  # a non-detect is not proof of absence
    assert any("absence" in w.lower() for w in nd["diagnostics"]["warnings"])
    assert zero["qoi"]["quantiles"] == nd["qoi"]["quantiles"]  # values below the DL are censored by the engine


def test_non_detect_dl_matters():
    lo = S.custom_analyze([dict(t_start=0, tau=3, value=None, dl=0.1)], **BASE)
    hi = S.custom_analyze([dict(t_start=0, tau=3, value=None, dl=50)], **BASE)
    assert hi["qoi"]["quantiles"]["q95"] > lo["qoi"]["quantiles"]["q95"]


def test_mismatch_flag_reported_for_impossible_data():
    # a large rise after a tiny result cannot come from a stagnant wall reservoir
    r = S.custom_analyze([dict(t_start=0, tau=3, value=0.6, dl=0.5), dict(t_start=4, tau=1 / 3, value=900, dl=0.5)],
                         **BASE)
    assert r["diagnostics"]["mismatch"] is True
    assert any("MISMATCH" in w for w in r["diagnostics"]["warnings"])


# ---------------------------------------------------------------- CSV
def test_template_parses_and_runs():
    p = S.parse_custom_csv(S.CSV_TEMPLATE)
    assert p["n_rows"] == 4
    o = p["observations"]
    assert o[0] == dict(t_start=0.0, tau=3.0, value=12.5, dl=0.5, sampled=True, source="user")
    assert o[2]["sampled"] is False and o[2]["dl"] is None       # unsampled flush
    r = S.custom_analyze(o, **BASE)
    assert r["mode"] == "custom" and len(r["observations"]) == 4
    assert r["diagnostics"]["mismatch"] is False  # placeholder rows are physically consistent with the model


def test_csv_non_detect_forms():
    p = S.parse_custom_csv("flush_day,stagnation_hours,result,detection_limit\n0,72,ND,0.5\n4,24,<0.3,\n6,24,,0.5\n")
    o = p["observations"]
    assert [x["value"] for x in o] == [None, None, None]
    assert [x["dl"] for x in o] == [0.5, 0.3, 0.5]


def test_csv_hours_converted_to_days_and_bom_and_spaces():
    p = S.parse_custom_csv("﻿Flush Day, Stagnation Hours ,Result,Detection Limit\n0, 8 ,3.2, 0.5\n2,48,nd,0.5\n")
    assert p["observations"][0]["tau"] == pytest.approx(1 / 3)
    assert p["observations"][1]["tau"] == 2.0 and p["observations"][1]["value"] is None


def test_csv_below_dl_value_noted():
    p = S.parse_custom_csv("flush_day,stagnation_hours,result,detection_limit\n0,72,0.2,0.5\n")
    assert p["notes"] and "censored" in p["notes"][0]


@pytest.mark.parametrize("text,msg", [
    ("", "empty"),
    ("# only a comment\n", "no rows"),
    ("day,hours,value\n0,72,1\n", "header must include"),
    ("flush_day,stagnation_hours,result,detection_limit,units\n0,72,1,0.5,mg/L\n", "unknown column"),
    ("flush_day,stagnation_hours,result,detection_limit\n", "no data rows"),
    ("flush_day,stagnation_hours,result,detection_limit\n0,72,abc,0.5\n", "Line 2: result 'abc'"),
    ("flush_day,stagnation_hours,result,detection_limit\n0,72,1,\n", "Line 2: a sampled row needs"),
    ("flush_day,stagnation_hours,result,detection_limit\n0,0,1,0.5\n", "stagnation_hours must be"),
    ("flush_day,stagnation_hours,result,detection_limit\n-1,72,1,0.5\n", "non-negative"),
    ("flush_day,stagnation_hours,result,detection_limit\n0,72,1,500,0.5\n", "more cells"),
    ("flush_day,stagnation_hours,result,detection_limit\n0,72,<0.3,0.5\n", "disagrees"),
    ("flush_day,stagnation_hours,result,detection_limit,sampled\n0,72,1,0.5,maybe\n", "yes or no"),
    ("flush_day,stagnation_hours,result,detection_limit,sampled\n0,72,,,no\n", "No row is sampled"),
    ("flush_day,stagnation_hours,result,detection_limit\n4,24,6,0.5\n0,72,12,0.5\n", "Line 3: flush_day 0 is before line 2"),
    ("flush_day,stagnation_hours,result,detection_limit\n0,72,12,0.5\n0,24,6,0.5\n", "Line 3: the flush on day 0 overlaps"),
])
def test_csv_errors(text, msg):
    with pytest.raises(ValueError, match=msg):
        S.parse_custom_csv(text)


def test_csv_row_limit():
    body = "flush_day,stagnation_hours,result,detection_limit\n" + "".join(f"{i},24,1,0.5\n" for i in range(41))
    with pytest.raises(ValueError, match="At most 40"):
        S.parse_custom_csv(body)


# ---------------------------------------------------------------- bad-input safety
BAD_OBS = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=4, tau=1, value=6.0, dl=0.5),
           dict(t_start=7, tau=3, value=8.0, dl=0.5)]


@pytest.mark.parametrize("kwargs,detail", [
    (dict(wall_cm=0), "Wall thickness must be 0.1-1 cm (got 0)."),
    (dict(wall_cm=-0.2), "Wall thickness must be 0.1-1 cm (got -0.2)."),
    (dict(wall_cm=1e6), "Wall thickness must be 0.1-1 cm (got 1e+06)."),
    (dict(wall_cm="abc"), "Enter a number for the wall thickness in cm (0.1-1)."),
    (dict(inner_radius_cm=0), "Inner radius must be 0.3-3 cm (got 0)."),
    (dict(inner_radius_cm=-1), "Inner radius must be 0.3-3 cm (got -1)."),
    (dict(inner_radius_cm="abc"), "Enter a number for the inner radius in cm (0.3-3)."),
])
def test_api_bad_geometry_gets_plain_message(client, kwargs, detail):
    r = client.post("/api/custom/analyze", json=req(**kwargs))
    assert r.status_code == 422
    assert r.json()["detail"] == detail


@pytest.mark.parametrize("field,detail", [
    ("wall_cm", "Enter the wall thickness in cm (0.1-1)."),
    ("inner_radius_cm", "Enter the inner radius in cm (0.3-3)."),
])
def test_api_missing_or_null_geometry_refused(client, field, detail):
    body = req()
    body.pop(field)
    r = client.post("/api/custom/analyze", json=body)
    assert r.status_code == 422 and r.json()["detail"] == detail
    body[field] = None
    r2 = client.post("/api/custom/analyze", json=body)
    assert r2.status_code == 422 and r2.json()["detail"] == detail


def test_service_missing_geometry_refused():
    with pytest.raises(ValueError, match=r"Enter the inner radius in cm \(0\.3-3\)\."):
        S.custom_analyze(OBS, forecast_day=40, flush_log_confirmed=True)
    with pytest.raises(ValueError, match=r"Enter the wall thickness in cm \(0\.1-1\)\."):
        S.custom_analyze(OBS, inner_radius_cm=0.95, forecast_day=40, flush_log_confirmed=True)


def test_out_of_order_days_refused(client):
    bad = [BAD_OBS[0], BAD_OBS[2], BAD_OBS[1]]
    detail = "Row 3 starts on day 4, before row 2 on day 7. Enter rows in time order, earliest flush first."
    with pytest.raises(ValueError, match="time order"):
        S.custom_analyze(bad, **BASE)
    r = client.post("/api/custom/analyze", json=req(observations=bad))
    assert r.status_code == 422 and r.json()["detail"] == detail


def test_same_day_twice_names_both_rows_and_refuses(client):
    bad = [BAD_OBS[0], dict(t_start=0, tau=1, value=6.0, dl=0.5)]
    detail = ("Rows 1 and 2 overlap: the test flushed on day 0 stands until day 3, but the next flush is on "
              "day 0. Each flush ends the previous stagnation; correct the days or stagnation times.")
    with pytest.raises(ValueError, match="Rows 1 and 2 overlap"):
        S.custom_analyze(bad, **BASE)
    r = client.post("/api/custom/analyze", json=req(observations=bad))
    assert r.status_code == 422 and r.json()["detail"] == detail


def test_csv_order_and_overlap_api_refused(client):
    for text, needle in [
        ("flush_day,stagnation_hours,result,detection_limit\n4,24,6,0.5\n0,72,12,0.5\n", "time order"),
        ("flush_day,stagnation_hours,result,detection_limit\n0,72,12,0.5\n0,24,6,0.5\n", "overlaps"),
    ]:
        r = client.post("/api/custom/parse_csv", json={"text": text})
        assert r.status_code == 422 and needle in r.json()["detail"]


@pytest.mark.parametrize("kwargs,detail", [
    (dict(observations=[dict(t_start="abc", tau=3, value=12, dl=0.5)]),
     "Invalid input. Test start (day) (row 1): must be a number."),
    (dict(observations=[dict(t_start=0, tau="abc", value=12, dl=0.5)]),
     "Invalid input. Stagnation (days) (row 1): must be a number."),
    (dict(observations=[dict(t_start=0, tau=3, value="abc", dl=0.5)]),
     "Invalid input. Measured value (row 1): must be a number."),
    (dict(observations=[dict(t_start=0, tau=3, value=12, dl="abc")]),
     "Invalid input. Detection limit (row 1): must be a number."),
    (dict(budget="abc"), "Invalid input. Lab budget: must be a whole number from 0 to 10."),
    (dict(forecast_day="abc"), "Invalid input. Forecast day: must be a whole day from 1 to 365."),
])
def test_api_text_in_number_fields_gets_plain_message(client, kwargs, detail):
    r = client.post("/api/custom/analyze", json=req(**kwargs))
    assert r.status_code == 422 and r.json()["detail"] == detail


def test_service_budget_and_forecast_text_rejected():
    with pytest.raises(ValueError, match="Lab budget must be a whole number from 0 to 10"):
        S.custom_analyze(OBS, **{**BASE, "budget": "abc"})
    with pytest.raises(ValueError, match="Enter the forecast day as a number"):
        S.custom_analyze(OBS, **{**BASE, "forecast_day": "abc"})


@pytest.mark.parametrize("dl,needle", [
    (0, "Row 1: the detection limit must be a positive number (for example 0.5)."),
    (-0.1, "Row 1: the detection limit must be a positive number (for example 0.5)."),
    (1e-12, "Row 1: detection limit 1e-12 ug/L is below the supported minimum (1e-06 ug/L). Check the units."),
    (1e-300, "is below the supported minimum (1e-06 ug/L). Check the units."),
    (1e300, "is above the solubility of benzene in water (about 1.79e+06 ug/L). Check the units."),
])
def test_bad_detection_limits_refused(client, dl, needle):
    bad = [dict(t_start=0, tau=3, value=12.0, dl=dl)]
    with pytest.raises(ValueError, match="detection limit"):
        S.custom_analyze(bad, **BASE)
    r = client.post("/api/custom/analyze", json=req(observations=bad))
    assert r.status_code == 422 and needle in r.json()["detail"]


def test_zero_detection_limit_not_silently_defaulted(client):
    bad = [dict(t_start=0, tau=3, value=12.0, dl=0)]
    r = client.post("/api/custom/analyze", json=req(observations=bad))
    assert r.status_code == 422 and "positive number" in r.json()["detail"]


@pytest.mark.parametrize("value,needle", [
    (1e300, "Row 1: measured value 1e+300 ug/L is above the solubility of benzene in water (about 1.79e+06 ug/L). Check the units."),
    (1e7, "is above the solubility of benzene in water"),
    (-1, "Row 1: measured value must be a non-negative number (blank or 'ND' for a non-detect)."),
])
def test_bad_measured_values_refused(client, value, needle):
    bad = [dict(t_start=0, tau=3, value=value, dl=0.5)]
    with pytest.raises(ValueError, match="measured value"):
        S.custom_analyze(bad, **BASE)
    r = client.post("/api/custom/analyze", json=req(observations=bad))
    assert r.status_code == 422 and needle in r.json()["detail"]


def test_result_below_own_dl_warns_and_still_runs(client):
    bad = [dict(t_start=0, tau=3, value=0.2, dl=0.5)]
    r = S.custom_analyze(bad, **{**BASE, "budget": 0})
    expected = ("Row 1: result 0.2 ug/L is below its detection limit 0.5 ug/L. It is treated as a non-detect "
                "(censored below 0.5 ug/L), not as a measured value.")
    assert expected in r["diagnostics"]["warnings"]
    assert r["qoi"]["quantiles"]["q50"] > 0
    api = client.post("/api/custom/analyze", json=req(observations=bad, budget=0))
    assert api.status_code == 200
    assert expected in api.json()["diagnostics"]["warnings"]


def test_zero_stagnation_refused_with_clear_message(client):
    bad = [dict(t_start=0, tau=0, value=12.0, dl=0.5)]
    expected = "Row 1: stagnation must be more than 0 and at most 30 days (0-720 hours)."
    with pytest.raises(ValueError, match=r"Row 1: stagnation must be more than 0 and at most 30 days"):
        S.custom_analyze(bad, **BASE)
    r = client.post("/api/custom/analyze", json=req(observations=bad))
    assert r.status_code == 422 and r.json()["detail"] == expected


def test_one_row_and_zero_budget_warn_but_run():
    one = S.custom_analyze([BAD_OBS[0]], **{**BASE, "budget": 0})
    assert any("Only 1 detected result" in w for w in one["diagnostics"]["warnings"])
    assert one["qoi"]["quantiles"]["q50"] > 0
    zero = S.custom_analyze(BAD_OBS, **{**BASE, "budget": 0})
    assert zero["plan"] == [] and zero["qoi"]["quantiles"]["q50"] > 0


def test_client_bad_input_checks_and_messages_present():
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    for text in [
        "Lab budget must be a whole number from 0 to 10.",
        "Enter rows in time order, earliest flush first.",
        "overlap: the test flushed on day ",
        "the detection limit must be a positive number (for example 0.5).",
        "is above the solubility of benzene in water",
        "Check the units.",
        "below its detection limit",
        "How long the water stands before you take the sample",
        "must be a whole number of hours from 1 to 2000.",
        "Past 168 hours the middle can sit low in one run. It is not low on average. Treat the range as the answer.",
        "Use a larger history ensemble",
        "id=\"cu-wait-big\"",
        "data-wait-big",
        "useLargerEnsemble",
        "C.largeEns = true",
        "id=\"field-wait\"",
        "forecast_stagnation_hours: +S.field.waitHours",
        "forecast_stagnation_hours: +C.waitHours",
        "id=\"cu-wait\"",
        "Units changed to ",
        "Numbers were not converted. Check that every result and detection limit is in ",
    ]:
        assert text in js
    assert "Math.round(+e.target.value)" not in js
    assert "isFinite(b) ? Math.max(0, Math.min(10, b)) : 3" not in js
    assert "S.meta.custom.dl_range_ugL" in js
    assert "const B = +(epa ? S.epa.budget : LS().budget)" in js


# ---------------------------------------------------------------- API
def test_api_analyze_and_meta(client):
    m = client.get("/api/meta").json()["custom"]
    assert set(m["materials"]) == {"HDPE", "PEX"} and m["units"] == ["ug/L", "mg/L"]
    r = client.post("/api/custom/analyze", json=req())
    assert r.status_code == 200, r.text
    assert r.json()["mode"] == "custom"


@pytest.mark.parametrize("kw", [dict(flush_log_confirmed=False), dict(material="PVC"), dict(wall_cm=2.0),
                                dict(forecast_day=5), dict(units="ppb"), dict(observations=[]),
                                dict(budget=11), dict(inner_radius_cm=-1)])
def test_api_rejects_invalid(client, kw):
    r = client.post("/api/custom/analyze", json=req(**kw))
    assert r.status_code == 422 and r.json()["detail"]


def test_api_csv_and_template(client):
    t = client.get("/api/custom/template.csv")
    assert t.status_code == 200 and t.headers["content-type"].startswith("text/csv")
    assert "attachment" in t.headers["content-disposition"]
    p = client.post("/api/custom/parse_csv", json={"text": t.text})
    assert p.status_code == 200 and p.json()["n_rows"] == 4
    bad = client.post("/api/custom/parse_csv", json={"text": "a,b\n1,2\n"})
    assert bad.status_code == 422 and "header" in bad.json()["detail"]


def test_api_frames_custom_geometry(client, res):
    h = res["histories"][0]
    body = dict(D_cm2_s=h["D_cm2_s"], K=h["K"], C_exp=h["C_exp"], T_exp_days=h["T_exp_days"],
                tests=[dict(t_start=o["t_start"], tau=o["tau"]) for o in res["observations"]],
                material="HDPE", inner_radius_cm=0.95, wall_cm=0.22)
    r = client.post("/api/custom/frames", json=body)
    assert r.status_code == 200, r.text
    fr = r.json()
    assert fr["inner_radius_cm"] == pytest.approx(0.95)
    assert fr["outer_radius_cm"] == pytest.approx(0.95 + 0.22)
    bad = client.post("/api/custom/frames", json={**body, "material": "PVC"})
    assert bad.status_code == 422


def test_export_custom_labels_and_units(client):
    mg = [dict(o, value=None if o["value"] is None else o["value"] / 1000, dl=o["dl"] / 1000) for o in OBS]
    state = client.post("/api/custom/analyze", json=req(observations=mg, units="mg/L")).json()
    r = client.post("/api/export", json={"state": state})
    assert r.status_code == 200
    md = r.text
    assert "USER-PROVIDED" in md and "entered in mg/L" in md and "analysed in ug/L" in md
    assert "SIMULATED" in md
    assert "Flush and sampling history confirmed complete by the user: yes" in md
    assert "| 0 | 72 | yes | 0.012 | 0.0005 | 12 |" in md
    assert "ND (<0.0005)" in md
    assert "Pipe geometry is from the paper's SI Table S1" not in md
    assert "not certify" in md.lower()


# ------------------------------------------- "What this answer rests on" and option check
README_ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True),
]
README_KW = dict(units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
                 forecast_day=57.0, flush_log_confirmed=True)


def test_rests_on_custom_example_exact_words(client):
    r = S.custom_analyze(README_ROWS, budget=3, **README_KW)
    ro = r["answer_rests_on"]
    assert ro["title"] == "What this answer rests on"
    assert ro["forecast_line"] == "Median 4.26 ug/L, 90% range 3.16–5.50 ug/L (day-57 forecast; How long the water stands before you take the sample: 72 hours; simulated)."
    assert ro["options_used_line"] == "Options used: none. All five option switches are off."
    assert ro["options_blocked_line"] == "Options blocked or with no effect: none."
    assert ro["warnings_top"] == [
        "Exposure duration sits at the top edge of its modelled range (60% of weight in the outer 10%), so the forecast may be biased.",
        "Wall diffusivity D sits at the top edge of its modelled range (46% of weight in the outer 10%), so the forecast may be biased.",
    ]
    assert ro["warnings_total"] == 3
    assert ro["warnings_line"] == (
        "Warnings that matter most: 1) Exposure duration sits at the top edge of its modelled range (60% of weight in the "
        "outer 10%), so the forecast may be biased. 2) Wall diffusivity D sits at the top edge of its modelled range "
        "(46% of weight in the outer 10%), so the forecast may be biased. 1 more warning in the full list below.")
    sens = ro["sensitivity"]
    assert sens["status"] == "done" and sens["most"] == "adaptive_sigma" and sens["least"] == "flow_ramp"
    assert sens["most_label"] == "lab-noise option" and sens["least_label"] == "rising-flow option"
    assert sens["line"] == (
        "In a one-at-a-time check from all options off, the lab-noise option moved this answer the most: 90% range from "
        "3.16–5.50 to 1.65–6.70 ug/L. The rising-flow option barely moved it: 90% range from 3.16–5.50 to 3.17–5.62 ug/L.")
    assert all(o["status"] == "used" and o["movement"] is not None for o in sens["options"])
    assert len(sens["options"]) == 5
    assert sens["options"][0]["movement"] > sens["options"][4]["movement"]  # lab noise > rising flow
    md = client.post("/api/export", json={"state": r}).text
    assert "## What this answer rests on" in md
    for line in (ro["forecast_line"], ro["options_used_line"], ro["options_blocked_line"], ro["warnings_line"], sens["line"]):
        assert line in md
    block = md.split("## What this answer rests on", 1)[1].split("## Recommended", 1)[0]
    assert f"- Forecast: {ro['forecast_line']}" in block
    assert f"- {sens['line']}" in block


def test_rests_on_epa_fig2b_real_case_exact_words(client):
    preset = client.get("/api/custom/epa_fig2b")
    assert preset.status_code == 200
    p = preset.json()
    assert p["units"] == "mg/L" and p["inner_radius_cm"] == 0.794 and p["wall_cm"] == 0.239
    assert p["forecast_day"] == 24.0 and p["budget"] == 3
    assert len(p["observations"]) == 17 and all(o["sampled"] for o in p["observations"])
    assert p["observations"][0]["t_start"] == 0.0 and p["observations"][0]["tau"] == 1.0
    assert all(o["dl"] == S.LAB_DL_MGL for o in p["observations"])
    body = dict(observations=p["observations"], budget=p["budget"], objective=p["objective"], threshold=p["threshold"],
                units=p["units"], material=p["material"], inner_radius_cm=p["inner_radius_cm"], wall_cm=p["wall_cm"],
                forecast_day=p["forecast_day"], flush_log_confirmed=True)
    resp = client.post("/api/custom/analyze", json=body)
    assert resp.status_code == 200, resp.text
    r = resp.json()
    ro = r["answer_rests_on"]
    assert ro["forecast_line"] == "Median 2573 ug/L, 90% range 2116–2876 ug/L (day-24 forecast; How long the water stands before you take the sample: 72 hours; simulated)."
    assert ro["options_used_line"] == "Options used: none. All five option switches are off."
    assert ro["options_blocked_line"] == "Options blocked or with no effect: none."
    assert ro["warnings_top"] == [
        "Exposure concentration sits at the top edge of its modelled range (100% of weight in the outer 10%), so the forecast may be biased.",
        "Exposure duration sits at the top edge of its modelled range (78% of weight in the outer 10%), so the forecast may be biased.",
    ]
    assert ro["warnings_total"] == 5
    sens = ro["sensitivity"]
    assert sens["most"] == "wall_uncertain" and sens["least"] == "adaptive_sigma"
    assert sens["line"] == (
        "In a one-at-a-time check from all options off, the wall option moved this answer the most: 90% range from "
        "2116–2876 to 2240–2944 ug/L. The lab-noise option barely moved it: 90% range from 2116–2876 to 2114–2877 ug/L.")
    flow_opts = {o["key"]: o for o in sens["options"]}
    assert flow_opts["flow_uncertain"]["blocked"] and flow_opts["flow_ramp"]["blocked"]
    assert flow_opts["flow_uncertain"]["q05"] is None and flow_opts["flow_ramp"]["movement"] is None
    md = client.post("/api/export", json={"state": r}).text
    assert "## What this answer rests on" in md
    for line in (ro["forecast_line"], ro["options_used_line"], ro["options_blocked_line"], ro["warnings_line"], sens["line"]):
        assert line in md


def test_sensitivity_endpoint_deferred_and_validation(client):
    body = req(observations=README_ROWS, budget=0, defer_sensitivity=True, **README_KW)
    pending = client.post("/api/custom/analyze", json=body)
    assert pending.status_code == 200, pending.text
    p = pending.json()
    assert p["answer_rests_on"]["sensitivity"]["status"] == "checking"
    assert "measuring each option" in p["answer_rests_on"]["sensitivity_line"]
    md_pending = client.post("/api/export", json={"state": p}).text
    assert "Option check: measuring each option on its own..." in md_pending
    sens = client.post("/api/custom/sensitivity", json=body)
    assert sens.status_code == 200, sens.text
    j = sens.json()
    assert j["status"] == "done" and j["most"] == "adaptive_sigma" and j["least"] == "flow_ramp"
    assert j["line"].startswith("In a one-at-a-time check from all options off, the lab-noise option")
    base_req = {**README_KW, "observations": README_ROWS}
    for kw in (dict(flush_log_confirmed=False), dict(units="ppb"), dict(material="PVC"),
               dict(forecast_day=5), dict(observations=[])):
        b = req(**{**base_req, **kw})
        bad = client.post("/api/custom/sensitivity", json=b)
        assert bad.status_code == 422 and bad.json()["detail"], kw


def test_rests_on_lists_used_blocked_and_overridden_options():
    # One flow option on a stagnant lab protocol is blocked and not used.
    rows = epa_fig2b_rows()
    r = S.custom_analyze(rows, **EPA2B_KW, flow_uncertain=True, wall_uncertain=True, defer_sensitivity=True)
    ro = r["answer_rests_on"]
    assert ro["options_used_line"] == "Options used: wall thickness uncertain."
    assert ro["options_blocked_line"] == (
        "Options blocked or with no effect: flowing use between tests (back-to-back tests have no idle gap, so the "
        "stagnant answer was used).")
    assert ro["warnings_top"][0] == "Flow answer blocked: back-to-back tests have no idle gap, so the forecast uses the stagnant model."
    # Both flow switches with idle gaps: rising flow is used, flowing use is overridden (no effect).
    r2 = S.custom_analyze(OBS, **BASE, flow_uncertain=True, flow_ramp=True, defer_sensitivity=True)
    ro2 = r2["answer_rests_on"]
    assert ro2["options_used_line"] == "Options used: rising flow between tests."
    assert ro2["options_blocked_line"] == (
        "Options blocked or with no effect: flowing use between tests (no effect: overridden by the rising-flow option).")
    # Wall far off, fewer than 3 detected results, fewer than 3 sampled tests, and a stagnant protocol: no option usable.
    blocked_rows = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=3, tau=3, value=None, dl=0.5)]
    r3 = S.custom_analyze(blocked_rows, **{**BASE, "wall_cm": 0.6}, budget=0,
                          wall_uncertain=True, adaptive_sigma=True, large_ensemble=True,
                          flow_uncertain=True, flow_ramp=True)
    ro3 = r3["answer_rests_on"]
    assert ro3["options_used_line"] == "Options used: none."
    for part in ("wall thickness uncertain", "lab noise estimated from my results", "larger history ensemble",
                 "flowing use between tests and rising flow between tests"):
        assert part in ro3["options_blocked_line"]
    assert ro3["sensitivity"]["most"] is None and ro3["sensitivity"]["status"] == "done"
    assert "no option could be used" in ro3["sensitivity"]["line"]


def test_rests_on_native_epa_and_field_blocks(client):
    epa = S.epa_analyze("Fig2b", budget=0)
    ro = epa["answer_rests_on"]
    assert ro["forecast_line"] == "Median 2.37 mg/L, 90% range 1.03–3.51 mg/L (day-27 extraction; simulated)."
    assert ro["options_used_line"] == "Options used: none; this mode has no option switches."
    assert ro["options_blocked_line"] == "Options blocked or with no effect: none."
    assert ro["sensitivity"]["status"] == "not_applicable"
    assert ro["sensitivity_line"] == "This mode has no option switches, so no option changed this answer."
    md = client.post("/api/export", json={"state": epa}).text
    assert "## What this answer rests on" in md and ro["sensitivity_line"] in md
    field = S.field_analyze(budget=0)
    fro = field["answer_rests_on"]
    assert fro["options_used_line"] == ro["options_used_line"]
    assert fro["sensitivity_line"] == ro["sensitivity_line"]
    assert "## What this answer rests on" in S.export_markdown(field)


def test_rests_on_js_hooks_present():
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    for text in ("What this answer rests on", "rests-on", "/api/custom/sensitivity", "defer_sensitivity: true",
                 "/api/custom/epa_fig2b", "Load EPA Fig2b lab data", "The option check is still running"):
        assert text in js
    assert ".rests-on" in (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")


# ------------------------------------------- print report (A4 lab-notebook page)
def report_text(page: str) -> str:
    body = page.split("<body", 1)[1].split("</body>", 1)[0]
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", unescape(body)).strip()


def report_rows(page: str, cls: str) -> list[list[str]]:
    m = re.search(r'<table class="data ' + re.escape(cls) + r'".*?<tbody>(.*?)</tbody>', page, re.S)
    assert m, cls
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", m.group(1), re.S):
        cells = [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"<td>(.*?)</td>", tr, re.S)]
        rows.append(cells)
    return rows


def report_list_items(page: str, cls: str) -> list[str]:
    m = re.search(r'<(?:ol|ul) class="' + re.escape(cls) + r'">(.*?)</(?:ol|ul)>', page, re.S)
    assert m, cls
    return [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", x))).strip()
            for x in re.findall(r"<li[^>]*>(.*?)</li>", m.group(1), re.S)]


def report_quantiles(page: str) -> dict[str, str]:
    out = {}
    for key in ("q05", "q25", "q50", "q75", "q95"):
        m = re.search(r'<div data-q="' + key + r'"><dt>([^<]+)</dt><dd>([^<]+)</dd></div>', page)
        assert m, key
        out[key] = unescape(m.group(2)).strip()
    return out


def report_value(page: str, elem_id: str) -> str:
    m = re.search(r'id="' + re.escape(elem_id) + r'".*?<dd>(.*?)</dd>', page, re.S)
    assert m, elem_id
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", m.group(1)))).strip()


def _report_block_matches_screen(page: str, r: dict) -> None:
    text = report_text(page)
    ro = r["answer_rests_on"]
    sens = ro.get("sensitivity") or {}
    for line in (ro["forecast_line"], ro["options_used_line"], ro["options_blocked_line"], ro["warnings_line"],
                 sens.get("line") or ro["sensitivity_line"]):
        assert line.replace("ug/L", "µg/L") in text
    for key in ("adaptive_sigma", "wall_uncertain", "large_ensemble", "flow_uncertain", "flow_ramp",
                "input_units", "answer_rests_on", "MODEL LIMIT", "Posterior weight", "NO ROOM FOR NEW TESTS"):
        assert key not in page


def test_print_report_custom_matches_screen_answer_and_order(client):
    r = S.custom_analyze(README_ROWS, budget=3, **README_KW)
    page = RPT.print_report_html(r, generated="2026-12-20", build="abc1234")
    text = report_text(page)
    _report_block_matches_screen(page, r)
    # Scenario, answer numbers, all five quantiles, p_exceed, detection limit and the full plan match the result.
    assert "Custom investigation" in text
    assert "Median 4.26 µg/L" in text
    assert "90% range 3.16–5.50 µg/L" in text
    assert report_quantiles(page) == {
        "q05": f"{RPT._plain_num(r['qoi']['quantiles']['q05'])} µg/L",
        "q25": f"{RPT._plain_num(r['qoi']['quantiles']['q25'])} µg/L",
        "q50": "4.26 µg/L",
        "q75": f"{RPT._plain_num(r['qoi']['quantiles']['q75'])} µg/L",
        "q95": f"{RPT._plain_num(r['qoi']['quantiles']['q95'])} µg/L",
    }
    assert report_value(page, "p-exceed").startswith(RPT._report_prob(r["qoi"]["p_exceed"]) + " ")
    assert "Chance of exceeding 5 µg/L (p_exceed)" in text
    assert report_value(page, "detection-limit") == "0.5 µg/L"
    plan = report_list_items(page, "plan")
    assert len(plan) == len(r["plan"]) == 3
    assert plan[0].startswith("Day 50: flush the pipe on day 50, let the water stand for 3 days (72 hours), "
                              "then take the first draw.")
    # Required section order.
    heads = ["What was entered", "The answer", "Recommended sample plan", "What this answer rests on",
             "Full warning list", "Model limits"]
    pos = [text.index(h) for h in heads]
    assert pos == sorted(pos)
    assert text.index(f"PIPEMEMORY version {S.APP_VERSION}") > pos[-1]
    assert "Made with build abc1234" in text
    assert "Generated 2026-12-20" in text
    # Entered pipe, rows, detection limits and options.
    assert "Inner radius 1.028 cm" in text and "Wall thickness 0.308 cm" in text
    assert "High-density polyethylene (HDPE)" in text
    assert "Options on none. All five option switches are off." in text
    assert "Result (µg/L)" in text and "Detection limit (µg/L)" in text
    assert report_rows(page, "cols-custom") == [
        ["1", "0", "72", "yes", "12.5", "0.5"],
        ["2", "4", "24", "yes", "6", "0.5"],
        ["3", "6", "24", "no", "flush only", "–"],
        ["4", "8", "72", "yes", "9", "0.5"],
    ]
    # Full warning list has every warning, in full plain words.
    warns = report_list_items(page, "warnings")
    assert len(warns) == len(r["diagnostics"]["warnings"]) == 3
    assert warns[0] == ("Wall diffusivity D sits at the top edge of its modelled range (46% of weight in the outer 10%); "
                        "the true history may lie outside the modelled range, and forecasts may be biased.")
    assert warns[1] == ("Exposure duration sits at the top edge of its modelled range (60% of weight in the outer 10%); "
                        "the true history may lie outside the modelled range, and forecasts may be biased.")
    assert warns[2].startswith("Model limit: no switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall.")
    assert ("The custom and field model assumes contaminated water stayed at a constant concentration and the outer wall "
            "is open to the surroundings.") in warns[2]
    # Model limits and print-ready CSS for A4 and Letter, with no 3D stage.
    assert "Research prototype and decision-support tool" in text
    assert "benzene only" in text
    assert "@page { size: auto;" in page and "@media print" in page
    assert "background: #fff" in page and "color: #000" in page
    assert "window.print()" in page and "<canvas" not in page and "three.module" not in page
    # API returns the report page with the current build ID at the foot.
    resp = client.post("/api/report", json={"state": r})
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/html")
    assert "What this answer rests on" in resp.text and "PIPEMEMORY version" in resp.text
    assert f"Made with build {SC.build_commit()}" in report_text(resp.text)


def test_print_report_epa_fig2b_custom_real_rows():
    p = S.custom_epa_fig2b_preset()
    r = S.custom_analyze(p["observations"], budget=3, units=p["units"], material=p["material"],
                         inner_radius_cm=p["inner_radius_cm"], wall_cm=p["wall_cm"],
                         forecast_day=p["forecast_day"], flush_log_confirmed=True)
    page = RPT.print_report_html(r, generated="2026-12-20")
    text = report_text(page)
    _report_block_matches_screen(page, r)
    assert "Median 2573 µg/L" in text and "90% range 2116–2876 µg/L" in text
    assert report_quantiles(page)["q50"] == "2573 µg/L"
    assert "No test fits before the forecast day. A new test must finish 3 days before the forecast day." in text
    assert "Inner radius 0.794 cm" in text and "Wall thickness 0.239 cm" in text
    assert "Units entered mg/L" in text
    assert "Result (mg/L)" in text and "Detection limit (mg/L)" in text
    assert "Chance of exceeding 5 µg/L (p_exceed)" in text
    assert report_value(page, "detection-limit") == "240 µg/L (0.24 mg/L)"
    rows = report_rows(page, "cols-custom")
    assert len(rows) == 17
    assert rows[0] == ["1", "0", "24", "yes", "14.79", "0.24"]
    assert rows[-1] == ["17", "23", "24", "yes", "1.808", "0.24"]
    assert "Options on none. All five option switches are off." in text
    warns = report_list_items(page, "warnings")
    assert len(warns) == len(r["diagnostics"]["warnings"]) == 5
    assert any(w.startswith("No room for new tests: no candidate test fits") for w in warns)
    assert any(w.startswith("Only ~") and "effective physics scenarios remain; results are coarse." in w for w in warns)
    assert warns[-1].startswith("Model limit: no switch adds batch exposure")


def test_print_report_epa_native_and_field(client):
    epa = S.epa_analyze("Fig2b", budget=3)
    page = RPT.print_report_html(epa, generated="2026-12-20")
    _report_block_matches_screen(page, epa)
    text = report_text(page)
    assert "Median 2.37 mg/L" in text and "90% range 1.03–3.51 mg/L" in text
    assert "Units mg/L" in text and "Day 20: analyse the water extracted on day 20." in text
    assert "Observation days used 0, 1, 2, 3" in text
    assert "Options on none (this mode has no option switches)." in text
    assert report_rows(page, "cols-epa")[0] == ["0", "end of soak", "27.57", "0.24"]
    assert len(report_rows(page, "cols-epa")) == 4
    assert len(report_list_items(page, "warnings")) == len(epa["diagnostics"]["warnings"])
    field = S.field_analyze(budget=3)
    fpage = RPT.print_report_html(field, generated="2026-12-20")
    _report_block_matches_screen(fpage, field)
    ft = report_text(fpage)
    assert "Median 3.58 µg/L" in ft and "90% range 2.21–6.26 µg/L" in ft
    assert "Day 12: flush the pipe on day 12, let the water stand for 3 days (72 hours), then take the first draw." in ft
    assert "Options on none (this mode has no option switches)." in ft
    assert report_rows(fpage, "cols-field")[0][0] == "0"
    assert client.post("/api/report", json={"state": epa}).status_code == 200
    assert client.post("/api/report", json={"state": field}).status_code == 200


def test_print_report_pending_errors_and_hooks(client):
    body = req(observations=README_ROWS, budget=0, defer_sensitivity=True, **README_KW)
    pending = client.post("/api/custom/analyze", json=body).json()
    page = RPT.print_report_html(pending, generated="2026-12-20")
    assert "Option check: measuring each option on its own..." in report_text(page)
    bad = client.post("/api/report", json={"state": {}})
    assert bad.status_code == 422 and "Cannot build this report" in bad.json()["detail"]
    opts = RPT._report_options_on(dict(mode="custom", wall_uncertain=True, adaptive_sigma=True,
                                       large_ensemble=True, flow_uncertain=True, flow_ramp=False))
    assert "the lab-noise option" in opts and "the wall option" in opts and "adaptive_sigma" not in opts
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    assert html.index('id="btn-save-case"') < html.index('id="btn-report"') < html.index('id="btn-open-case"')
    assert ">Report</button>" in html
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    for text in ("Print report", "btn-print-report", "btn-report", "/api/report", "printReport",
                 "case_build", "case_note", "S.caseBuild",
                 "The option check is still running. Try printing again in a moment."):
        assert text in js
    css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
    assert ".ro-head" in css and ".ro-print" in css


def test_report_content_comes_from_forecast_numbers(client):
    body = req(observations=README_ROWS, budget=3, **README_KW)
    resp = client.post("/api/custom/analyze", json=body)
    assert resp.status_code == 200, resp.text
    r = resp.json()
    page = client.post("/api/report", json={"state": r}).text
    # The report page is built from the same forecast numbers the API returned.
    q = report_quantiles(page)
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert q[key] == f"{RPT._plain_num(r['qoi']['quantiles'][key])} µg/L"
    assert report_value(page, "p-exceed").startswith(RPT._report_prob(r["qoi"]["p_exceed"]) + " ")
    assert f"Chance of exceeding {RPT._report_num(r['qoi']['threshold'])} µg/L (p_exceed)" in report_text(page)
    assert report_value(page, "detection-limit") == RPT._report_detection_limit(r)
    plan = report_list_items(page, "plan")
    assert len(plan) == len(r["plan"]) == 3
    for item, p in zip(plan, r["plan"]):
        assert f"Day {RPT._report_num(p['t_start'])}:" in item
        assert RPT._report_duration(p["tau"]) in item
    assert report_list_items(page, "warnings") == RPT._report_warnings(r)
    # Change every reported forecast number: the page must follow the result, not fixed text.
    r2 = copy.deepcopy(r)
    r2["qoi"]["quantiles"] = {"q05": 1.11, "q25": 2.22, "q50": 3.33, "q75": 4.44, "q95": 5.55}
    r2["qoi"]["p_exceed"] = 0.4321
    r2["qoi"]["threshold"] = 7
    r2["diagnostics"]["dl"] = 1.23
    r2["plan"] = [dict(r["plan"][0], rank=1, t_start=31, tau=2.0)]
    r2["diagnostics"]["warnings"] = ["Test warning with full detail 42.",
                                      "MODEL LIMIT. Test limit detail stays."]
    page2 = RPT.print_report_html(r2, generated="2026-12-20", build="abc1234")
    q2 = report_quantiles(page2)
    assert q2 == {"q05": "1.11 µg/L", "q25": "2.22 µg/L", "q50": "3.33 µg/L",
                  "q75": "4.44 µg/L", "q95": "5.55 µg/L"}
    assert report_value(page2, "p-exceed").startswith("0.43 ")
    assert "Chance of exceeding 7 µg/L (p_exceed)" in report_text(page2)
    assert report_value(page2, "detection-limit") == "1.23 µg/L"
    plan2 = report_list_items(page2, "plan")
    assert plan2 == ["Day 31: flush the pipe on day 31, let the water stand for 2 days (48 hours), then take the first draw. Rank 1; model estimate."]
    assert report_list_items(page2, "warnings") == ["Test warning with full detail 42.",
                                                    "Model limit: test limit detail stays."]
    assert "Made with build abc1234" in report_text(page2)
