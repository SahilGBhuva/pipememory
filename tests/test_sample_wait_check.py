"""Sample wait check: five waits, own row matches main forecast, same CSV, cap and keyboard wiring."""
from __future__ import annotations

import copy
import csv
import io
import json
import math
import re
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app as A
from webapp import casefile as CF
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
WAIT_JS = ROOT / "web" / "js" / "wait_check.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

WAIT_HEADER = ["Sample wait (hours)", "Day forecast range", "Change from own wait (low / high)"]
ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _custom_body(**overrides):
    body = dict(
        observations=copy.deepcopy(ROWS), budget=0, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=57, forecast_stagnation_hours=72, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=False, large_ensemble=False,
        flow_uncertain=False, flow_ramp=False, slow_path=False,
    )
    body.update(overrides)
    return body


def _custom_parts(body):
    inputs = {k: body[k] for k in (
        "units", "material", "inner_radius_cm", "wall_cm", "forecast_day",
        "forecast_stagnation_hours", "budget", "objective", "threshold", "observations",
    )}
    options = {k: body[k] for k in (
        "flush_log_confirmed", "wall_uncertain", "adaptive_sigma", "large_ensemble",
        "flow_uncertain", "flow_ramp", "slow_path",
    )}
    return inputs, options


def _fmt_range(result: dict) -> str:
    q = result["qoi"]["quantiles"]

    def show(v: float) -> str:
        places = min(3, max(0, 2 - math.floor(math.log10(max(abs(v), 1e-9)))))
        return f"{v:.{places}f}"

    day = int(result["qoi"]["t_start"])
    return f"Day {day}: {show(q['q05'])}–{show(q['q95'])} µg/L"


def test_sample_wait_check_has_five_rows_own_matches_main_and_csv_matches_screen():
    body = _custom_body()
    main_resp = client.post("/api/custom/analyze", json=body)
    assert main_resp.status_code == 200, main_resp.text
    main = main_resp.json()
    inputs, options = _custom_parts(body)
    original = {"scenario": "custom", "inputs": copy.deepcopy(inputs), "options": copy.deepcopy(options)}
    before = copy.deepcopy(original)

    resp = client.post("/api/sample-wait-check", json={"scenario": "custom", "inputs": inputs, "options": options})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    rows = data["rows"]
    assert data["title"] == "Sample wait check"
    assert data["base_wait_hours"] == 72
    assert len(rows) == 5
    assert [r["wait_hours"] for r in rows] == ["72", "96", "144", "240", "2000"]

    # The case's own wait is marked and its row matches the main forecast exactly.
    own = rows[0]
    assert own["is_own_wait"] is True and all(r["is_own_wait"] is False for r in rows[1:])
    assert own["day_forecast_range"] == _fmt_range(main)
    assert own["day_forecast_range"] == "Day 57: 3.16–5.50 µg/L"
    assert own["change"] == "0.00 / 0.00 µg/L"
    for row in rows:
        assert row["day_forecast_range"].startswith("Day 57: ") and row["day_forecast_range"].endswith(" µg/L")
        assert row["change"].endswith(" µg/L") and " / " in row["change"]
    assert rows[1]["day_forecast_range"] == "Day 57: 3.26–5.80 µg/L"
    assert rows[1]["change"] == "+0.09 / +0.30 µg/L"

    # The extra waits did not change the caller's case or the main forecast.
    assert original == before
    assert inputs["forecast_stagnation_hours"] == 72
    main_after = client.post("/api/custom/analyze", json=body).json()
    assert main_after["qoi"] == main["qoi"] and main_after["plan"] == main["plan"]

    # One CSV with the same header and the same values as the screen rows.
    parsed = list(csv.reader(io.StringIO(data["csv"])))
    assert parsed[0] == WAIT_HEADER
    assert len(parsed) == 6
    assert parsed[1:] == [[r["wait_hours"], r["day_forecast_range"], r["change"]] for r in rows]
    assert "is_own" not in data["csv"] and "limit" not in data["csv"].lower()
    assert len(data["csv"].splitlines()) == 6

    assert data["summary"] == "Sample wait check: 5 waits checked."
    assert data["no_real_difference"] is False
    assert "0.05" in data["help"] and "makes no real difference to these numbers" in data["help"]
    assert "water" not in data["help"].lower()


