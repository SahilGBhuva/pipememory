"""Check this copy panel: four local cases, PASS/FAIL rows, live line, focus return."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import selfcheck as SC

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "web" / "js" / "check_copy.js"
client = TestClient(A.app)


def test_check_copy_button_is_in_help_header_and_panel_is_local():
    html = client.get("/app").text
    assert html.count('id="live-status"') == 1
    help_match = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S)
    assert help_match, "Help panel is missing"
    help_html = help_match.group(0)
    head_match = re.search(r'<div class="help-acts">.*?</div>', help_html, re.S)
    assert head_match, "Help action row is missing"
    head = head_match.group(0)
    for needle in ('id="btn-check-copy"', 'id="btn-whats-new"', 'id="help-close"'):
        assert needle in head, needle
    assert head.index('id="btn-check-copy"') < head.index('id="btn-whats-new"') < head.index('id="help-close"')
    assert 'aria-controls="check-copy-dlg"' in head
    assert ">Check this copy</button>" in head
    assert html.index('id="btn-check-copy"') < html.index('id="check-copy-dlg"')

    dlg = re.search(r'<dialog[^>]*id="check-copy-dlg".*?</dialog>', html, re.S)
    assert dlg, "Check this copy panel is missing"
    panel = dlg.group(0)
    assert 'aria-labelledby="check-copy-h"' in panel
    assert 'tabindex="-1"' in panel
    assert 'id="check-copy-h">Check this copy<' in panel
    assert 'id="check-copy-close"' in panel and ">Close</button>" in panel
    assert 'id="check-copy-rows"' in panel
    assert 'id="check-copy-summary"' in panel and "Checking..." in panel
    assert not re.search(r"https?://", panel)

    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    mod = JS.read_text(encoding="utf-8")
    assert 'from "./check_copy.js"' in js and "wireCheckCopy" in js
    assert "fetch(CHECK_CASE_URL" in js
    assert "http://" not in mod and "https://" not in mod
    assert 'export const CHECK_CASE_URL = "/api/selfcheck/case/";' in mod
    assert 'export const CHECKING_TEXT = "Checking...";' in mod
    assert 'export const CHECK_CASE_KEYS = ["epa_fig2b", "custom_example", "plain_fd", "plain_fd_336"];' in mod


def test_check_copy_short_line_fallbacks_and_failure_summary():
    script = f"""
