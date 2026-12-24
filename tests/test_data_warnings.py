"""Field data file warnings: plain lines under the file name, no change to any result."""
from __future__ import annotations

import copy
import json
import math
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import casefile as CF
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
FIELD_FILE_JS = ROOT / "web" / "js" / "field_file.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

# Four raw points: fewer than 6, an 84-day gap (12 to 96), day 12 listed twice,
# and a zero value on day 8. Values are distinct, and day 8 is first while day 12
# is last, so the other checks stay quiet.
WARN_CSV = "day,value\n8,0\n12,2.4\n96,4.2\n12,5.5\n"


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _field_body(observations, forecast_day):
    return dict(observations=copy.deepcopy(observations), budget=1, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72,
                forecast_day=forecast_day, slow_path=False)


def _range_text(result: dict) -> str:
    q = result["qoi"]["quantiles"]
    def show(v: float) -> str:
        places = min(3, max(0, 2 - math.floor(math.log10(max(abs(v), 1e-9)))))
        return f"{v:.{places}f}"
    return f"Day {int(result['qoi']['t_start'])}: {show(q['q05'])}–{show(q['q95'])} µg/L"


def test_field_file_with_four_data_problems_gets_all_warnings_and_same_forecast():
    resp = client.post("/api/field/parse_csv", json={"text": WARN_CSV})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["n_points"] == 4 and data["n_used"] == 3
    assert data["warnings"] == [
        "Fewer than 6 measurement points: 4 found.",
        "Gap of 84 days between day 12 and day 96.",
        "Day 12 is listed twice.",
        "Value 0 µg/L on day 8 is zero or below zero.",
    ]
    assert data["forecast_day"] == 105
    assert [o["t_start"] for o in data["observations"]] == [8, 12, 96]
    assert [o["value"] for o in data["observations"]] == [0, 2.4, 4.2]
    assert all(o["sampled"] is True and o["tau"] == 3 and o["dl"] == 0.5 and o["source"] == "user"
               for o in data["observations"])

    # The loaded case runs normally on the day after the data, with a real plan.
    body = _field_body(data["observations"], data["forecast_day"])
    loaded = client.post("/api/field/analyze", json=body)
    assert loaded.status_code == 200, loaded.text
    after = loaded.json()
    # Baseline: the same run without the file check or its warnings.
    plain = client.post("/api/field/analyze", json=_field_body(data["observations"], data["forecast_day"]))
    assert plain.status_code == 200, plain.text
    base = plain.json()
    for key in ("qoi", "plan", "diagnostics", "answer_rests_on", "bands", "strategies", "histories"):
        assert after[key] == base[key], key
    assert after["qoi"]["t_start"] == 105
    assert len(after["plan"]) == 1
    dump = json.dumps(after).lower()
    for needle in ("fewer than 6 measurement", "gap of 84", "listed twice", "zero or below zero", "data warnings"):
        assert needle not in dump, needle

    # Report and plan export do not gain the warning list or any new words.
    page_after = RPT.print_report_html(after, generated="2026-12-22", build="abc1234")
    page_base = RPT.print_report_html(base, generated="2026-12-22", build="abc1234")
    assert page_after == page_base
    for needle in ("Data warnings", "Fewer than 6", "Gap of 84", "listed twice"):
        assert needle not in page_after, needle
    md = S.export_markdown(after)
    for needle in ("Data warnings", "Fewer than 6", "Gap of 84", "listed twice"):
        assert needle not in md, needle

    # Saved-case open, run all saved cases and the sample wait check still work
    # for this Field case and keep its forecast day.
    inputs = {k: body[k] for k in ("observations", "geometry", "budget", "objective", "threshold",
                                   "forecast_stagnation_hours", "forecast_day")}
    options = {"flush_log_ok": False, "slow_path": False}
    saved = client.post("/api/case/save", json=dict(scenario="field", inputs=inputs, options=options, results=after))
    assert saved.status_code == 200, saved.text
    opened = client.post("/api/case/open", json={"text": saved.json()["text"]})
    assert opened.status_code == 200, opened.text
    out = opened.json()
    assert out["inputs"]["forecast_day"] == 105 and out["results"]["qoi"]["t_start"] == 105
    assert out["build_note"] is None
    all_cases = client.post("/api/cases/run-all", json={
        "cases": [{"name": "field-data.csv", "text": saved.json()["text"]}], "total": 1,
    })
    assert all_cases.status_code == 200, all_cases.text
    row = all_cases.json()["rows"][0]
    assert row["result"] == "PASS" and row["day_forecast_range"].startswith("Day 105: ")
    wc = CF.sample_wait_check("field", inputs, options)
    assert len(wc["rows"]) == 5 and wc["rows"][0]["is_own_wait"] is True
    assert wc["rows"][0]["day_forecast_range"] == _range_text(after)


