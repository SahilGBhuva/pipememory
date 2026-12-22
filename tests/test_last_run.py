"""Last run from this browser: write, bad input kept out, reload, clear and damaged data."""
from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
LAST_JS = ROOT / "web" / "js" / "last_run.js"
METHODS_JS = ROOT / "web" / "js" / "methods_note.js"
WAIT_JS = ROOT / "web" / "js" / "wait_check.js"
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


def test_last_run_written_bad_input_does_not_replace_reload_restores_and_clear_removes():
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
    file_name = "my-lab-results.csv"
    note = client.post("/api/methods-note", json={"state": result, "data_file": file_name}).json()["text"]
    inputs = {
        "units": "ug/L", "material": "HDPE", "inner_radius_cm": 1.028, "wall_cm": 0.308,
        "forecast_day": 63, "forecast_stagnation_hours": 96, "budget": 0,
        "objective": "qoi_var", "threshold": 5, "observations": copy.deepcopy(ROWS),
    }
    options = {
        "flush_log_confirmed": True, "wall_uncertain": False, "adaptive_sigma": True,
        "large_ensemble": False, "flow_uncertain": False, "flow_ramp": False, "slow_path": False,
    }
    payload = {"inputs": inputs, "options": options, "result": result, "note": note, "file": file_name}
    script = """
import fs from "node:fs";
const m = await import("./web/js/last_run.js");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const good = {
  scenario: "custom", inputs: data.inputs, options: data.options, results: data.result,
  data_file: data.file, sample: false, methods_note: data.note,
  raw_file: "SECRET_RAW_UPLOAD_TEXT", file_text: "SECRET_RAW_UPLOAD_TEXT",
};
const rec = m.lastRunRecord(good);
check(!!rec, "a finished run must make a record");
check(Object.keys(rec).sort().join(",") === "data_file,inputs,methods_note,options,results,sample,saved_at,scenario,tool,version", "record keys");
check(rec.tool === "pipememory" && rec.version === 1 && rec.scenario === "custom", "tool and version");
check(rec.data_file === data.file && rec.sample === false, "file name kept, not the file");
check(rec.methods_note === data.note, "methods note stored");
const rawRec = JSON.stringify(rec);
check(!rawRec.includes("SECRET_RAW_UPLOAD_TEXT") && !rawRec.includes("flush_day,stagnation_hours"), "raw upload text must not be stored");
check(!("file_text" in rec) && !("raw_file" in rec), "no raw file fields");
const storage = new MemoryStorage();
check(!!m.writeLastRun(storage, rec), "stored run is written");
const raw = storage.getItem(m.LAST_RUN_KEY);
check(!!raw && raw.includes(data.file) && raw.includes(data.note), "stored run has the file name and note");
const q = data.result.qoi.quantiles;
check(raw.includes(String(q.q05)) && raw.includes(String(q.q95)), "stored run has the result numbers");
const back = m.readLastRun(storage);
check(!!back && back.results.qoi.quantiles.q05 === q.q05 && back.results.qoi.quantiles.q95 === q.q95, "read same numbers");
check(back.results.qoi.p_exceed === data.result.qoi.p_exceed, "read same chance");
check(back.results.plan.length === data.result.plan.length && back.results.histories.length === data.result.histories.length, "read same plan and histories");
check(back.inputs.forecast_day === 63 && back.inputs.observations.length === 4 && back.inputs.observations[1].value === 6.0, "settings kept");
check(back.options.adaptive_sigma === true && back.options.wall_uncertain === false, "options kept");
check(back.methods_note === data.note && back.data_file === data.file, "note and file read back");

// A bad input or invalid record must not replace the stored good run.
const before = storage.getItem(m.LAST_RUN_KEY);
check(m.lastRunRecord({ ...good, results: {} }) === null, "bad result makes no record");
check(m.lastRunRecord({ ...good, inputs: { ...data.inputs, observations: [] } }) === null, "bad inputs make no record");
check(m.lastRunRecord({ ...good, methods_note: "" }) === null, "empty note makes no record");
check(m.writeLastRun(storage, { ...rec, results: {} }) === null, "bad write returns null");
check(m.writeLastRun(storage, { ...rec, tool: "other-app" }) === null, "foreign record cannot write");
check(storage.getItem(m.LAST_RUN_KEY) === before, "bad input must not change the stored good run");

// Reload: a fresh page reads the same stored JSON and gets the same run and the line.
const reloaded = new MemoryStorage();
reloaded.setItem(m.LAST_RUN_KEY, raw);
const again = m.readLastRun(reloaded);
check(!!again, "a reload must read the stored run");
const caseAgain = m.lastRunCase(again);
check(caseAgain.scenario === "custom" && caseAgain.inputs.forecast_day === 63, "reload keeps settings");
check(caseAgain.results.qoi.quantiles.q05 === q.q05 && caseAgain.results.qoi.quantiles.q95 === q.q95, "reload keeps the same numbers");
check(caseAgain.methods_note === data.note && caseAgain.data_file === data.file, "reload keeps note and file name");
const line = m.bannerHtml();
check(line.includes("Showing your last run from this browser."), "line text");
check(line.includes(">CLEAR LAST RUN</button>"), "clear button text");
check(line.includes('id="last-run-clear"') && line.includes('type="button"'), "clear button is a normal button");

// Banner controller: show, Tab-reachable button, clear removes stored run and line only.
const listeners = {};
let html = "";
const btn = { id: "last-run-clear" };
const host = {
  get innerHTML() { return html; },
  set innerHTML(v) { html = String(v); },
  addEventListener(t, fn) { (listeners[t] ||= []).push(fn); },
  querySelector(sel) { return sel === "#last-run-clear" && html.includes("last-run-clear") ? btn : null; },
  async fire(t, e) { for (const fn of listeners[t] || []) await fn(e); },
};
const announced = [];
const bar = m.wireLastRun({ host, clear: () => m.clearLastRun(reloaded), announce: (l) => announced.push(l) });
bar.show();
check(bar.visible() && html.includes("Showing your last run from this browser."), "banner shown after restore");
check(html.includes("CLEAR LAST RUN"), "banner has clear button");
await host.fire("click", { target: { closest: (sel) => (sel === "#last-run-clear" ? btn : null) } });
check(reloaded.getItem(m.LAST_RUN_KEY) === null && !bar.visible() && html === "", "clear removes stored run and line");
check(announced.length === 1 && announced[0] === "Last run cleared from this browser.", "clear announced once");
check(caseAgain.results.qoi.quantiles.q05 === q.q05 && caseAgain.results.plan.length === data.result.plan.length, "clear leaves the result as it is");

// Damaged data, unknown version, wrong tool or missing fields read as null: start clean, no error.
const badStored = [
  "{not json",
  JSON.stringify({ ...again, version: 2 }),
  JSON.stringify({ ...again, version: 999 }),
  JSON.stringify({ ...again, tool: "other-app" }),
  JSON.stringify({ ...again, results: {} }),
  JSON.stringify({ ...again, methods_note: "" }),
  JSON.stringify({ ...again, scenario: "unknown" }),
  JSON.stringify({ ...again, data_file: 42 }),
  "null",
];
for (const bad of badStored) {
  const st = new MemoryStorage();
  st.setItem(m.LAST_RUN_KEY, bad);
  check(m.readLastRun(st) === null, "damaged stored data must read as null: " + bad.slice(0, 40));
}
const throwing = {
  getItem() { throw new Error("denied"); },
  setItem() { throw new Error("denied"); },
  removeItem() { throw new Error("denied"); },
};
check(m.readLastRun(throwing) === null, "blocked read must be silent");
check(m.writeLastRun(throwing, rec) === null, "blocked write must be silent");
check(m.clearLastRun(throwing) === false, "blocked clear must be silent");
check(m.readLastRun(null) === null && m.writeLastRun(null, rec) === null && m.clearLastRun(null) === false, "no storage is silent");
console.log("last run checks passed");
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT,
        input=json.dumps(payload), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "last run checks passed" in proc.stdout


def test_last_run_ui_wiring_is_local_and_restore_announces_once():
    last = LAST_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    methods = METHODS_JS.read_text(encoding="utf-8")
    wait = WAIT_JS.read_text(encoding="utf-8")
    html = HTML.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert not re.search(r"https?://", last)
    assert not re.search(r"(?m)^\s*import\s", last), "no dependency in last_run.js"
    assert 'LAST_RUN_KEY = "pm-last-run"' in last and 'LAST_RUN_TOOL = "pipememory"' in last
    assert 'LAST_RUN_LINE = "Showing your last run from this browser."' in last
    assert 'LAST_RUN_CLEAR_TEXT = "CLEAR LAST RUN"' in last
    assert 'from "./last_run.js"' in js
    assert "wireLastRun(" in js and 'host: $("#last-run-host")' in js
    assert "clear: () => clearLastRun(lastRunStorage())" in js
    assert "saveLastRunIfFinished" in js and "restoreLastRun" in js
    assert "const restoredLast = await restoreLastRun();" in js
    assert "if (!restoredLast) await refresh();" in js
    assert "announce(LAST_RUN_ANNOUNCE)" in js
    assert js.count("announce(LAST_RUN_ANNOUNCE)") == 1, "one restore announcement"
    assert "if (payload.note) return { text: payload.note };" in js, "stored note shown without a new note request"
    assert "quiet: restored" in js and "quiet: RESTORED_RESULTS.has(r)" in js
    assert "note: typeof src.note === \"string\" ? src.note : null" in methods
    assert "src.quiet !== true" in methods and "src.quiet !== true" in wait
    # Only finished runs save: the Custom run error path has no save call.
    err_start = js.index("C.err = e.message; renderCh2();")
    err_block = js[err_start:js.index("return false;", err_start)]
    assert "Not analysed. " in err_block and "saveLastRunIfFinished" not in err_block
    assert "if (P.length) { renderCh2(); announce(P[0]); toast(P[0], true); return false; }" in js
    assert html.index('<div id="last-run-host"></div>') < html.index('<main class="layout">')
    assert ".last-run-bar" in css and "#last-run-host:not(:empty) + main.layout" in css
    assert "#last-run-host { display: none !important; }" in css[css.index("@media print"):]
