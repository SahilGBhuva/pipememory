"""Methods note: one plain paragraph from a finished case, with copy and print support."""
from __future__ import annotations

import copy
import html
import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
METHODS_JS = ROOT / "web" / "js" / "methods_note.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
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
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", html.unescape(body)).strip()


def test_methods_note_holds_case_values_version_and_off_setting_stays_out():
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
    assert result["forecast_day"] == 63 and result["forecast_stagnation_hours"] == 96
    assert result["adaptive_sigma"] is True and result["adaptive_sigma_blocked"] is False
    assert result["adaptive_sigma_used"] is True
    assert "methods_note" not in result and "Methods note" not in json.dumps(result)

    file_name = "my-lab-results.csv"
    note = S.methods_note_text(result, data_file=file_name)
    q = result["qoi"]["quantiles"]
    day_range = S._plain_range(q["q05"], q["q95"])
    assert note.startswith(f"PIPEMEMORY version {S.APP_VERSION}. ")
    assert f"Data source: Custom investigation; measurements entered by the user (not verified); data file {file_name}." in note
    assert "Number of points: 4." in note
    assert "Sample wait: 96 hours." in note
    assert "Forecast day: day 63." in note
    assert "Settings on: lab noise estimated from my results." in note
    assert f"Day-63 forecast range: {day_range} µg/L (90% range, simulated model output)." in note

    # A setting that was off is left out; only the one that actually ran is named.
    for off in ("wall thickness uncertain", "larger history ensemble", "flowing use between tests",
                "rising flow between tests"):
        assert off not in note, off
    for internal in ("adaptive_sigma", "wall_uncertain", "large_ensemble", "flow_uncertain", "flow_ramp"):
        assert internal not in note, internal
    # One plain paragraph, with no claim about water, health or safety.
    assert "\n" not in note and "\t" not in note and "\r" not in note
    low = note.lower()
    for claim in ("safe", "safety", "health", "water", "drinking", "advisory"):
        assert claim not in low, claim

    # The app gets the same paragraph from the local server endpoint.
    api_note = client.post("/api/methods-note", json={"state": result, "data_file": file_name})
    assert api_note.status_code == 200, api_note.text
    assert api_note.json() == {"text": note}

    # The print report gains the Methods note heading and the same paragraph after existing content.
    page = RPT.print_report_html(result, generated="2026-12-22", build="abc1234",
                                 version=S.APP_VERSION, data_file=file_name)
    assert '<h2 id="methods-note-heading">Methods note</h2>' in page
    assert page.index('id="limits"') < page.index('id="methods-note"') < page.index('<footer class="report-foot">')
    text = _report_text(page)
    heads = ["What was entered", "The answer", "Recommended sample plan", "What this answer rests on",
             "Full warning list", "Model limits", "Methods note"]
    pos = [text.index(h) for h in heads]
    assert pos == sorted(pos)
    m = re.search(r'<p class="methods-note-text">(.*?)</p>', page, re.S)
    assert m, "methods note paragraph in print report"
    report_note = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
    assert report_note == note
    # Existing report content is still present and unchanged in wording.
    assert "Median " in text and "90% range " in text and "Chance of exceeding 5 µg/L (p_exceed)" in text
    assert "Recommended sample plan" in text and "Full warning list" in text and "Model limits" in text
    assert "Made with build abc1234" in text and "Generated 2026-12-22" in text
    # /api/report uses the same paragraph and still works without a file name (no data file).
    api_page = client.post("/api/report", json={"state": result, "data_file": file_name})
    assert api_page.status_code == 200 and api_page.headers["content-type"].startswith("text/html")
    assert report_note in _report_text(api_page.text)
    plain_page = client.post("/api/report", json={"state": result}).text
    assert '<h2 id="methods-note-heading">Methods note</h2>' in plain_page
    assert "no data file" in _report_text(plain_page) and file_name not in plain_page
    # The downloadable plan export is unchanged: no methods note in it.
    md = S.export_markdown(result)
    assert "Methods note" not in md and file_name not in md


