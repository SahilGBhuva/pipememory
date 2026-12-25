"""TREND view: saved runs of one case in date order, with one plain trend line."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "web" / "app.html"
TREND_JS = ROOT / "web" / "js" / "trend.js"
client = TestClient(A.app)


def _node(script: str, payload=None) -> str:
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT,
        input=json.dumps(payload or {}), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_trend_button_words_and_location_in_saved_cases_panel():
    html = HTML.read_text(encoding="utf-8")
    dialog_start = html.index('<dialog id="cases-import-dlg"')
    dialog_end = html.index("</dialog>", dialog_start) + len("</dialog>")
    panel = html[dialog_start:dialog_end]
    assert 'id="btn-trend"' in panel
    assert '>TREND</button>' in panel
    assert html.index('id="btn-all-cases"') < html.index('id="btn-trend"')


def test_trend_four_saved_runs_order_and_plain_line():
    records = [
        {"case_name": "alpha", "saved_at": "2026-01-04T00:00:00Z", "unit": "µg/L", "sample_wait_hours": 72, "forecast_low": 0.12, "forecast_high": 0.20},
        {"case_name": "alpha", "saved_at": "2026-01-01T00:00:00Z", "unit": "µg/L", "sample_wait_hours": 72, "forecast_low": 0.31, "forecast_high": 0.50},
        {"case_name": "alpha", "saved_at": "2026-01-03T00:00:00Z", "unit": "µg/L", "sample_wait_hours": 72, "forecast_low": 0.20, "forecast_high": 0.35},
        {"case_name": "alpha", "saved_at": "2026-01-02T00:00:00Z", "unit": "µg/L", "sample_wait_hours": 72, "forecast_low": 0.25, "forecast_high": 0.40},
    ]
    script = r"""
const m = await import(__TREND__);
const p = __PAYLOAD__;
const line = m.trendLine(p.records, "alpha", "µg/L");
const vals = m.trendValues(p.records, "alpha").map((r) => r.low);
console.log(JSON.stringify({ line, vals }));
"""
    script = script.replace("__TREND__", json.dumps(TREND_JS.as_uri())).replace("__PAYLOAD__", json.dumps({"records": records}))
    out = json.loads(_node(script))
    assert out["vals"] == [0.31, 0.25, 0.20, 0.12]
    assert out["line"] == "The forecast fell from 0.31 to 0.12 µg/L over 4 visits."


def test_trend_single_run_cannot_compare():
    records = [
        {"case_name": "beta", "saved_at": "2026-01-01T00:00:00Z", "unit": "µg/L", "sample_wait_hours": 72, "forecast_low": 0.31, "forecast_high": 0.50},
    ]
    script = r"""
const m = await import(__TREND__);
const p = __PAYLOAD__;
const line = m.trendLine(p.records, "beta", "µg/L");
console.log(JSON.stringify({ line }));
"""
    script = script.replace("__TREND__", json.dumps(TREND_JS.as_uri())).replace("__PAYLOAD__", json.dumps({"records": records}))
    out = json.loads(_node(script))
    assert "cannot be compared" in out["line"]
    assert "only one saved run" in out["line"]


def test_trend_mixed_units_refused():
    records = [
        {"case_name": "gamma", "saved_at": "2026-01-01T00:00:00Z", "unit": "µg/L", "sample_wait_hours": 72, "forecast_low": 0.31, "forecast_high": 0.50},
        {"case_name": "gamma", "saved_at": "2026-01-02T00:00:00Z", "unit": "mg/L", "sample_wait_hours": 72, "forecast_low": 0.12, "forecast_high": 0.20},
    ]
    script = r"""
const m = await import(__TREND__);
const p = __PAYLOAD__;
const line = m.trendLine(p.records, "gamma", "µg/L");
console.log(JSON.stringify({ line }));
"""
    script = script.replace("__TREND__", json.dumps(TREND_JS.as_uri())).replace("__PAYLOAD__", json.dumps({"records": records}))
    out = json.loads(_node(script))
    assert "different units" in out["line"]
    assert "cannot be compared" in out["line"]
