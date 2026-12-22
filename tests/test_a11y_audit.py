"""Whole-page accessibility audit checks: names, roles, tables, images and keyboard focus."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
APP_HTML = ROOT / "web" / "app.html"
APP_JS = ROOT / "web" / "js" / "app.js"
CASES_IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
RUN_JS = ROOT / "web" / "js" / "run_status.js"
client = TestClient(A.app)


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_served_page_charts_tables_dialogs_and_live_regions_have_names_and_headers():
    html = client.get("/app").text
    assert html.count('id="live-status"') == 1
    for needle in (
        '<div id="live-status" class="sr-only" role="status" aria-live="polite" aria-atomic="true" aria-label="Run and result announcements"></div>',
        '<div id="pipe" role="img" aria-label="3D cutaway of the pipe wall, coloured by solver-computed benzene concentration"></div>',
        '<svg id="profile-svg" width="250" height="96" role="img" aria-label="Radial benzene concentration profile in the pipe wall, now"></svg>',
        '<svg id="ev-svg" role="img" aria-label="Measured and forecast benzene concentrations over time"></svg>',
        '<svg id="cand-svg" role="img" aria-label="Candidate test usefulness scores"></svg>',
        '<div class="tour" id="tour" role="dialog" aria-live="polite" aria-labelledby="tour-h">',
        '<h3 id="tour-h"></h3>',
        'aria-label="Saved cases export status"',
        'aria-label="Case note"',
        'aria-label="History count"',
        'aria-label="History search result"',
        'aria-label="Compare status"',
        'aria-label="Import summary" id="cases-import-summary" role="status" aria-live="polite"',
    ):
        assert needle in html, needle

    for dialog_id in ("help-dlg", "whats-new-dlg", "check-copy-dlg", "limits-dlg",
                      "case-save-dlg", "compare-dlg", "cases-import-dlg", "cases-run-dlg"):
        tag = re.search(rf'<dialog\b[^>]*\bid="{dialog_id}"[^>]*>', html)
        assert tag and 'aria-labelledby="' in tag.group(0), dialog_id

    for table in re.findall(r"<table\b[^>]*>.*?</table>", html, re.S):
        opening = table.split(">", 1)[0]
        assert "<th" in table, "table has no header cells"
        assert "<caption" in table or "aria-label=" in opening, "table has no accessible name"


def test_dynamic_tables_images_and_status_lines_are_named():
    js = APP_JS.read_text(encoding="utf-8")
    for needle in (
        'aria-label="EPA measured values"',
        'id="obs-table" aria-label="Field observations"',
        'id="cu-table" aria-label="Custom sample observations"',
        'aria-label="EPA benchmark comparison"',
        'id="run-working" role="timer" aria-label="Run working time"',
        'id="run-cancel" type="button" aria-label="Cancel run" hidden>CANCEL</button>',
        'id="field-wait-warn" class="callout warn" role="status" aria-label="Sample wait warning"',
        'class="callout warn cu-prewarn" role="status" aria-label="Sample wait warning"',
        'id="cu-wait-warn" class="callout warn" role="status" aria-label="Sample wait warning"',
        'id="cu-why" role="status" aria-label="Run readiness" aria-live="polite"',
        'role="status" aria-label="Plan summary"',
    ):
        assert needle in js, needle

    dynamic_tables = re.findall(r"<table\b[^>]*>.*?</table>", js, re.S)
    assert dynamic_tables, "dynamic tables not found"
    for table in dynamic_tables:
        opening = table.split(">", 1)[0]
        assert "<th" in table, "dynamic table has no header cells"
        assert "<caption" in table or "aria-label=" in opening, "dynamic table has no accessible name"

    # Error alerts are named live regions too.
    assert 'role="alert" aria-label="Analysis error"' in js
    for path, label in (
        (ROOT / "web" / "js" / "field_file.js", 'role="alert" aria-label="Data file error"'),
        (ROOT / "web" / "js" / "methods_note.js", 'role="alert" aria-label="Methods note error"'),
        (ROOT / "web" / "js" / "wait_check.js", 'role="alert" aria-label="Sample wait check error"'),
    ):
        assert label in path.read_text(encoding="utf-8"), path.name

    # The working line is not a live region: updates must not announce every second.
    assert 'aria-live' not in js[js.index('id="run-working"'):js.index('id="run-cancelled"')]


def test_saved_case_delete_button_names_its_case():
    mod = CASES_IMPORT_JS.read_text(encoding="utf-8")
    assert 'const caseName = String(c?.case_name ?? "").trim() || "Unnamed case";' in mod
    assert 'setAttr(delBtn, "aria-label", `Delete case ${caseName}`);' in mod
    assert 'setAttr(delBtn, "aria-label", DELETE_ACTION_TEXT)' not in mod
    assert 'delBtn.textContent = DELETE_ACTION_TEXT;' in mod


def test_cancel_and_finish_return_focus_and_file_import_restores_focus():
    js = APP_JS.read_text(encoding="utf-8")
    for needle in (
        '$("#field-file-load")?.focus({ preventScroll: true });',
        '$("#cu-import")?.focus({ preventScroll: true });',
        'if (!document.activeElement || document.activeElement === document.body) $("#cu-run")?.focus({ preventScroll: true });',
        'if (m === "field" && (!document.activeElement || document.activeElement === document.body)) $("#rerun")?.focus({ preventScroll: true });',
    ):
        assert needle in js, needle

    script = f"""