def test_sample_wait_check_caps_a_very_long_wait_and_works_for_field():
    body = _custom_body(forecast_stagnation_hours=1950)
    main = client.post("/api/custom/analyze", json=body)
    assert main.status_code == 200, main.text
    inputs, options = _custom_parts(body)
    resp = client.post("/api/sample-wait-check", json={"scenario": "custom", "inputs": inputs, "options": options})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    waits = [int(r["wait_hours"]) for r in data["rows"]]
    assert waits == [1950, 1974, 2000]
    assert all(w <= 2000 for w in waits) and max(waits) == 2000
    assert data["rows"][0]["is_own_wait"] is True
    assert data["rows"][0]["day_forecast_range"] == _fmt_range(main.json())
    assert CF.wait_check_waits(1990) == [1990, 2000]
    assert CF.wait_check_waits(2000) == [2000]
    parsed = list(csv.reader(io.StringIO(data["csv"])))
    assert parsed[1:] == [[r["wait_hours"], r["day_forecast_range"], r["change"]] for r in data["rows"]]

    # Field mode uses the same check, with its own wait and the same unit wording as its forecast.
    fbody = dict(observations=copy.deepcopy(ROWS), budget=1, objective="qoi_var", threshold=5,
                 geometry="HDPE A 3/4in", forecast_stagnation_hours=120, slow_path=False)
    fmain = client.post("/api/field/analyze", json=fbody)
    assert fmain.status_code == 200, fmain.text
    finputs = {k: fbody[k] for k in ("observations", "geometry", "budget", "objective", "threshold",
                                     "forecast_stagnation_hours")}
    fresp = client.post("/api/sample-wait-check", json={
        "scenario": "field", "inputs": finputs, "options": {"flush_log_ok": False, "slow_path": False},
    })
    assert fresp.status_code == 200, fresp.text
    fdata = fresp.json()
    assert [r["wait_hours"] for r in fdata["rows"]] == ["120", "144", "192", "288", "2000"]
    assert fdata["rows"][0]["is_own_wait"] is True
    assert fdata["rows"][0]["day_forecast_range"] == _fmt_range(fmain.json())
    assert all(r["change"].endswith(" µg/L") for r in fdata["rows"])


def test_sample_wait_check_plain_line_and_refusals():
    quiet = CF.wait_check_help(0.01, "µg/L", has_longer=True)
    assert "A longer wait makes no real difference for this case." in quiet
    assert "water" not in quiet.lower()
    loud = CF.wait_check_help(0.20, "µg/L", has_longer=True)
    assert "makes no real difference for this case" not in loud
    assert "0.05 µg/L" in loud
    capped = CF.wait_check_help(0.01, "µg/L", has_longer=False)
    assert "makes no real difference for this case" not in capped

    resp = client.post("/api/sample-wait-check", json={"scenario": "epa", "inputs": {}, "options": {}})
    assert resp.status_code == 422
    assert "not available for EPA" in resp.json()["detail"]
    bad = client.post("/api/sample-wait-check", json={
        "scenario": "custom", "inputs": {**_custom_parts(_custom_body())[0], "forecast_stagnation_hours": 2001},
        "options": _custom_parts(_custom_body())[1],
    })
    assert bad.status_code == 422 and "2000" in bad.json()["detail"]


