"""Run all saved cases: table rows, bad-case skip row, 20-case cap, CSV and keyboard wiring."""
from __future__ import annotations

import copy
import csv
import io
import json
import math
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
RUN_JS = ROOT / "web" / "js" / "cases_run.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

RUN_ALL_HEADER = ["Case name", "Day forecast range", "Test plan count", "Sample wait (hours)", "Result"]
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


def _body(**overrides):
    body = dict(
        observations=copy.deepcopy(ROWS), budget=0, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=57, forecast_stagnation_hours=72, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=False, large_ensemble=False,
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


def _fmt_range(result: dict) -> str:
    q = result["qoi"]["quantiles"]

    def show(v: float) -> str:
        places = min(3, max(0, 2 - math.floor(math.log10(max(abs(v), 1e-9)))))
        return f"{v:.{places}f}"

    day = int(result["qoi"]["t_start"])
    return f"Day {day}: {show(q['q05'])}–{show(q['q95'])} µg/L"


def test_run_all_three_saved_cases_skips_bad_case_and_csv_matches_table():
    case_a = _save_custom(_body(material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
                                forecast_day=57, forecast_stagnation_hours=72, budget=0))
    case_b = _save_custom(_body(material="PEX", inner_radius_cm=0.603, wall_cm=0.190,
                                forecast_day=57, forecast_stagnation_hours=120, budget=1))
    case_c = _save_custom(_body(material="HDPE", inner_radius_cm=1.300, wall_cm=0.239,
                                forecast_day=57, forecast_stagnation_hours=336, budget=2))
    bad_data = json.loads(case_a["text"])
    bad_data["inputs"]["inner_radius_cm"] = 9.0  # outside the allowed 0.3..3.0 cm
    entries = [
        {"name": "alpha-line.json", "text": case_a["text"]},
        {"name": "beta-line.json", "text": case_b["text"]},
        {"name": "gamma-line.json", "text": case_c["text"]},
        {"name": "bad-radius.json", "text": json.dumps(bad_data)},
    ]
    res = client.post("/api/cases/run-all", json={"cases": entries, "total": 4})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["summary"] == "3 cases run, 1 skipped"
    assert data["total"] == 4 and data["ran"] == 3 and data["skipped"] == 1 and data["limited"] is False
    rows = data["rows"]
    assert len(rows) == 4
    assert [r["case_name"] for r in rows] == ["alpha-line.json", "beta-line.json", "gamma-line.json", "bad-radius.json"]

    # Good rows: the normal calculation reruns each case and gives the same plan count,
    # sample wait and day forecast range as Open case.
    for entry, row, wait in zip(entries[:3], rows[:3], (72, 120, 336)):
        opened = client.post("/api/case/open", json={"text": entry["text"]})
        assert opened.status_code == 200, opened.text
        live = opened.json()["results"]
        assert row["result"] == "PASS"
        assert row["test_plan_count"] == str(len(live["plan"]))
        assert row["sample_wait_hours"] == str(wait)
        assert row["day_forecast_range"] == _fmt_range(live)
        assert row["day_forecast_range"].startswith("Day 57: ")
        assert row["day_forecast_range"].endswith(" µg/L")

    # Bad case: listed with a short reason, with no invented result values.
    bad = rows[3]
    assert bad["day_forecast_range"] == "" and bad["test_plan_count"] == "" and bad["sample_wait_hours"] == ""
    assert "inputs.inner_radius_cm" in bad["result"]
    assert "0.3" in bad["result"] and "3" in bad["result"]
    assert "9" in bad["result"]
    assert bad["result"] != "PASS" and len(bad["result"]) <= 240

    # Download table CSV: one header row plus the same rows and values as the screen.
    parsed = list(csv.reader(io.StringIO(data["csv"])))
    assert parsed[0] == RUN_ALL_HEADER
    assert len(parsed) == 5
    expected = [[r["case_name"], r["day_forecast_range"], r["test_plan_count"], r["sample_wait_hours"], r["result"]]
                for r in rows]
    assert parsed[1:] == expected
    assert "limit" not in data["csv"].lower()
    assert len(data["csv"].splitlines()) == 5


def test_run_all_caps_at_twenty_and_says_ran_20_of_n():
    good = _save_custom(_body())
    entries = [{"name": f"case-{i:02d}.json", "text": good["text"] if i <= 2 else ""} for i in range(1, 26)]
    res = client.post("/api/cases/run-all", json={"cases": entries})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["limited"] is True and data["total"] == 25 and data["limit"] == 20
    assert len(data["rows"]) == 20
    assert data["ran"] == 2 and data["skipped"] == 18
    assert data["summary"] == "Ran 20 of 25. 2 cases run, 18 skipped"
    names = [r["case_name"] for r in data["rows"]]
    assert names[0] == "case-01.json" and names[-1] == "case-20.json"
    assert "case-21.json" not in names and "case-25.json" not in names
    assert all(r["result"] and len(r["result"]) <= 240 for r in data["rows"][2:])
    parsed = list(csv.reader(io.StringIO(data["csv"])))
    assert len(parsed) == 21 and parsed[0] == RUN_ALL_HEADER
    assert "Ran 20 of 25" not in data["csv"]


def test_run_all_button_dialog_keyboard_download_and_print_unchanged():
    html = HTML.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    mod = RUN_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    assert html.index('id="btn-import-cases"') < html.index('id="btn-run-all-cases"') < html.index('id="btn-export"')
    assert '>Run all saved cases</button>' in html
    assert 'id="cases-run-files" accept=".json,.txt,application/json,text/plain" multiple hidden aria-label="Choose saved case files to run"' in html
    assert 'id="cases-run-dlg" class="help-dlg run-all-dlg" aria-labelledby="cases-run-h" tabindex="-1"' in html
    assert '<caption>Saved cases: one row per case</caption>' in html
    for label in ("Case name", "Day forecast range", "Test plan count", "Sample wait (hours)", "Result"):
        assert f'<th scope="col">{label}</th>' in html
    assert 'id="cases-run-summary"' in html and 'aria-live' not in html[html.index('id="cases-run-summary"') - 120:html.index('id="cases-run-summary"') + 80]
    assert 'id="cases-run-download" type="button" disabled>Download table (CSV)</button>' in html
    assert 'id="cases-run-close"' in html and 'id="cases-run-rows"' in html
    assert 'from "./cases_run.js"' in js and "wireRunAllCases({" in js
    assert 'fetch(RUN_ALL_URL' in js and 'RUN_ALL_URL = "/api/cases/run-all"' in mod
    assert "RUN_ALL_LIMIT = 20" in mod
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in cases_run.js"
    assert "dialog.run-all-dlg" in css and "table-layout: fixed" in css
    assert "#cases-run-dlg" in css[css.index("@media print"):]

    # The single-case print report is unchanged: no run-all controls in it.
    analyzed = S.custom_analyze(copy.deepcopy(ROWS), inner_radius_cm=0.95, wall_cm=0.22, forecast_day=40,
                                flush_log_confirmed=True, budget=1)
    page = RPT.print_report_html(analyzed, generated="2026-12-22", build="abc1234")
    for needle in ("Run all saved cases", "cases-run", "run-all-dlg", "Download table", "run-table"):
        assert needle not in page, needle

    # Fake-DOM walk: file picker, one summary line, table rows, CSV download, one announcement,
    # Escape returns focus to Run all saved cases, and the first 20 of 25 files are sent.
    rows = [
        {"case_name": "alpha-line.json", "day_forecast_range": "Day 57: 3.16–5.50 µg/L",
         "test_plan_count": "0", "sample_wait_hours": "72", "result": "PASS"},
        {"case_name": "beta-line.json", "day_forecast_range": "Day 57: 2.21–6.26 µg/L",
         "test_plan_count": "1", "sample_wait_hours": "120", "result": "PASS"},
        {"case_name": "bad-radius.json", "day_forecast_range": "", "test_plan_count": "",
         "sample_wait_hours": "", "result": "Field inputs.inner_radius_cm must be from 0.3 to 3 cm; got 9."},
    ]
    csv_text = "Case name,Day forecast range,Test plan count,Sample wait (hours),Result\n" + "\n".join(
        ",".join(json.dumps(r[k], ensure_ascii=False) if any(ch in r[k] for ch in ',"\n') else r[k]
                 for k in ("case_name", "day_forecast_range", "test_plan_count", "sample_wait_hours", "result"))
        for r in rows
    ) + "\n"
    reply = {"rows": rows, "summary": "2 cases run, 1 skipped", "total": 3, "ran": 2, "skipped": 1,
             "limited": False, "limit": 20, "csv": csv_text}
    script = f"""
const m = await import({json.dumps(RUN_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
class El {{
  constructor(tag, attrs = {{}}, doc = null) {{
    this.tag = tag.toLowerCase(); this.attrs = {{ ...attrs }}; this.ownerDocument = doc;
    this.listeners = {{}}; this.children = []; this.parent = null;
    this.textContent = ""; this.className = ""; this.value = ""; this.files = []; this._open = "open" in attrs;
    this.disabled = "disabled" in attrs;
  }}
  get open() {{ return this._open; }}
  set open(v) {{ this._open = !!v; }}
  getAttribute(n) {{ return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }}
  setAttribute(n, v) {{ this.attrs[n] = String(v); if (n === "open") this._open = true; }}
  removeAttribute(n) {{ delete this.attrs[n]; if (n === "open") this._open = false; }}
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }}
  fire(t, e) {{ for (const fn of this.listeners[t] || []) fn(e); }}
  focus() {{ if (this.ownerDocument) this.ownerDocument.activeElement = this; }}
  appendChild(k) {{ k.parent = this; this.children.push(k); return k; }}
  replaceChildren(...kids) {{ this.children = []; for (const k of kids) this.appendChild(k); }}
  click() {{ this.clicked = (this.clicked || 0) + 1; }}
  async text() {{ return this._text || ""; }}
}}
const doc = {{ activeElement: null, createElement(tag) {{ return new El(tag, {{}}, doc); }} }};
const el = (tag, attrs = {{}}) => new El(tag, attrs, doc);
const dialog = el("dialog", {{ id: "cases-run-dlg" }});
dialog.showModal = () => {{ dialog.open = true; }};
dialog.close = () => {{ dialog.open = false; dialog.fire("close", {{}}); }};
const summary = el("p"), tbody = el("tbody");
const openButton = el("button"), closeButton = el("button"), fileInput = el("input");
const downloadButton = el("button", {{ disabled: "" }});
const announced = [], notified = [], saved = [], calls = [];
const reply = __REPLY__;
const requestRun = async (cases, total) => {{ calls.push({{ cases, total }}); return reply; }};
const api = m.wireRunAllCases({{
  dialog, summary, tbody, openButton, closeButton, fileInput, downloadButton,
  announce: (line) => announced.push(line), notify: (line, err) => notified.push([line, err]),
  requestRun, saveCsv: (csv) => saved.push(csv),
}});
check(api, "wireRunAllCases returns a controller");
check(downloadButton.disabled === true, "download starts disabled");
openButton.fire("click", {{ preventDefault() {{}} }});
check(fileInput.clicked === 1 && fileInput.value === "", "Run all saved cases opens the file picker");
fileInput.files = [
  {{ name: "alpha-line.json", text: async () => "alpha" }},
  {{ name: "beta-line.json", text: async () => "beta" }},
  {{ name: "bad-radius.json", text: async () => "bad" }},
];
fileInput.fire("change", {{}});
await new Promise((r) => setTimeout(r, 20));
check(dialog.open === true && doc.activeElement === dialog, "result panel opens with focus");
check(calls.length === 1 && calls[0].cases.length === 3 && calls[0].total === 3, "three files sent");
check(calls[0].cases[0].name === "alpha-line.json" && calls[0].cases[2].text === "bad", "names and text sent");
check(summary.textContent === "2 cases run, 1 skipped", "short summary line");
check(summary.className === "check-summary fail", "skipped run styled");
check(tbody.children.length === 3, "one row per case");
check(tbody.children[0].children.length === 5, "five columns per row");
const cellText = (tr) => tr.children.map((td) => td.textContent);
const shown = tbody.children.map(cellText);
check(JSON.stringify(shown[0]) === JSON.stringify(["alpha-line.json", "Day 57: 3.16–5.50 µg/L", "0", "72", "PASS"]), "PASS row values");
check(JSON.stringify(shown[1]) === JSON.stringify(["beta-line.json", "Day 57: 2.21–6.26 µg/L", "1", "120", "PASS"]), "PASS row 2 values");
check(shown[2][0] === "bad-radius.json" && shown[2][1] === "" && shown[2][4].includes("inner_radius_cm"), "skip row values");
check(tbody.children[2].className.includes("skip") && tbody.children[2].children[4].className.includes("skip"), "skip row styled");
check(downloadButton.disabled === false, "download enabled after run");
check(announced.length === 1 && announced[0] === "2 cases run, 1 skipped", "one announcement on run end");
check(saved.length === 0, "no download before button press");
downloadButton.fire("click");
check(saved.length === 1 && saved[0] === reply.csv, "Download table (CSV) saves the returned CSV");
check(notified.some(([line, err]) => line === "2 cases run, 1 skipped" && err === true), "toast shows skip count");
dialog.fire("keydown", {{ key: "Escape", preventDefault() {{}} }});
check(dialog.open === false && doc.activeElement === openButton, "Escape closes and returns focus");
check(announced.length === 1, "closing does not announce again");
const picked = m.pickRunCases(Array.from({{ length: 25 }}, (_, i) => ({{ name: `f${{i + 1}}.json` }})));
check(picked.batch.length === 20 && picked.total === 25 && picked.batch[19].name === "f20.json", "first 20 of 25 picked");
console.log("run all cases checks passed");
"""
    script = script.replace("__REPLY__", json.dumps(reply))
    out = _node(script)
    assert "run all cases checks passed" in out


def test_run_all_running_line_singular_and_limit_fallback():
    script = f"""
const m = await import({json.dumps(RUN_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
check(m.runningLine(1) === "Running 1 case...", "singular: " + m.runningLine(1));
check(m.runningLine(2) === "Running 2 cases...", "plural: " + m.runningLine(2));
const two = m.pickRunCases(["a.json", "b.json", "c.json"], 2);
check(two.batch.length === 2 && two.total === 3, "small limit");
const none = m.pickRunCases(["a.json", "b.json"], 0);
check(none.batch.length === 2 && none.total === 2, "invalid limit uses default cap");
console.log("run all helper checks passed");
"""
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "run all helper checks passed" in proc.stdout
