"""Regression tests for the five bugs found by the cleanup pass."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "js" / "app.js"
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
SELFCHECK_JS = ROOT / "web" / "js" / "selfcheck.js"
client = TestClient(A.app)


def _node(script: str) -> str:
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _segment(text: str, start: str, end: str) -> str:
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


def test_fresh_and_new_data_loaders_clear_old_saved_case_name():
    js = APP_JS.read_text(encoding="utf-8")

    assert "S.caseFileName = null;" in _segment(js, "function startFreshCustom()", "async function api(")
    assert "S.caseFileName = null;" in _segment(js, "async function trySampleCase()", "function resetSampleCase()")
    assert "S.caseFileName = null;" in _segment(js, "function resetSampleCase()", "async function loadCustomExample()")
    assert "S.caseFileName = null;" in _segment(js, "async function loadEpaFig2bExample()", "async function importCsvText(")
    assert "S.caseFileName = null;" in _segment(js, "async function importCsvText(", "function addPlannedTest(")
    field_load = _segment(
        js,
        "S.field.file = { name: f.name, warnings, check, columns };",
        "if (prevWasExample) clearFieldResultForDataChange();",
    )
    assert "S.caseFileName = null;" in field_load
    reset_line = next(line for line in js.splitlines() if '#reset-obs' in line and ".onclick" in line)
    assert "S.caseFileName = null;" in reset_line


def test_failed_saved_case_storage_shows_memory_and_case_file_message():
    records = {
        "alpha": {
            "case_name": "alpha-line.json", "pipe_material": "HDPE", "inner_radius_cm": "1.028",
            "wall_thickness_cm": "0.308", "detection_limit": "0.5", "unit": "µg/L",
            "sample_days_count": "4", "budget": "0", "forecast_day": "57",
            "sample_wait_hours": "72", "fit_q05": "1", "fit_q25": "2", "fit_q50": "3",
            "fit_q75": "4", "fit_q95": "5", "forecast_low": "1", "forecast_high": "5",
            "status": "pass", "saved_at": "2026-12-20T10:00:00Z", "note": "first", "case_text": "{}",
        },
        "beta": {
            "case_name": "beta-line.json", "pipe_material": "HDPE", "inner_radius_cm": "1.028",
            "wall_thickness_cm": "0.308", "detection_limit": "0.5", "unit": "µg/L",
            "sample_days_count": "4", "budget": "0", "forecast_day": "57",
            "sample_wait_hours": "72", "fit_q05": "1", "fit_q25": "2", "fit_q50": "3",
            "fit_q75": "4", "fit_q95": "5", "forecast_low": "1", "forecast_high": "5",
            "status": "pass", "saved_at": "2026-12-20T10:00:01Z", "note": "second", "case_text": "{}",
        },
        "gamma": {
            "case_name": "gamma-line.json", "pipe_material": "HDPE", "inner_radius_cm": "1.028",
            "wall_thickness_cm": "0.308", "detection_limit": "0.5", "unit": "µg/L",
            "sample_days_count": "4", "budget": "0", "forecast_day": "57",
            "sample_wait_hours": "72", "fit_q05": "1", "fit_q25": "2", "fit_q50": "3",
            "fit_q75": "4", "fit_q95": "5", "forecast_low": "1", "forecast_high": "5",
            "status": "pass", "saved_at": "2026-12-20T10:00:02Z", "note": "third", "case_text": "{}",
        },
    }
    script = r"""