const m = await import({json.dumps(JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
check(m.shortLine({{ answer: null }}) === "The answer could not be computed.", "missing answer");
check(m.shortLine({{ answer: 2.5, unit: "µg/L", expected_low: null, expected_high: null }}) === "Answer 2.500 µg/L.", "answer without range");
const pass = [{{ passed: true }}, {{ passed: true }}];
check(m.summaryLine(pass) === "2 of 2 passed", "all passed: " + m.summaryLine(pass));
const fail = [{{ passed: true }}, {{ passed: false }}];
check(m.summaryLine(fail) === "1 of 2 passed. FAIL: one or more cases did not pass.", "failed summary: " + m.summaryLine(fail));
console.log("check copy fallback checks passed");
"""
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "check copy fallback checks passed" in proc.stdout


def test_selfcheck_case_endpoint_returns_same_results_without_changing_selfcheck(monkeypatch):
    values = {"epa_fig2b": 2.37, "custom_example": 4.259, "plain_fd": 3.393, "plain_fd_336": 3.499}
    for key, value in values.items():
        monkeypatch.setitem(SC._ANSWERS, key, lambda value=value: value)
    full = client.get("/api/selfcheck").json()
    assert set(full) == {"version", "build", "pass_meaning", "fail_message", "all_passed", "results"}
    assert [r["key"] for r in full["results"]] == list(SC.CASE_KEYS)
    assert full["all_passed"] is True
    for expected in full["results"]:
        response = client.get(f"/api/selfcheck/case/{expected['key']}")
        assert response.status_code == 200, response.text
        assert response.json() == expected
    assert client.get("/api/selfcheck/case/not-a-case").status_code == 404
    assert client.post("/api/selfcheck/case/plain_fd").status_code == 405


def test_selfcheck_case_endpoint_reports_fail_when_a_case_cannot_be_computed(monkeypatch):
    def broken():
        raise RuntimeError("broken copy")

    monkeypatch.setitem(SC._ANSWERS, "plain_fd", broken)
    response = client.get("/api/selfcheck/case/plain_fd")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["passed"] is False and data["status"] == "FAIL"
    assert data["answer"] is None
    assert data["line"] == (
        "Plain finite-difference case (72-hour wait): the answer could not be computed, "
        "reference 3.393 µg/L, FAIL.")


def test_check_copy_panel_runs_four_cases_shows_pass_line_and_fail_line():
    data = client.get("/api/selfcheck").json()
    assert data["all_passed"] is True
    results = data["results"]
    assert [r["key"] for r in results] == list(SC.CASE_KEYS)
    failed = SC.evaluate_case("custom_example", 4.259, reference=6.0)
    assert failed["passed"] is False and failed["status"] == "FAIL"
    fail_results = [failed if r["key"] == "custom_example" else r for r in results]

    script = f"""
const m = await import({json.dumps(JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const results = {json.dumps(results)};
const failResults = {json.dumps(fail_results)};
class El {{
  constructor(tag, doc) {{
    this.tagName = tag.toUpperCase(); this.ownerDocument = doc;
    this.children = []; this.listeners = {{}}; this.textContent = ""; this.className = "";
    this.open = false;
  }}
  appendChild(child) {{ this.children.push(child); return child; }}
  replaceChildren(...children) {{ this.children = children; }}
  setAttribute(name) {{ if (name === "open") this.open = true; }}
  removeAttribute(name) {{ if (name === "open") this.open = false; }}
  addEventListener(type, fn) {{ (this.listeners[type] ||= []).push(fn); }}
  fire(type, event = {{}}) {{ for (const fn of this.listeners[type] || []) fn(event); }}
  focus() {{ this.ownerDocument.activeElement = this; }}
  showModal() {{ this.open = true; }}
  close() {{ if (!this.open) return; this.open = false; this.fire("close"); }}
  text() {{ return [this.textContent, ...this.children.map((c) => c.text())].filter(Boolean).join(" "); }}
}}
const tick = () => new Promise((r) => setTimeout(r, 0));
const doc = {{ activeElement: null, createElement(tag) {{ return new El(tag, doc); }} }};
function makePanel(runCase) {{
  const dialog = new El("dialog", doc);
  const rows = new El("ul", doc);
  const summary = new El("p", doc);
  const openButton = new El("button", doc);
  const closeButton = new El("button", doc);
  const lines = [];
  const panel = m.wireCheckCopy({{
    dialog, rows, summary, openButton, closeButton,
    announce: (text) => lines.push(text), runCase,
  }});
  check(panel, "panel wiring");
  return {{ dialog, rows, summary, openButton, closeButton, lines }};
}}

// Pass run: one case at a time, Checking... while it runs, four PASS rows, pass line announced once.
const pending = [];
const pass = makePanel((key) => new Promise((resolve) => {{
  pending.push(() => resolve(results.find((r) => r.key === key)));
}}));
check(m.CHECK_CASE_URL === "/api/selfcheck/case/", "local endpoint only");
check(!/^https?:/.test(m.CHECK_CASE_URL), "endpoint must be local");
pass.openButton.fire("click", {{ preventDefault() {{}} }});
check(pass.dialog.open, "dialog must open");
check(doc.activeElement === pass.dialog, "focus must move to the panel");
check(pass.summary.textContent === m.CHECKING_TEXT, "Checking... while running: " + pass.summary.textContent);
check(pass.rows.children.length === 0, "no rows before the first answer");
check(pass.lines.length === 0, "must not announce while running");
for (let i = 0; i < 4; i++) {{
  await tick();
  check(pending.length === i + 1, "one case at a time, pending " + pending.length);
  pending[i]();
  await tick();
  check(pass.rows.children.length === i + 1, "one row per finished case: " + pass.rows.children.length);
  if (i < 3) check(pass.summary.textContent === m.CHECKING_TEXT, "still checking after row " + (i + 1));
}}
check(pass.rows.children.length === 4, "four rows");
const names = pass.rows.children.map((row) => row.children[0].textContent);
check(JSON.stringify(names) === JSON.stringify(results.map((r) => r.label)), "row names: " + JSON.stringify(names));
const rowTexts = pass.rows.children.map((row) => row.text());
for (const r of results) check(rowTexts.some((t) => t.includes(r.label)), "row name " + r.label);
check(rowTexts.every((t) => t.includes("PASS") && !t.includes("FAIL")), "each row PASS: " + JSON.stringify(rowTexts));
check(rowTexts.some((t) => t.includes("2.370 mg/L")), "short line: " + JSON.stringify(rowTexts));
check(pass.summary.textContent === "4 of 4 passed", "pass line: " + pass.summary.textContent);
check(pass.lines.length === 1 && pass.lines[0] === "4 of 4 passed", "announce the last line once: " + JSON.stringify(pass.lines));

// Escape closes, returns focus, keeps the result on screen and does not announce again.
let prevented = false;
pass.dialog.fire("keydown", {{ key: "Escape", preventDefault() {{ prevented = true; }} }});
check(prevented, "Escape handled");
check(!pass.dialog.open, "Escape must close the panel");
check(doc.activeElement === pass.openButton, "focus must return to the Check this copy button");
check(pass.summary.textContent === "4 of 4 passed", "result stays until the panel closes");
check(pass.lines.length === 1, "closing must not announce again");

// Close button stays usable while a run is in progress; a closed panel stops updating.
const pending2 = [];
const again = makePanel((key) => new Promise((resolve) => {{
  pending2.push(() => resolve(results.find((r) => r.key === key)));
}}));
again.openButton.fire("click", {{ preventDefault() {{}} }});
await tick();
pending2[0]();
await tick();
check(again.rows.children.length === 1, "first row shown before close");
again.closeButton.fire("click");
check(!again.dialog.open && doc.activeElement === again.openButton, "Close button closes and returns focus");
for (const resolve of pending2.slice(1)) resolve();
await tick();
check(again.rows.children.length === 1, "closed panel must stop adding rows");
check(again.lines.length === 0, "closed panel must not announce");

// One failing case: clear FAIL row and FAIL line, announced once.
const fail = makePanel(async (key) => failResults.find((r) => r.key === key));
fail.openButton.fire("click", {{ preventDefault() {{}} }});
for (let i = 0; i < 20 && fail.summary.textContent === m.CHECKING_TEXT; i++) await tick();
check(fail.rows.children.length === 4, "four rows on the fail run: " + fail.rows.children.length);
const failTexts = fail.rows.children.map((row) => row.text());
const failedRow = failTexts.find((t) => t.includes("Custom example"));
check(failedRow && failedRow.includes("FAIL"), "clear FAIL row: " + JSON.stringify(failTexts));
check(failedRow && !failedRow.includes("PASS"), "failed row must not show PASS");
check(failTexts.filter((t) => t.includes("PASS")).length === 3, "three rows PASS: " + JSON.stringify(failTexts));
check(fail.summary.textContent === "3 of 4 passed. FAIL: one or more cases did not pass.",
  "FAIL line: " + fail.summary.textContent);
check(fail.lines.length === 1 && fail.lines[0] === fail.summary.textContent,
  "announce the FAIL line once: " + JSON.stringify(fail.lines));
console.log("check this copy checks passed");
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "check this copy checks passed" in proc.stdout
