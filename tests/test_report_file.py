"""Saved report file: one self-contained offline HTML file, inline SVG chart, safe name and fallback box."""
from __future__ import annotations

import copy
import html
import json
import re
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
REPORT_JS = ROOT / "web" / "js" / "report_file.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _report_text(page: str) -> str:
    body = page.split("<body", 1)[1].split("</body>", 1)[0]
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    body = re.sub(r"<style.*?</style>", " ", body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", html.unescape(body)).strip()


@pytest.fixture(scope="module")
def run_result():
    body = dict(
        observations=copy.deepcopy(ROWS), budget=0, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=63, forecast_stagnation_hours=96, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=True, large_ensemble=False,
        flow_uncertain=False, flow_ramp=False, defer_wall_check=False,
        defer_sensitivity=False, slow_path=False,
    )
    resp = client.post("/api/custom/analyze", json=body)
    assert resp.status_code == 200, resp.text
    result = resp.json()
    assert result["forecast_day"] == 63 and result["adaptive_sigma_used"] is True
    return result


def test_saved_report_file_has_same_words_numbers_warnings_settings_methods_note_and_chart(run_result):
    data_file = "my lab results.csv"
    result = run_result
    # The report-file endpoint stamps today's date, so the print report must use today's date too.
    print_page = RPT.print_report_html(result, generated=time.strftime("%Y-%m-%d"), build="abc1234",
                                       version=S.APP_VERSION, data_file=data_file)
    resp = client.post("/api/report-file", json={
        "state": result, "data_file": data_file, "sample": False,
        "case_build": "abc1234", "case_note": "keep this case note",
    })
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"].startswith("text/html")
    page = resp.text

    # Same words and numbers as the print report, plus the chart section and top data-source line.
    report_text = _report_text(print_page)
    file_text = _report_text(page)
    assert set(re.findall(r"\d+(?:\.\d+)?", report_text)) <= set(re.findall(r"\d+(?:\.\d+)?", file_text))
    q = result["qoi"]["quantiles"]
    for text in (S._plain_range(q["q05"], q["q95"]), S._plain_num(q["q50"]),
                 "Chance of exceeding 5 µg/L (p_exceed)", "Recommended sample plan",
                 "Full warning list", "Model limits", "What was entered", "The answer",
                 "What this answer rests on", "keep this case note"):
        assert text in file_text, text
    assert "Methods note" in file_text
    assert '<h2 id="methods-note-heading">Methods note</h2>' in page
    note = S.methods_note_text(result, data_file=data_file)
    m = re.search(r'<p class="methods-note-text">(.*?)</p>', page, re.S)
    assert m, "methods note paragraph in saved report file"
    report_note = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
    assert report_note == note
    assert note in file_text
    assert "Settings on: lab noise estimated from my results." in file_text
    warnings = RPT._report_warnings(result)
    assert warnings, "the finished case must carry warnings to check"
    for warning in warnings:
        assert warning in file_text, warning

    # A line at the top names the file the data came from; the uploaded data file itself is not added.
    top = page.index('id="data-source-line"')
    assert '<p class="data-source" id="data-source-line"><b>Data came from:</b> my lab results.csv</p>' in page
    assert top < page.index('id="entered"')
    assert "t_start,tau,value" not in page and "data:text/csv" not in page
    assert "my lab results.csv" in page

    # Chart: plain inline SVG from the same result numbers, dashed forecast, no colour-only meaning.
    model = RPT._report_chart_model(result)
    assert model and model["summary"] in html.unescape(page)
    assert "Forecast: day 63" in html.unescape(page)
    assert page.count("<svg") == 1 and "</svg>" in page
    assert '<polyline class="forecast-line"' in page
    assert 'stroke-dasharray="7 4"' in page and 'stroke="#1b1f1c"' in page
    assert page.count('class="measured-point"') == len([p for p in model["points"] if not p["nd"]])
    assert page.count('class="measured-point"') + page.count('class="non-detect-point"') == len(model["points"])
    assert page.index('id="answer"') < page.index('id="report-chart"') < page.index('id="plan-section"')
    nd_state = copy.deepcopy(result)
    nd_state["observations"][2].update(sampled=True, value=None, dl=0.5)
    nd_svg = RPT._report_chart_svg(nd_state)
    assert 'class="non-detect-point"' in nd_svg and 'fill="#ffffff" stroke="#1b1f1c"' in nd_svg
    assert '<title id="report-chart-title">Result chart</title>' in page
    assert "Measured result: filled circle. Non-detect: open circle at the detection limit." in page
    assert "Forecast: dashed line (simulated)." in page

    # Self-contained: no outside links, no scripts, no images, no network requests.
    low = page.lower()
    for bad in ("http://", "https://", "<script", "</script", "<img", "<image", "javascript:",
                "<link", "<iframe", "<object", "<embed", "@import", "url(", "srcset="):
        assert bad not in low, bad
    assert not re.search(r"\b(?:href|src)\s*=", low)
    assert "<a " not in low and "<canvas" not in low
    assert "window.print" not in page and "fetch(" not in page

    # The existing print report stays separate and unchanged in shape (auto-print script, no SVG/file additions).
    assert "<script>" in print_page and "window.print()" in print_page
    assert 'id="data-source-line"' not in print_page and 'id="report-chart"' not in print_page
    assert "<svg" not in print_page
    check_file = RPT.print_report_html(result, generated="2026-12-22", build="abc1234",
                                       version=S.APP_VERSION, data_file=data_file, report_file=True)
    assert "<svg" in check_file and "<script" not in check_file and 'id="data-source-line"' in check_file
    assert client.post("/api/report", json={"state": result, "data_file": data_file}).status_code == 200
    bad = client.post("/api/report-file", json={"state": {}})
    assert bad.status_code == 422 and bad.json()["detail"].startswith("Cannot build this report file:")


def test_data_source_line_names_the_file_and_has_plain_fallbacks():
    epa_line = RPT._report_data_source_line({"mode": "epa"}, None, False)
    assert "Data came from:" in epa_line and S.FIG2_CSV.name in epa_line
    sample_line = RPT._report_data_source_line({"mode": "custom"}, None, True)
    assert "Data came from:" in sample_line and "built-in sample case" in sample_line
    custom_line = RPT._report_data_source_line({"mode": "custom"}, None, False)
    assert "Data came from:" in custom_line and "no data file" in custom_line
    named_line = RPT._report_data_source_line({"mode": "custom"}, "field-notes.csv", False)
    assert "Data came from:" in named_line and "field-notes.csv" in named_line


def test_report_file_fallback_box_path_safe_names_and_announcements():
    script = f"""
const m = await import({json.dumps(REPORT_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const tick = () => new Promise((r) => setTimeout(r, 0));
const safe = /^pipememory-report-[A-Za-z0-9-]+\\.html$/;

// Safe file name from a case name, with date fallback; no path or unsafe characters.
check(m.reportFileName("../../etc/Evil Case<>:\\"|?*.json", "2026-12-22") === "pipememory-report-Evil-Case.html", "safe case name");
check(m.reportFileName("north line.json", "2026-12-22") === "pipememory-report-north-line.html", "normal case name");
check(m.reportFileName("", "2026-12-22") === "pipememory-report-2026-12-22.html", "date fallback");
check(m.reportFileName("...", "2026-12-22") === "pipememory-report-2026-12-22.html", "dot name falls back to date");
const weirdDate = m.reportFileName("", "../../x");
check(/^pipememory-report-\\d{{4}}-\\d{{2}}-\\d{{2}}\\.html$/.test(weirdDate), "bad date is safe: " + weirdDate);
for (const name of [
  m.reportFileName("../../etc/Evil Case<>:\\"|?*.json", "2026-12-22"),
  m.reportFileName("A".repeat(200) + ".json", "2026-12-22"),
  m.reportFileName("", "2026-12-22"),
]) {{
  check(safe.test(name), "filename safe: " + name);
  check(!name.includes("/") && !name.includes("\\\\") && !name.includes(".."), "no path: " + name);
  check(name.length <= 90, "filename length: " + name);
}}
check(m.REPORT_FILE_URL === "/api/report-file", "local endpoint");
check(m.SAVE_REPORT_TEXT === "SAVE REPORT FILE", "button text");
check(m.REPORT_FILE_FALLBACK_LINE === "Copy the report from the box.", "fallback line");
const fallback = m.fallbackHtml();
check(fallback.includes('id="report-file-fallback"') && fallback.includes("hidden"), "fallback hidden markup");
check(fallback.includes('id="report-file-box"') && fallback.includes("readonly"), "readonly box");
check(fallback.includes('for="report-file-box"') && fallback.includes("Report file content"), "labelled box");
check(fallback.includes("Copy the report from the box."), "fallback wording in markup");
check(!/<script/i.test(fallback) && !/<img/i.test(fallback) && !/https?:\\/\\//i.test(fallback), "local fallback markup");

class El {{
  constructor(tag, id) {{
    this.tag = tag; this.id = id || ""; this.hidden = false; this.disabled = false;
    this.value = ""; this.textContent = ""; this.attrs = {{}};
    this.focused = false; this.selected = false; this.selection = null;
  }}
  setAttribute(name, value) {{ this.attrs[name] = String(value); if (name === "hidden") this.hidden = true; }}
  removeAttribute(name) {{ delete this.attrs[name]; if (name === "hidden") this.hidden = false; }}
  focus() {{ this.focused = true; }}
  select() {{ this.selected = true; }}
  setSelectionRange(a, b) {{ this.selection = [a, b]; }}
  closest(sel) {{ return this.id === "btn-save-report-file" && sel === "#btn-save-report-file" ? this : null; }}
}}
const button = new El("button", "btn-save-report-file");
const fallbackEl = new El("div", "report-file-fallback"); fallbackEl.hidden = true;
const message = new El("p", "report-file-message");
const box = new El("textarea", "report-file-box");
const els = {{
  "#btn-save-report-file": button, "#report-file-fallback": fallbackEl,
  "#report-file-box": box, "#report-file-message": message,
}};
const root = {{
  listeners: {{}},
  addEventListener(type, fn) {{ (this.listeners[type] ||= []).push(fn); }},
  querySelector(sel) {{ return els[sel] || null; }},
}};
const requests = [], downloads = [], announced = [], notes = [];
let failDownload = false;
const ctl = m.wireReportFile({{
  root,
  getSource: () => ({{
    state: {{ mode: "custom" }}, data_file: "my lab results.csv", sample: false,
    caseName: "../../etc/Evil Case<>:\\"|?*.json", case_build: "abc1234", case_note: "note",
  }}),
  requestFile: async (payload) => {{
    requests.push(payload);
    return "<!doctype html><html><body>Saved report</body></html>";
  }},
  downloadFile: (html, name) => {{
    downloads.push([html, name]);
    if (failDownload) throw new Error("browser blocked the download");
    return true;
  }},
  announce: (line) => announced.push(line),
  notify: (line, isError) => notes.push([line, isError]),
  now: () => "2026-12-22",
}});
check(!!ctl, "controller returned");
const click = () => {{
  for (const fn of root.listeners.click || []) fn({{
    target: button, preventDefault() {{}},
  }});
}};

// Success path: one saved announcement, safe filename, fallback stays hidden, payload has no raw file.
click();
await tick(); await tick();
check(requests.length === 1, "one request");
check(Object.keys(requests[0]).sort().join(",") === "case_build,case_note,data_file,sample,state", "payload keys: " + Object.keys(requests[0]));
check(requests[0].data_file === "my lab results.csv" && requests[0].sample === false, "context passed");
check(downloads.length === 1 && downloads[0][1] === "pipememory-report-Evil-Case.html", "download name: " + (downloads[0] || [])[1]);
check(downloads[0][0].includes("Saved report"), "download content");
check(announced.length === 1 && /Report file saved as pipememory-report-Evil-Case\\.html\\./.test(announced[0]), "one saved announcement: " + JSON.stringify(announced));
check(notes.length === 1 && notes[0][1] === undefined, "saved notice");
check(fallbackEl.hidden === true && box.value === "", "fallback hidden on success");
check(button.disabled === false, "button enabled again");

// Blocked download path: same content in read-only box, selected, one fallback announcement.
failDownload = true;
requests.length = 0; downloads.length = 0; announced.length = 0; notes.length = 0;
click();
await tick(); await tick();
check(requests.length === 1 && downloads.length === 1, "fallback request and attempted download");
check(fallbackEl.hidden === false, "fallback box opens");
check(message.textContent === "Copy the report from the box.", "fallback line: " + message.textContent);
check(box.value === downloads[0][0] && box.value.includes("Saved report"), "same content in box");
check(box.focused === true && box.selected === true && box.selection[0] === 0 && box.selection[1] === box.value.length, "text selected");
check(announced.length === 1 && announced[0] === "Copy the report from the box.", "one fallback announcement: " + JSON.stringify(announced));
check(notes.length === 0, "no extra notice on fallback");
check(button.disabled === false, "button enabled after fallback");
check(ctl.filename() === "pipememory-report-Evil-Case.html" && ctl.html().includes("Saved report"), "controller accessors");

// Download returning false also takes the fallback path.
failDownload = false;
const ctl2 = m.wireReportFile({{
  root,
  getSource: () => ({{ state: {{ mode: "custom" }}, caseName: "date-case", data_file: null, sample: false }}),
  requestFile: async () => "<!doctype html><html><body>Second</body></html>",
  downloadFile: () => false,
  announce: (line) => announced.push(line),
  notify: () => {{}},
  now: () => "2026-12-22",
}});
check(!!ctl2, "second controller");
announced.length = 0;
const ok = await ctl2.save();
check(ok === false && announced.length === 1 && announced[0] === "Copy the report from the box.", "false download falls back");
console.log("ok");
"""
    out = _node(script)
    assert out.strip() == "ok"


def test_report_file_is_local_wired_keyboard_ready_and_changelog_lists_it():
    mod = REPORT_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    # Local module only: no import, no request, no outside link, no new dependency.
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in report_file.js"
    assert "fetch(" not in mod and "XMLHttpRequest" not in mod and "new Image" not in mod
    assert 'REPORT_FILE_URL = "/api/report-file"' in mod
    assert 'SAVE_REPORT_TEXT = "SAVE REPORT FILE"' in mod
    assert 'REPORT_FILE_FALLBACK_LINE = "Copy the report from the box."' in mod
    assert "readonly" in mod and "setSelectionRange" in mod

    # App wiring: button is beside Print report in the finished-run panel, labelled, type button (Tab reachable).
    assert 'from "./report_file.js"' in js and "wireReportFile({" in js
    assert 'root: $("#ch3-diag")' in js
    assert 'id="btn-print-report" type="button">PRINT REPORT</button>' in js
    assert 'id="btn-save-report-file" type="button">' in js
    assert js.index('id="btn-print-report"') < js.index('id="btn-save-report-file"') < js.index("reportFileFallbackHtml()", js.index("function restsOnHtml"))
    assert "SAVE REPORT FILE" in js
    assert "function reportFileSource()" in js and "function reportFileCaseName(" in js
    assert "S.caseFileName = name" in js and "S.caseFileName = c.file_name" in js
    assert "downloadReportFile" in js and "REPORT_FILE_URL" in js
    assert "fetch(REPORT_FILE_URL" in js
    # No automatic upload or call when the page opens; only a click on the button asks the local server.
    call = js.index("reportFile = wireReportFile({")
    block = js[call:js.index("// Result chart", call)]
    assert "method: \"POST\"" in block and "announce" in block and "downloadFile: downloadReportFile" in block
    assert "state: noteSrc.state" in js and "data_file: noteSrc.data_file" in js
    assert "reportFileFallbackHtml()" in js

    # CSS: hidden fallback, labelled read-only box, wrapped buttons on narrow screens, print hidden.
    assert ".report-file-fallback[hidden] { display: none; }" in css
    assert ".report-file-box" in css and ".rests-on .ro-acts" in css
    assert ".report-file-fallback { display: none !important; }" in css
    assert "max-width: 100%" in css

    # Changelog: newest What is new entry keeps prior required words, and this increment stays listed.
    changelog_lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    first_bullet = next(line for line in changelog_lines if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("What is new", "Result chart", "Limits", "no outside request", "unchanged"):
        assert needle in first_bullet, needle
    report_bullet = next(line for line in changelog_lines
                         if line.startswith("- ") and "SAVE REPORT FILE" in line)
    for needle in ("SAVE REPORT FILE", "pipememory-report-", "Copy the report from the box.", "inline SVG"):
        assert needle in report_bullet, needle