def test_methods_note_sources_units_options_none_and_sample_flag():
    # Field scenario with a loaded data file: file name in the note, no warning text.
    loaded = S.parse_field_csv("day,value\n8,0\n12,2.4\n96,4.2\n12,5.5\n")
    field = S.field_analyze(loaded["observations"], budget=0, forecast_day=loaded["forecast_day"])
    fnote = S.methods_note_text(field, data_file="field_warn_case.csv")
    fq = field["qoi"]["quantiles"]
    assert f"Data source: Field scenario; field data file field_warn_case.csv (values not verified)." in fnote
    assert "Number of points: 3." in fnote
    assert "Sample wait: 72 hours." in fnote
    assert "Forecast day: day 105." in fnote
    assert "Settings on: none (this mode has no option switches)." in fnote
    assert f"Day-105 forecast range: {S._plain_range(fq['q05'], fq['q95'])} µg/L (90% range, simulated model output)." in fnote
    assert "Data warnings" not in fnote and "Fewer than 6" not in fnote and "field_warn_case" in fnote
    no_file = S.methods_note_text(field)
    assert "no data file" in no_file and "field_warn_case.csv" not in no_file
    assert "default rows are simulated unless you entered them (not verified)" in no_file

    # EPA lab evidence: its own data file, 72-hour wait, day-27 range and mg/L unit.
    epa = S.epa_analyze("Fig2b", budget=0)
    enote = S.methods_note_text(epa)
    eq = epa["qoi"]["quantiles"]
    assert "Data source: EPA lab evidence; public-domain EPA laboratory data (Haupert et al., 2023); " \
           "sheet Fig2b; data file epa_fig2_long.csv." in enote
    assert "Number of points: 4." in enote and "Sample wait: 72 hours." in enote
    assert "Forecast day: day 27." in enote
    assert f"Day-27 forecast range: {S._plain_range(eq['q05'], eq['q95'])} mg/L (90% range, simulated model output)." in enote
    assert "µg/L" not in enote and "Settings on: none (this mode has no option switches)." in enote
    epage = RPT.print_report_html(epa, generated="2026-12-22", build="abc1234")
    assert '<h2 id="methods-note-heading">Methods note</h2>' in epage

    # Custom case with no options on and the sample flag set: no option names, built-in sample source.
    quiet = S.custom_analyze(copy.deepcopy(ROWS), budget=0, forecast_day=57, forecast_stagnation_hours=72,
                             inner_radius_cm=1.028, wall_cm=0.308, flush_log_confirmed=True,
                             defer_sensitivity=True)
    quiet["answer_rests_on"]["sensitivity"] = {"status": "done", "line": "Option check: ok."}
    qnote = S.methods_note_text(quiet)
    assert "Settings on: none." in qnote and "no data file" in qnote
    for label in ("wall thickness uncertain", "lab noise estimated from my results",
                  "larger history ensemble", "flowing use between tests", "rising flow between tests"):
        assert label not in qnote, label
    snote = S.methods_note_text(quiet, sample=True)
    assert "Data source: Custom investigation; built-in sample case (not real measurements); no data file." in snote
    assert "measurements entered by the user" not in snote
    assert "Settings on: none." in snote


