"""Export all saved cases to one CSV file: valid rows included, invalid files skipped."""
from __future__ import annotations

import copy
import csv
import io
import json
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(A.app)

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]
RAMP_ROWS = [
    dict(t_start=0, tau=1, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=1, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=2, tau=1, value=None, dl=0.5, sampled=False, source="user"),
    dict(t_start=3, tau=1, value=9.0, dl=0.5, sampled=True, source="user"),
]

EXPECTED_HEADER = [
    "case_name", "pipe_material", "inner_radius_cm", "wall_thickness_cm", "detection_limit", "unit",
    "sample_days_count", "budget", "forecast_day", "sample_wait_hours",
    "fit_q05", "fit_q25", "fit_q50", "fit_q75", "fit_q95",
    "forecast_low", "forecast_high", "status", "saved_at", "note",
]


def _num(value):
    number = float(value)
    if number.is_integer():
        return str(int(number))
    return format(number, ".10g")


def _body(**overrides):
    body = dict(
        observations=copy.deepcopy(ROWS), budget=0, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=57, forecast_stagnation_hours=72, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=True, large_ensemble=False,
        flow_uncertain=False, flow_ramp=False, slow_path=False,
    )
    body.update(overrides)
    return body


def _save_custom(body):
    analyzed = client.post("/api/custom/analyze", json=body)
    assert analyzed.status_code == 200, analyzed.text
    inputs = {k: body[k] for k in (
        "units", "material", "inner_radius_cm", "wall_cm", "forecast_day",
        "forecast_stagnation_hours", "budget", "objective", "threshold", "observations",
    )}
    options = {k: body[k] for k in (
        "flush_log_confirmed", "wall_uncertain", "adaptive_sigma", "large_ensemble",
        "flow_uncertain", "flow_ramp", "slow_path",
    )}
    saved = client.post("/api/case/save", json=dict(
        scenario="custom", inputs=inputs, options=options, results=analyzed.json(),
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


def test_export_three_cases_csv_header_rows_values_and_skipped_count():
    # Three saved cases: two pass, one warning (stagnant-soak flow block + mismatch),
    # and one invalid copy that must be skipped.
    case_a = _save_custom(_body(material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
                                forecast_day=57, forecast_stagnation_hours=72, budget=0))
    case_b = _save_custom(_body(material="PEX", inner_radius_cm=0.603, wall_cm=0.190,
                                forecast_day=57, forecast_stagnation_hours=120, budget=1))
    case_c = _save_custom(_body(material="HDPE", inner_radius_cm=1.300, wall_cm=0.239,
                                forecast_day=57, forecast_stagnation_hours=336, budget=0,
                                observations=copy.deepcopy(RAMP_ROWS), flow_ramp=True))
    bad_data = json.loads(case_a["text"])
    bad_data["inputs"]["inner_radius_cm"] = 9.0  # outside the allowed 0.3..3.0 cm
    case_d_text = json.dumps(bad_data)

    entries = [
        {"name": "alpha-line.json", "text": case_a["text"], "saved_at": "1999-01-01T00:00:00Z"},
        {"name": "beta-line.json", "text": case_b["text"]},
        {"name": "bad-radius.json", "text": case_d_text},
        {"name": "gamma-ramp.json", "text": case_c["text"]},
    ]
    response = client.post("/api/cases/export", json={"cases": entries})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert "pipememory_saved_cases.csv" in response.headers["content-disposition"]
    assert response.headers["x-cases-exported"] == "3"
    assert response.headers["x-cases-skipped"] == "1"

    # Read the CSV back from the response text.
    parsed = list(csv.reader(io.StringIO(response.text)))
    assert parsed[0] == EXPECTED_HEADER  # header row
    assert len(parsed) == 4  # header + one row per valid case
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 3
    assert [r["case_name"] for r in rows] == ["alpha-line.json", "beta-line.json", "gamma-ramp.json"]
    assert "bad-radius.json" not in [r["case_name"] for r in rows]
    assert all(r["saved_at"] for r in rows)

    a_data = json.loads(case_a["text"])
    b_data = json.loads(case_b["text"])
    c_data = json.loads(case_c["text"])
    row_a, row_b, row_c = rows

    assert row_a["case_name"] == "alpha-line.json"
    assert row_a["pipe_material"] == "HDPE"
    assert row_a["inner_radius_cm"] == "1.028"
    assert row_a["wall_thickness_cm"] == "0.308"
    assert row_a["detection_limit"] == "0.5"
    assert row_a["unit"] == a_data["results"]["units"]
    assert row_a["sample_days_count"] == "4"
    assert row_a["budget"] == "0"
    assert row_a["forecast_day"] == "57"
    assert row_a["sample_wait_hours"] == "72"
    q_a = a_data["results"]["qoi"]["quantiles"]
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert row_a[f"fit_{key}"] == _num(q_a[key])
    assert row_a["forecast_low"] == _num(q_a["q05"])
    assert row_a["forecast_high"] == _num(q_a["q95"])
    assert float(row_a["forecast_low"]) < float(row_a["fit_q50"]) < float(row_a["forecast_high"])
    assert row_a["status"] == "pass"
    assert row_a["saved_at"] == a_data["saved_at"]
    assert row_a["saved_at"] != "1999-01-01T00:00:00Z"  # saved case date wins over browser fallback

    assert row_b["pipe_material"] == "PEX"
    assert row_b["inner_radius_cm"] == "0.603"
    assert row_b["wall_thickness_cm"] == "0.19"
    assert row_b["sample_days_count"] == "4"
    assert row_b["budget"] == "1"
    assert row_b["forecast_day"] == "57"
    assert row_b["sample_wait_hours"] == "120"
    q_b = b_data["results"]["qoi"]["quantiles"]
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert row_b[f"fit_{key}"] == _num(q_b[key])
    assert row_b["forecast_low"] == _num(q_b["q05"])
    assert row_b["forecast_high"] == _num(q_b["q95"])
    assert row_b["status"] == "pass"
    assert row_b["saved_at"] == b_data["saved_at"]

    assert row_c["pipe_material"] == "HDPE"
    assert row_c["inner_radius_cm"] == "1.3"
    assert row_c["wall_thickness_cm"] == "0.239"
    assert row_c["sample_wait_hours"] == "336"
    assert row_c["budget"] == "0"
    q_c = c_data["results"]["qoi"]["quantiles"]
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert row_c[f"fit_{key}"] == _num(q_c[key])
    assert row_c["status"] == "warning"
    assert c_data["results"]["diagnostics"]["flow_blocked"] is True
    assert row_c["saved_at"] == c_data["saved_at"]

    # Static wiring: button sits beside the save/open controls and stays local.
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'id="btn-save-case"' in html and 'id="btn-open-case"' in html
    assert html.index('id="btn-save-case"') < html.index('id="btn-open-case"') < html.index('id="btn-export-cases"')
    assert ">Export all cases</button>" in html
    assert 'id="cases-files"' in html and "multiple" in html[html.index('id="cases-files"') - 120:html.index('id="cases-files"') + 120]
    assert 'id="cases-export-status"' in html
    assert 'fetch("/api/cases/export"' in js and "pipememory_saved_cases.csv" in js
    assert "X-Cases-Exported" in js and "X-Cases-Skipped" in js
    assert "case${exported === 1" in js and "exported, ${skipped} skipped" in js