const m = await import({json.dumps(RUN_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
class El {{
  constructor() {{
    this.hidden = true; this.textContent = ""; this.attrs = {{}};
    this.classList = {{ add: () => {{}}, remove: () => {{}}, contains: () => false }};
  }}
  setAttribute(k, v) {{ this.attrs[k] = String(v); }}
  removeAttribute(k) {{ delete this.attrs[k]; }}
}}
let now = 0; let nextId = 1; const intervals = new Map();
const setIntervalFn = (fn) => {{ const id = nextId++; intervals.set(id, fn); return id; }};
const clearIntervalFn = (id) => {{ intervals.delete(id); }};
const advance = (ms) => {{ now += ms; for (const fn of [...intervals.values()]) fn(); }};
const make = () => {{
  const els = {{ button: new El(), working: new El(), cancel: new El(), cancelled: new El(), reason: new El() }};
  const doc = {{ activeElement: null }};
  els.cancel.ownerDocument = doc;
  let focused = 0;
  els.button.focus = () => {{ focused++; }};
  const status = m.wireRunStatus({{ ...els, now: () => now, setIntervalFn, clearIntervalFn }});
  return {{ els, doc, status, focusCount: () => focused }};
}};
// Keyboard cancel: focus was on CANCEL when it was hidden; focus returns to the run button.
{{
  const {{ els, doc, status, focusCount }} = make();
  status.start(); advance(1000);
  doc.activeElement = els.cancel;
  check(status.cancel() === true, "cancel runs");
  check(els.cancel.hidden && focusCount() === 1, "cancel returns focus to the run button");
}}
// A finish while CANCEL has focus also returns focus to the run button.
{{
  now = 0; intervals.clear(); nextId = 1;
  const {{ els, doc, status, focusCount }} = make();
  status.start(); advance(1000);
  doc.activeElement = els.cancel;
  status.finish();
  check(els.cancel.hidden && focusCount() === 1, "finish returns focus to the run button");
}}
// If focus was elsewhere, cancel must not steal it.
{{
  now = 0; intervals.clear(); nextId = 1;
  const {{ els, doc, status, focusCount }} = make();
  status.start(); advance(1000);
  doc.activeElement = els.button;
  check(status.cancel() === true, "cancel runs without cancel focus");
  check(focusCount() === 0, "cancel must not steal focus");
}}
console.log("a11y focus checks passed");
"""
    out = _node(script)
    assert "a11y focus checks passed" in out