def test_each_data_warning_check_and_negative_values():
    fewer = S.field_data_warnings([{"day": i * 5, "value": i + 1} for i in range(5)])
    assert fewer == ["Fewer than 6 measurement points: 5 found."]

    rows = [{"day": 0, "value": 1}, {"day": 12, "value": 2}, {"day": 96, "value": 0}, {"day": 12, "value": -3}]
    warn = S.field_data_warnings(rows)
    assert "Fewer than 6 measurement points: 4 found." in warn
    assert "Gap of 84 days between day 12 and day 96." in warn
    assert "Day 12 is listed twice." in warn
    assert "Value 0 µg/L on day 96 is zero or below zero." in warn
    assert "Value -3 µg/L on day 12 is zero or below zero; the run uses 0 µg/L." in warn

    order = S.field_data_warnings([{"day": 30, "value": 1}, {"day": 10, "value": 2}, {"day": 20, "value": 3}])
    assert "First sample day (day 30) is after the last sample day (day 20)." in order

    same = S.field_data_warnings([{"day": i * 6, "value": 1.23456789} for i in range(6)])
    assert same == ["Every value is the same: 1.23456789 µg/L on all 6 points."]
    close = [{"day": i * 6, "value": 1.23456789} for i in range(5)] + [{"day": 30, "value": 1.2345679}]
    assert S.field_data_warnings(close) == []

    clean = [{"day": i * 5, "value": i + 1} for i in range(6)]
    assert S.field_data_warnings(clean) == []

    # A negative value still parses and runs (as 0), with its plain warning.
    neg = S.parse_field_csv("day,value\n12,-2\n18,1.5\n")
    assert "Value -2 µg/L on day 12 is zero or below zero; the run uses 0 µg/L." in neg["warnings"]
    assert [o["value"] for o in neg["observations"]] == [0.0, 1.5]
    run = S.field_analyze(neg["observations"], budget=0, forecast_day=57)
    assert run["qoi"]["t_start"] == 57 and run["mode"] == "field"


def test_field_data_warning_ui_is_plain_local_and_not_focusable():
    mod = FIELD_FILE_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert 'FIELD_FILE_URL = "/api/field/parse_csv"' in mod
    assert 'FIELD_FILE_TITLE = "Data warnings"' in mod
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in field_file.js"
    assert 'from "./field_file.js"' in js
    assert 'id="field-file-load"' in js and 'id="field-file"' in js
    assert 'aria-label="Load field data file"' in js
    assert "fieldFileHtml(S.field.file)" in js
    assert js.count("warningAnnouncement(f.name") == 1
    assert js.count("startLine: line") == 1
    assert "announce(opts.startLine || \"Run started\")" in js
    assert "forecast_day: +S.field.forecastDay" in js
    assert ".data-warnings-list" in css and ".field-file-name" in css
    print_css = css[css.index("@media print"):]
    assert "#field-file-host" in print_css and ".field-file-bar" in print_css

    script = f"""
const m = await import({json.dumps(FIELD_FILE_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const file = {{ name: "weak <file>.csv", warnings: [
  "Fewer than 6 measurement points: 4 found.",
  "Gap of 84 days between day 12 and day 96.",
  "Day 12 is listed twice.",
  "Value 0 µg/L on day 8 is zero or below zero.",
] }};
const html = m.fieldFileHtml(file);
check(html.includes("Field data file: <b>weak &lt;file&gt;.csv</b>"), "file name escaped and shown");
check(html.indexOf('id="field-file-name"') < html.indexOf('id="data-warnings"'), "warnings under file name");
check(html.includes('<h3 id="data-warnings-h">Data warnings</h3>'), "Data warnings title");
check(html.includes('<p class="small data-warnings-count" id="data-warnings-count">4 data warnings</p>'), "count line");
check(html.indexOf('id="data-warnings-count"') < html.indexOf('id="data-warnings-list"'), "count above list");
check(!/<table|tabindex|<button|<a |<input|<select|<textarea/.test(html), "plain list, no table, no focus stop");
check((html.match(/<li>/g) || []).length === 4, "one plain line per warning");
check((html.match(/<li>/g) || []).length === (html.match(/<\\/li>/g) || []).length, "closed list lines");
check(m.warningCountLine(1) === "1 data warning" && m.warningCountLine(4) === "4 data warnings", "count text");
check(m.warningAnnouncement("weak.csv", file.warnings) === "Data warnings: 4 data warnings in weak.csv.", "announcement text");
check(m.warningAnnouncement("weak.csv", []) === "", "no announcement when no warnings");
check(m.fieldFileHtml({{ ...file, warnings: [] }}).includes("No data warnings."), "clean line");
check(!m.fieldFileHtml({{ ...file, warnings: [] }}).includes("data-warnings-list"), "no list when clean");
const err = m.fieldFileHtml({{ name: "bad.csv", error: "The file is empty.", warnings: [] }});
check(err.includes('role="alert"') && !err.includes("data-warnings-list"), "file error line");
console.log("field file checks passed");
"""
    assert "field file checks passed" in _node(script)