def test_wait_check_section_table_download_announcement_and_print_unchanged():
    html = HTML.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    mod = WAIT_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    assert html.index('id="ch3-diag"') < html.index('id="sample-wait-check-host"')
    assert '<div id="sample-wait-check-host"></div>' in html
    assert 'from "./wait_check.js"' in js and "wireSampleWaitCheck({" in js
    assert 'fetch(WAIT_CHECK_URL' in js
    assert 'WAIT_CHECK_URL = "/api/sample-wait-check"' in mod
    assert 'WAIT_CHECK_CSV_NAME = "pipememory_sample_wait_check.csv"' in mod
    assert 'WAIT_CHECK_TITLE = "Sample wait check"' in mod
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in wait_check.js"
    assert "wait-check-table" in css and "table-layout: fixed" in css and ".wait-check-table caption" in css
    assert ".wait-check-table tr.own td" in css
    assert "#sample-wait-check-host" in css[css.index("@media print"):]

    # The single-case print report is unchanged: no wait-check controls or wording in it.
    analyzed = S.custom_analyze(copy.deepcopy(ROWS), inner_radius_cm=0.95, wall_cm=0.22, forecast_day=40,
                                flush_log_confirmed=True, budget=1)
    page = RPT.print_report_html(analyzed, generated="2026-12-22", build="abc1234")
    for needle in ("Sample wait check", "sample-wait-check", "wait-check", "Download table"):
        assert needle not in page, needle

    fake_reply = {
        "summary": "Sample wait check: 5 waits checked.",
        "help": "The change column shows how far the low and high ends of the day forecast range move from the case's own wait, in µg/L. A shift under 0.05 µg/L at both ends makes no real difference to these numbers.",
        "rows": [
            {"wait_hours": "72", "day_forecast_range": "Day 57: 3.16–5.50 µg/L", "change": "0.00 / 0.00 µg/L", "is_own_wait": True},
            {"wait_hours": "96", "day_forecast_range": "Day 57: 3.26–5.80 µg/L", "change": "+0.09 / +0.30 µg/L", "is_own_wait": False},
            {"wait_hours": "144", "day_forecast_range": "Day 57: 3.35–6.17 µg/L", "change": "+0.18 / +0.67 µg/L", "is_own_wait": False},
            {"wait_hours": "240", "day_forecast_range": "Day 57: 3.36–6.62 µg/L", "change": "+0.20 / +1.12 µg/L", "is_own_wait": False},
            {"wait_hours": "2000", "day_forecast_range": "Day 57: 1.48–6.52 µg/L", "change": "-1.69 / +1.02 µg/L", "is_own_wait": False},
        ],
        "csv": "Sample wait (hours),Day forecast range,Change from own wait (low / high)\n"
               "72,Day 57: 3.16–5.50 µg/L,0.00 / 0.00 µg/L\n"
               "96,Day 57: 3.26–5.80 µg/L,+0.09 / +0.30 µg/L\n"
               "144,Day 57: 3.35–6.17 µg/L,+0.18 / +0.67 µg/L\n"
               "240,Day 57: 3.36–6.62 µg/L,+0.20 / +1.12 µg/L\n"
               "2000,Day 57: 1.48–6.52 µg/L,-1.69 / +1.02 µg/L\n",
    }
    fake_reply2 = dict(fake_reply, summary="Sample wait check: 4 waits checked.",
                       rows=fake_reply["rows"][:4], csv="Sample wait (hours),Day forecast range,Change from own wait (low / high)\n")
    script = f"""
const m = await import({json.dumps(WAIT_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const reply = {json.dumps(fake_reply)};
const reply2 = {json.dumps(fake_reply2)};
const section = m.sectionHtml({{ result: reply }});
check(section.includes('<h3 id="sample-wait-check-h">Sample wait check</h3>'), "section title");
check(section.includes("<caption>Sample wait check:"), "caption");
for (const head of ["Sample wait (hours)", "Day forecast range", "Change from own wait (low / high)"]) {{
  check(section.includes(`<th scope="col">${{head}}</th>`), "heading " + head);
}}
check((section.match(/<tr class="wait-row/g) || []).length === 5, "five rows");
check((section.match(/class="wait-row own" aria-current="true"/g) || []).length === 1, "own row marked");
check(section.includes('<td>72</td><td>Day 57: 3.16–5.50 µg/L</td><td>0.00 / 0.00 µg/L</td>'), "row values");
check(section.indexOf("<table") < section.indexOf('id="wait-check-help"'), "plain help line under table");
check(section.includes('id="wait-check-download" type="button">Download table (CSV)</button>'), "download button");
check(m.sectionHtml({{ loading: true }}).includes("Checking longer waits..."), "loading line");
const host = {{
  innerHTML: "", listeners: {{}},
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }},
  fire(t, e) {{ for (const fn of this.listeners[t] || []) fn(e); }},
}};
let source = {{ payload: {{ scenario: "custom", inputs: {{ forecast_stagnation_hours: 72 }}, options: {{}} }} }};
let calls = 0;
const announced = [], saved = [], notified = [];
const api = m.wireSampleWaitCheck({{
  host, getSource: () => source,
  requestCheck: async (payload) => {{ calls++; return payload.scenario === "field" ? reply2 : reply; }},
  saveCsv: (csv) => saved.push(csv),
  notify: (line, err) => notified.push([line, err]),
  announce: (line) => announced.push(line),
}});
check(api, "controller");
const done = await api.refresh();
check(done && done.rows.length === 5 && calls === 1, "one request and five rows");
check(host.innerHTML.includes('class="wait-row own" aria-current="true"'), "own row in host");
check(host.innerHTML.includes('id="wait-check-download" type="button">Download table (CSV)</button>'), "button in host");
check(announced.length === 1 && announced[0] === reply.summary, "one announcement on end");
check(saved.length === 0, "no download before click");
host.fire("click", {{ target: {{ closest: (sel) => (sel === "#wait-check-download" ? {{}} : null) }} }});
check(saved.length === 1 && saved[0] === reply.csv, "CSV download is the returned CSV");
check(notified[0][0] === "Table downloaded: pipememory_sample_wait_check.csv" && notified[0][1] === false, "download toast");
await api.refresh();
check(calls === 1 && announced.length === 1, "same inputs do not request or announce again");
source = {{ payload: {{ scenario: "field", inputs: {{ forecast_stagnation_hours: 120 }}, options: {{}} }} }};
await api.refresh();
check(calls === 2 && announced.length === 2 && announced[1] === reply2.summary, "new case gets one new announcement");
check(api.rows().length === 4, "controller rows update");
source = null;
api.refresh();
check(host.innerHTML === "", "section clears when no finished case is shown");
console.log("sample wait checks passed");
"""
    out = _node(script)
    assert "sample wait checks passed" in out