def test_methods_note_ui_copy_copied_fallback_and_print_hidden():
    mod = METHODS_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    html = HTML.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert 'METHODS_NOTE_URL = "/api/methods-note"' in mod
    assert 'METHODS_NOTE_TITLE = "Methods note"' in mod
    assert 'COPY_TEXT = "Copy note"' in mod and 'COPIED_TEXT = "COPIED"' in mod
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in methods_note.js"
    assert 'from "./methods_note.js"' in js and "wireMethodsNote({" in js
    assert 'host: $("#methods-note-host")' in js
    assert 'fetch(METHODS_NOTE_URL' in js and "methodsNote?.refresh()" in js
    assert "methodsNoteSource" in js and "rememberNoteContext" in js
    assert html.index('id="ch3-diag"') < html.index('id="methods-note-host"') < html.index('id="sample-wait-check-host"')
    assert '<div id="methods-note-host"></div>' in html
    assert ".methods-note-text" in css and ".methods-note-box" in css and ".methods-note-fallback[hidden]" in css
    assert "#methods-note-host" in css[css.index("@media print"):]

    text = "PIPEMEMORY version 0.1. Data source: Custom investigation; data file lab.csv. " \
           "Number of points: 4. Day-57 forecast range: 3.16–5.50 µg/L (90% range, simulated model output)."
    script = f"""
const m = await import({json.dumps(METHODS_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const text = {json.dumps(text)};
const html = m.sectionHtml({{ text }});
check(html.includes('<h3 id="methods-note-h">Methods note</h3>'), "title");
check(html.includes('id="methods-note-copy" type="button">Copy note</button>'), "copy button");
check(html.includes('id="methods-note-text">' + text), "plain paragraph");
check(html.includes('<div class="methods-note-fallback" id="methods-note-fallback" hidden>'), "fallback hidden at first");
check(html.includes('<label for="methods-note-box">Methods note text</label>'), "text box has a label");
check(html.includes('id="methods-note-box" readonly'), "read-only text box");
check(!/<table|tabindex/.test(html), "no table and no extra tab stop");
const escaped = m.sectionHtml({{ text: "<b>&\\"x" }});
check(escaped.includes("&lt;b&gt;&amp;&quot;x") && !escaped.includes("<b>"), "escaped paragraph");
check(m.sectionHtml({{ error: "Could not build." }}).includes('role="alert"'), "error line");
check(m.COPIED_MS > 0 && m.COPY_TEXT === "Copy note" && m.COPIED_TEXT === "COPIED", "copy labels");

class El {{
  constructor(tag, text = "") {{
    this.tag = tag; this.textContent = text; this.value = text; this.hidden = false;
    this.focused = false; this.selected = false; this.selection = null;
  }}
  focus() {{ this.focused = true; }}
  select() {{ this.selected = true; }}
  setSelectionRange(a, b) {{ this.selection = [a, b]; }}
}}
const els = {{}};
let inner = "";
const host = {{
  listeners: {{}},
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }},
  async fire(t, e) {{ for (const fn of this.listeners[t] || []) await fn(e); }},
  querySelector(sel) {{ return els[sel] && !els[sel].hidden ? els[sel] : (els[sel] || null); }},
}};
Object.defineProperty(host, "innerHTML", {{
  get() {{ return inner; }},
  set(v) {{
    inner = v;
    els["#methods-note-copy"] = v.includes('id="methods-note-copy"') ? new El("button", "Copy note") : null;
    els["#methods-note-fallback"] = v.includes('id="methods-note-fallback"') ? Object.assign(new El("div"), {{ hidden: v.includes('id="methods-note-fallback" hidden') }}) : null;
    const boxText = (v.match(/<textarea[^>]*>([\\s\\S]*?)<\\/textarea>/) || [])[1] || "";
    els["#methods-note-box"] = v.includes('id="methods-note-box"') ? Object.assign(new El("textarea", boxText), {{ readOnly: v.includes("readonly") }}) : null;
  }},
}});
let source = {{ key: "case-1", state: {{ mode: "custom" }}, data_file: "lab.csv", sample: false }};
let calls = 0;
const announced = [], notified = [], copied = [], timers = [];
let failCopy = false;
const api = m.wireMethodsNote({{
  host, getSource: () => source,
  requestNote: async (payload) => {{
    calls++;
    return {{ text: payload.data_file === "lab2.csv" ? "SECOND NOTE 2.00–3.00 µg/L" : text }};
  }},
  copyText: async (t) => {{ if (failCopy) throw new Error("not allowed"); copied.push(t); }},
  announce: (line) => announced.push(line),
  notify: (line, err) => notified.push([line, err]),
  setTimeoutFn: (fn) => {{ timers.push(fn); return timers.length; }},
  clearTimeoutFn: () => {{}},
}});
check(api, "controller");
const first = await api.refresh();
check(first === text && calls === 1, "one request and the note text");
check(inner.includes('<h3 id="methods-note-h">Methods note</h3>'), "section built in host");
check(announced.length === 1 && announced[0] === "Methods note ready.", "one announcement when built");
check(els["#methods-note-fallback"].hidden === true, "fallback hidden before copy");
check(els["#methods-note-box"].value === text && els["#methods-note-box"].readOnly, "box holds the note");
await api.refresh();
check(calls === 1 && announced.length === 1, "same case does not rebuild or announce again");

const btn = els["#methods-note-copy"];
await host.fire("click", {{ target: {{ closest: (sel) => (sel === "#methods-note-copy" ? btn : null) }} }});
await new Promise((r) => setTimeout(r, 0));
check(copied.length === 1 && copied[0] === text, "copy gets the plain paragraph");
check(btn.textContent === "COPIED", "COPIED shows after copy");
check(els["#methods-note-box"].value === text, "copy path fills the box");
check(els["#methods-note-fallback"].hidden === true, "fallback stays hidden on success");
check(timers.length === 1, "COPIED has a reset timer");
timers[0]();
check(btn.textContent === "Copy note", "button returns to Copy note");

failCopy = true;
await host.fire("click", {{ target: {{ closest: (sel) => (sel === "#methods-note-copy" ? btn : null) }} }});
await new Promise((r) => setTimeout(r, 0));
check(els["#methods-note-fallback"].hidden === false, "fallback shown when copy is not allowed");
const box = els["#methods-note-box"];
check(box.value === text && box.focused && box.selected, "box is filled and selected");
check(box.selection && box.selection[0] === 0 && box.selection[1] === text.length, "box text is selected");
check(notified.length === 1 && notified[0][1] === true, "plain fallback message");

source = {{ key: "case-2", state: {{ mode: "custom" }}, data_file: "lab2.csv", sample: false }};
const second = await api.refresh();
check(calls === 2 && second.startsWith("SECOND NOTE"), "new case builds a new note");
check(announced.length === 2 && announced[1] === "Methods note ready.", "new case gets one new announcement");
check(inner.includes("SECOND NOTE 2.00–3.00 µg/L"), "new paragraph in host");
source = null;
api.refresh();
check(inner === "" && api.text() === "", "section clears when no finished case is shown");
console.log("methods note checks passed");
"""
    assert "methods note checks passed" in _node(script)