const m = await import(__IMPORT_JS__);
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const store = new Map();
let blockWrites = false;
const storage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { if (blockWrites) throw new Error("storage blocked"); store.set(k, String(v)); },
};
class El {
  constructor(tag, attrs = {}, doc = null) {
    this.tag = tag.toLowerCase(); this.attrs = { ...attrs }; this.ownerDocument = doc;
    this.hidden = "hidden" in attrs; this.listeners = {}; this.children = []; this.parent = null;
    this.textContent = ""; this.className = ""; this.value = ""; this.files = []; this._open = "open" in attrs;
  }
  get open() { return this._open; }
  set open(v) { this._open = !!v; }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); if (n === "hidden") this.hidden = true; if (n === "open") this._open = true; }
  removeAttribute(n) { delete this.attrs[n]; if (n === "hidden") this.hidden = false; if (n === "open") this._open = false; }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  fire(t, e) { for (const fn of this.listeners[t] || []) fn(e); }
  focus() { if (this.ownerDocument) this.ownerDocument.activeElement = this; }
  appendChild(k) { k.parent = this; this.children.push(k); return k; }
  replaceChildren(...kids) { this.children = []; for (const k of kids) this.appendChild(k); }
  click() { this.clicked = (this.clicked || 0) + 1; }
}
const doc = { activeElement: null, createElement(tag) { return new El(tag, {}, doc); } };
const el = (tag, attrs = {}) => new El(tag, attrs, doc);
const dialog = el("dialog");
dialog.showModal = () => { dialog.open = true; };
dialog.close = () => { dialog.open = false; dialog.fire("close", {}); };
const summary = el("p"), note = el("p"), filled = el("p");
const skipped = el("ul"), skippedWrap = el("div");
const savedList = el("ul"), savedCount = el("span"), emptyNote = el("p");
const closeButton = el("button"), openButton = el("button"), fileInput = el("input");
const fileMessage = el("p", { hidden: "" });
const announced = [], notified = [];
const cases = __CASES__;
const reply = { cases: [cases.gamma], skipped: [], filled: [], summary: "1 case imported, 0 skipped" };
const api = m.wireImportCases({
  dialog, summary, note, filled, skipped, skippedWrap, savedList, savedCount, emptyNote,
  closeButton, openButton, fileInput, storage, fileMessage,
  announce: (line) => announced.push(line), notify: (line, err) => notified.push([line, err]),
  requestImport: async () => reply,
});
let added = api.addSavedCase(cases.alpha);
check(added && added.case_name === "alpha-line.json", "successful add returns the record");
check(api.saved().length === 1 && savedList.children.length === 1, "successful add is listed");
blockWrites = true;
let before = announced.length;
added = api.addSavedCase(cases.beta);
check(added === false, "blocked add reports failure");
check(api.saved().length === 2, "blocked add keeps the case in memory");
check(fileMessage.textContent === m.SAVED_CASES_STORE_FAIL, "blocked add shows clear line: " + fileMessage.textContent);
check(fileMessage.textContent.includes("still in memory and can be saved as a case file"), "plain memory/case-file wording");
check(announced.length === before + 1 && announced.at(-1) === m.SAVED_CASES_STORE_FAIL, "blocked add announces once");
check(notified.at(-1)[0] === m.SAVED_CASES_STORE_FAIL && notified.at(-1)[1] === true, "blocked add error toast");
before = announced.length;
const edited = api.editNote(0, "edited note");
check(edited === false, "blocked note edit reports failure");
check(api.saved()[0].note === "edited note", "blocked note edit stays in memory");
check(fileMessage.textContent === m.SAVED_CASES_STORE_FAIL && announced.length === before + 1, "blocked note edit line");
before = announced.length;
const imported = await api.importText("case_name\nignored");
check(imported && imported.saved.length === 3, "blocked import keeps cases in memory");
check(summary.textContent === m.SAVED_CASES_STORE_FAIL, "blocked import summary is not success: " + summary.textContent);
check(summary.className.includes("fail"), "blocked import summary is marked fail");
check(announced.length === before + 1 && announced.at(-1) === m.SAVED_CASES_STORE_FAIL, "blocked import announced once");
check(notified.at(-1)[0] === m.SAVED_CASES_STORE_FAIL && notified.at(-1)[1] === true, "blocked import error toast");
check(savedList.children.length === 3, "imported case stays in memory list");
check(JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 1, "blocked writes did not persist");
console.log("bug 2 saved case storage checks passed");
"""
    script = script.replace("__IMPORT_JS__", json.dumps(IMPORT_JS.as_uri())).replace(
        "__CASES__", json.dumps(records)
    )
    assert "bug 2 saved case storage checks passed" in _node(script)

    mod = IMPORT_JS.read_text(encoding="utf-8")
    finish = _segment(mod, "function finishSave()", "function finishCancel()")
    assert "const stored = persistSaved();" in finish
    assert "if (!stored) showFileMessage(SAVED_CASES_STORE_FAIL, true);" in finish
    assert "else announceList();" in finish

    app_js = APP_JS.read_text(encoding="utf-8")
    download = _segment(app_js, "async function downloadCase(", "function openSaveDialog()")
    assert "stored = !!importCases.addSavedCase(record);" in download
    assert "if (!stored) return false;" in download
    assert download.index("if (!stored) return false;") < download.index("toast(`Case saved: ${name}`);")
    assert "SAVED_CASES_STORE_FAIL" in download


def test_selfcheck_failure_line_shows_app_version():
    page = client.get("/selfcheck").text
    assert f'data-version="{S.APP_VERSION}"' in page
    assert "__APP_VERSION__" not in page
    version = re.search(r'data-version="([^"]+)"', page).group(1)

    script = r"""
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const list = { children: [], replaceChildren() { this.children = []; }, appendChild(node) { this.children.push(node); } };
const fail = { hidden: true, textContent: "" };
const version = { dataset: { version: "__VERSION__" }, textContent: "PIPEMEMORY" };
globalThis.document = {
  querySelector(sel) {
    return sel === "#sc-results" ? list : sel === "#sc-fail" ? fail : sel === "#sc-version" ? version : null;
  },
  createElement() { return { className: "", dataset: {}, textContent: "" }; },
};
globalThis.fetch = async () => { throw new Error("offline"); };
await import(__SELFCHECK_JS__);
await new Promise((r) => setTimeout(r, 20));
check(fail.hidden === false, "fail line is shown");
check(fail.textContent.includes("app version __VERSION__"), "failure line shows version: " + fail.textContent);
check(version.textContent.includes("__VERSION__"), "version footer shows version: " + version.textContent);
check(list.children.length === 1 && list.children[0].className.includes("fail"), "one fail row");
console.log("bug 3 selfcheck version checks passed");
"""
    script = script.replace("__VERSION__", version).replace("__SELFCHECK_JS__", json.dumps(SELFCHECK_JS.as_uri()))
    assert "bug 3 selfcheck version checks passed" in _node(script)


def test_bad_port_env_prints_clear_line_and_uses_default():
    env = os.environ.copy()
    env["PIPEMEMORY_PORT"] = "not-a-number"
    env["PIPEMEMORY_NO_BROWSER"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "lab_kit" / "run_local.py")],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
    )
    lines = []
    messages = queue.Queue()

    def read():
        try:
            for line in proc.stdout:
                messages.put(line)
        finally:
            messages.put(None)

    threading.Thread(target=read, daemon=True).start()
    saw_startup = False
    deadline = time.time() + 25
    try:
        while time.time() < deadline:
            try:
                line = messages.get(timeout=0.25)
            except queue.Empty:
                if proc.poll() is not None:
                    break
                continue
            if line is None:
                break
            lines.append(line)
            if "Open this address in your browser:" in line:
                saw_startup = True
                break
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    text = "".join(lines)
    assert "PIPEMEMORY_PORT must be a whole number from 1024 to 65535. Using the default port 8000." in text
    assert saw_startup, text
    assert "Traceback" not in text, text
    if "Port 8000 is busy, so this copy uses port " not in text:
        assert "http://127.0.0.1:8000/app" in text, text


def test_real_data_check_writes_real_test_counts_and_js_scope_or_not_run(monkeypatch):
    spec = importlib.util.spec_from_file_location("real_data_check_under_test", ROOT / "scripts" / "real_data_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    calls = []

    def fake_run(cmd, cwd=None, capture_output=True, text=True, timeout=None):
        calls.append(list(cmd))
        if len(cmd) >= 4 and cmd[1:4] == ["-m", "pytest", "-q"]:
            return types.SimpleNamespace(
                returncode=0,
                stdout="..... \n552 passed, 2 xfailed, 1 warning in 12.34s\n",
                stderr="",
            )
        if cmd and cmd[0] == "node" and cmd[1] == "--check":
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")
        raise AssertionError(f"unexpected command: {cmd}")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    py_line = mod.run_test_check(ROOT)
    assert py_line.endswith(" -> 552 passed, 2 xfailed, 1 warning (12.34 s)"), py_line
    assert "-m pytest -q" in py_line
    assert any(cmd[1:] == ["-m", "pytest", "-q"] for cmd in calls if len(cmd) >= 4)

    js_files = sorted((ROOT / "web" / "js").glob("*.js"))
    js_line = mod.run_js_check(ROOT)
    assert js_line.startswith("node --check web/js/*.js -> passed ("), js_line
    assert f"({len(js_files)} files: " in js_line
    for path in js_files:
        assert path.name in js_line, path.name
    assert "app.js" in js_line and "cinema.js" in js_line and "sample_case.js" in js_line
    assert len([cmd for cmd in calls if cmd and cmd[0] == "node"]) == len(js_files)

    def missing(*args, **kwargs):
        raise FileNotFoundError("command not found")

    monkeypatch.setattr(mod.subprocess, "run", missing)
    assert mod.run_test_check(ROOT) == "Not run"
    assert mod.run_js_check(ROOT) == "Not run"

    base = json.loads((ROOT / "results" / "real_data_check.json").read_text(encoding="utf-8"))
    res = copy.deepcopy(base)
    res["test_result"] = py_line
    res["js_check"] = js_line
    md = mod.write_markdown(res)
    assert f"- **Full test result:** {py_line}\n" in md
    assert f"- **JS check:** {js_line}.\n" in md
    res["test_result"] = "Not run"
    res["js_check"] = "Not run"
    md = mod.write_markdown(res)
    assert "- **Full test result:** Not run\n" in md
    assert "- **JS check:** Not run.\n" in md

    source = (ROOT / "scripts" / "real_data_check.py").read_text(encoding="utf-8")
    assert "322 passed" not in source
    assert "app.js and cinema.js" not in source
