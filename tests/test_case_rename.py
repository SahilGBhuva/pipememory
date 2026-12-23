"""Rename a saved case in All cases: rules, undo, order, export and report pack."""
from __future__ import annotations

import copy
import csv
import io
import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
ALL_JS = ROOT / "web" / "js" / "cases_all.js"
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
DOC = ROOT / "docs" / "Using PipeMemory.md"
client = TestClient(A.app)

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


def _save_custom(observations, note=""):
    body = dict(
        observations=copy.deepcopy(observations), budget=0, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=57, forecast_stagnation_hours=72, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=False, large_ensemble=False,
        flow_uncertain=False, flow_ramp=False, slow_path=False,
    )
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
    saved = client.post("/api/case/save", json=dict(scenario="custom", inputs=inputs, options=options,
                                                    results=analyzed.json(), note=note))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _records():
    saved = _save_custom(ROWS, note="alpha note")
    base = dict(saved["saved_case"])
    text = saved["text"]
    out = []
    for name, saved_at, note in (
        ("alpha-line.json", "2026-12-23T11:30:00Z", "alpha note"),
        ("beta-line.json", "2026-12-22T08:00:00Z", "beta note"),
        ("gamma-line.json", "2026-12-21T08:00:00Z", "gamma note"),
    ):
        record = {**base, "case_name": name, "saved_at": saved_at, "note": note, "case_text": text}
        out.append(record)
    return out


def _report_html(case_text):
    opened = client.post("/api/case/open", json={"text": case_text})
    assert opened.status_code == 200, opened.text
    c = opened.json()
    payload = {
        "state": c["results"], "data_file": None, "sample": False,
        "case_build": c.get("saved_build") or None, "case_note": c.get("build_note") or None,
    }
    res = client.post("/api/report-file", json=payload)
    assert res.status_code == 200, res.text
    return res.text


def _export_csv(records):
    entries = [{"name": c["case_name"], "text": c["case_text"], "saved_at": c.get("saved_at"),
                "note": c.get("note")} for c in records]
    res = client.post("/api/cases/export", json={"cases": entries})
    assert res.status_code == 200, res.text
    return res.text


def test_all_cases_rename_rules_undo_order_export_and_report_pack():
    records = _records()
    report = _report_html(records[0]["case_text"])
    probe = "Forecast and next test for benzene"
    assert probe in report
    payload = {
        "records": records,
        "keys": ["case_name", "date_saved", "rows", "detection_limit", "wait_check", "data_check"],
        "labels": ["Case name", "Date saved", "Rows", "Detection limit", "Wait check", "Data check"],
        "reportHtml": report,
        "probe": probe,
    }
    script = r"""
const m = await import(__ALL_JS__);
const payload = __PAYLOAD__;
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const timers = [];
globalThis.setTimeout = (fn, ms) => {
  const timer = { fn, ms, cleared: false, unref() {} };
  timers.push(timer);
  return timer;
};
globalThis.clearTimeout = (timer) => { if (timer) timer.cleared = true; };
class El {
  constructor(tag, attrs = {}, doc = null, text = "") {
    this.tag = tag.toLowerCase();
    this.tagName = tag.toUpperCase();
    this.attrs = { ...attrs };
    this.ownerDocument = doc;
    this.listeners = {};
    this.children = [];
    this.parent = null;
    this.parentNode = null;
    this._text = text;
    this.className = attrs.class || "";
    this.hidden = "hidden" in attrs;
    this.disabled = "disabled" in attrs;
    this.open = "open" in attrs;
    this.checked = "checked" in attrs;
    this.indeterminate = false;
    this.value = attrs.value ?? "";
    this.type = attrs.type || "";
  }
  get textContent() { return this._text + this.children.map((k) => k.textContent).join(""); }
  set textContent(v) { this.children = []; this._text = String(v); }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  removeAttribute(n) { delete this.attrs[n]; }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  fire(t, e) {
    let result;
    for (const fn of this.listeners[t] || []) {
      const out = fn(e);
      if (out !== undefined) result = out;
    }
    return result;
  }
  focus() { if (this.ownerDocument) this.ownerDocument.activeElement = this; }
  select() { this.selected = true; }
  appendChild(k) { k.parent = this; k.parentNode = this; this.children.push(k); return k; }
  replaceChildren(...kids) { this.children = []; for (const k of kids) this.appendChild(k); }
  showModal() { this.open = true; }
  close() { if (this.open) { this.open = false; this.fire("close", {}); } }
}
const doc = { activeElement: null, createElement(tag) { return new El(tag, {}, doc); } };
const el = (tag, attrs = {}, text = "") => new El(tag, attrs, doc, text);
const walk = (node, out = []) => { for (const c of node.children) { out.push(c); walk(c, out); } return out; };
const byClass = (node, cls) => walk(node).find((n) => String(n.className).split(/\s+/).includes(cls));
const click = (node) => node.fire("click", { preventDefault() {}, stopPropagation() {} });
const dialog = el("dialog", { id: "all-cases-dlg" });
const tbody = el("tbody");
const emptyNote = el("p", { id: "all-cases-empty", hidden: "" });
const exportButton = el("button", { id: "all-cases-export", disabled: "" });
const openButton = el("button", { id: "btn-all-cases" });
const closeButton = el("button", { id: "all-cases-close" });
const selectAll = el("input", { type: "checkbox", id: "all-cases-select-all", disabled: "" });
const packButton = el("button", { id: "all-cases-pack", disabled: "" });
const filterInput = el("input", { id: "all-cases-filter-name", type: "text", value: "" });
const onlyNeed = el("input", { id: "all-cases-filter-need", type: "checkbox" });
const countLine = el("p", { id: "all-cases-count" });
const renameLine = el("div", { id: "all-cases-rename-line", class: "case-delete-line all-cases-rename-line", hidden: "" });
const renameMsg = el("span", { class: "case-delete-msg" }, "Case renamed.");
const renameUndoButton = el("button", { type: "button", class: "btn all-cases-rename-undo", id: "all-cases-rename-undo" }, "UNDO");
renameLine.appendChild(renameMsg);
renameLine.appendChild(renameUndoButton);
const sortButtons = payload.keys.map((key, i) => el("button", { type: "button", class: "all-cases-sort", "data-sort": key }, payload.labels[i]));
const records = payload.records.map((r) => ({ ...r }));
const opened = [], announced = [], notified = [], savedCsv = [], savedHtml = [], built = [];
let nextId = 0;
const renameCase = (index, newName) => {
  const rec = records[index];
  if (!rec) return { ok: false, error: "The case could not be renamed." };
  const clean = m.cleanCaseName(newName);
  if (!clean) return { ok: false, error: "A case needs a name." };
  if (clean.length > 240) return { ok: false, error: "A case name can have at most 240 characters." };
  if (records.some((r, i) => i !== index && m.cleanCaseName(r.case_name) === clean)) {
    return { ok: false, error: "That name is already used." };
  }
  records[index] = { ...rec, case_name: clean };
  return { ok: true, record: records[index] };
};
const api = m.wireAllCases({
  dialog, tbody, emptyNote, exportButton, openButton, closeButton,
  selectAll, packButton, filterInput, onlyNeed, countLine, sortButtons,
  renameLine, renameUndoButton,
  getCases: () => records.slice(),
  onOpen: (record, index) => { opened.push({ record, index }); },
  buildCaseReport: async (record) => { built.push(record); return payload.reportHtml; },
  saveHtml: (html, filename) => { savedHtml.push({ html, filename }); },
  saveCsv: (csv, filename) => { savedCsv.push({ csv, filename }); },
  getPackBlockReason: () => "",
  renameCase,
  announce: (line) => announced.push(line),
  notify: (line, err) => notified.push([line, err]),
  today: () => "2026-12-23",
});
const dataRows = () => tbody.children.filter((n) => String(n.className).split(/\s+/).includes("all-cases-row"));
const rowName = (tr) => byClass(tr, "all-cases-open").textContent;
const rowNames = () => dataRows().map(rowName);
const rowFor = (name) => dataRows().find((tr) => rowName(tr) === name);
const renameRow = () => tbody.children.find((n) => String(n.className).split(/\s+/).includes("all-cases-rename-row"));
const pickOf = (tr) => byClass(tr, "all-cases-check");
const openRename = (name) => {
  click(byClass(rowFor(name), "all-cases-rename"));
  return renameRow();
};
const editInput = (editRow) => byClass(editRow, "all-cases-rename-input");
const errorOf = (editRow) => byClass(editRow, "all-cases-rename-error");
const origAlpha = JSON.stringify(records[0]);

// Pure rules match the saved-case name rules.
const rowsInfo = m.allCasesRows(records);
check(m.cleanCaseName("  One\u0001  ") === "One", "control characters removed and spaces trimmed");
check(m.allCasesRenameError("   ", rowsInfo, 0) === "A case needs a name.", "blank helper error");
check(m.allCasesRenameError(" beta-line.json ", rowsInfo, 0) === "That name is already used.", "used helper error");
check(m.allCasesRenameError(" alpha-line.json ", rowsInfo, 0) === "", "same name allowed for itself");
check(m.allCasesRenameError("x".repeat(241), rowsInfo, 0) === "A case name can have at most 240 characters.", "long name refused");

openButton.fire("click", { preventDefault() {} });
check(dialog.open === true && dataRows().length === 3, "All cases opens with three rows");
check(rowNames().join(",") === "alpha-line.json,beta-line.json,gamma-line.json", "newest first order");
const initialCsv = api.csv();
for (const tr of dataRows()) {
  check(tr.children.length === 6, "six cells per row");
  const btn = byClass(tr, "all-cases-rename");
  check(btn && btn.type === "button" && btn.textContent === "RENAME", "RENAME button on each row");
  check(btn.getAttribute("aria-label") === "Rename case " + rowName(tr), "RENAME screen reader name");
  check(btn.getAttribute("title") === "Rename case " + rowName(tr), "RENAME hover title");
}

// Open the field: filled with the current name, SAVE NAME and CANCEL, focus on the field.
let editRow = openRename("alpha-line.json");
let input = editInput(editRow);
const label = byClass(editRow, "all-cases-rename-label");
const saveBtn = byClass(editRow, "all-cases-rename-save");
const cancelBtn = byClass(editRow, "all-cases-rename-cancel");
let errorLine = errorOf(editRow);
check(editRow && dataRows().length === 3, "one rename row added");
check(tbody.children.indexOf(rowFor("alpha-line.json")) + 1 === tbody.children.indexOf(editRow), "rename row sits under its row");
check(editRow.children[0].getAttribute("colspan") === "6", "rename row spans all columns");
check(input.value === "alpha-line.json", "field filled with current name");
check(label.textContent === "New case name" && label.getAttribute("for") === input.getAttribute("id"), "field has a label");
check(input.getAttribute("maxlength") === "240", "field length cap");
check(saveBtn.textContent === "SAVE NAME" && saveBtn.type === "button", "SAVE NAME button");
check(cancelBtn.textContent === "CANCEL" && cancelBtn.type === "button", "CANCEL button");
check(doc.activeElement === input, "focus moves to rename field");
check(errorLine.hidden === true, "no error shown at open");

// Escape cancels and returns focus to RENAME, changing nothing.
let annCount = announced.length;
input.fire("keydown", { key: "Escape", preventDefault() {}, stopPropagation() {} });
check(!renameRow() && rowNames().join(",") === "alpha-line.json,beta-line.json,gamma-line.json", "Escape cancels");
check(JSON.stringify(records[0]) === origAlpha, "Escape keeps saved case");
check(doc.activeElement === byClass(rowFor("alpha-line.json"), "all-cases-rename"), "Escape returns focus to RENAME");
check(announced.length === annCount, "Escape adds no announcement");

// CANCEL button also cancels without saving.
editRow = openRename("alpha-line.json");
click(byClass(editRow, "all-cases-rename-cancel"));
check(!renameRow() && JSON.stringify(records[0]) === origAlpha, "CANCEL keeps saved case");
check(doc.activeElement === byClass(rowFor("alpha-line.json"), "all-cases-rename"), "CANCEL returns focus to RENAME");

// Blank name refused with the exact line; Enter keeps the field open.
editRow = openRename("alpha-line.json");
input = editInput(editRow);
errorLine = errorOf(editRow);
input.value = "   ";
input.fire("keydown", { key: "Enter", preventDefault() {} });
check(renameRow() && errorLine.textContent === "A case needs a name." && errorLine.hidden === false, "blank name refused");
check(input.getAttribute("aria-invalid") === "true", "blank name marks field invalid");
check(JSON.stringify(records[0]) === origAlpha, "blank rename changes nothing");
check(announced.at(-1) === "A case needs a name.", "blank name announced");
check(doc.activeElement === input, "focus stays on field after refusal");

// A name used by another saved case is refused with the exact line.
input.value = "  beta-line.json  ";
click(byClass(editRow, "all-cases-rename-save"));
check(renameRow() && errorLine.textContent === "That name is already used." && errorLine.hidden === false, "used name refused");
check(JSON.stringify(records[0]) === origAlpha, "used-name rename changes nothing");
check(announced.at(-1) === "That name is already used.", "used name announced");

// Enter saves, trims spaces, changes only the name, announces and shows UNDO.
input.value = "  Zed alpha  ";
input.fire("keydown", { key: "Enter", preventDefault() {} });
check(!renameRow(), "Enter saves and closes field");
check(records[0].case_name === "Zed alpha", "spaces trimmed on save");
check(rowNames().join(",") === "Zed alpha,beta-line.json,gamma-line.json", "renamed row stays where it was");
check(JSON.stringify(records[0]) === JSON.stringify({ ...JSON.parse(origAlpha), case_name: "Zed alpha" }), "only the name changed");
check(announced.at(-1) === "Case renamed.", "Case renamed. announced");
check(renameLine.hidden === false && renameMsg.textContent === "Case renamed.", "Case renamed. line shown");
check(renameUndoButton.textContent === "UNDO" && renameUndoButton.type === "button", "UNDO button shown");
check(api.renameUndoAvailable() === true, "undo available after rename");
check(doc.activeElement === byClass(rowFor("Zed alpha"), "all-cases-rename"), "focus returns to renamed row RENAME");
check(timers.some((t) => t.ms === 10000 && !t.cleared), "undo timer set for 10 s");

// UNDO brings the old name back and the exact saved record, for 10 s.
click(renameUndoButton);
check(records[0].case_name === "alpha-line.json", "UNDO restores old name");
check(JSON.stringify(records[0]) === origAlpha, "UNDO restores exact record including saved result");
check(rowNames().join(",") === "alpha-line.json,beta-line.json,gamma-line.json", "row name back in place");
check(renameLine.hidden === true && api.renameUndoAvailable() === false, "undo line hidden after undo");
check(doc.activeElement === byClass(rowFor("alpha-line.json"), "all-cases-rename"), "focus returns to RENAME after undo");
check(announced.at(-1) === "Case restored.", "undo announced");

// A rename keeps the sort and filter, and the row stays until the list is sorted again.
click(sortButtons[0]);
check(api.sortState().key === "case_name" && api.sortState().dir === "asc", "sorted by name A to Z");
check(rowNames().join(",") === "alpha-line.json,beta-line.json,gamma-line.json", "A to Z order before rename");
filterInput.value = "a";
filterInput.fire("input", { target: filterInput });
check(rowNames().length === 3, "filter keeps all three names");
editRow = openRename("alpha-line.json");
input = editInput(editRow);
input.value = "Aardvark";
click(byClass(editRow, "all-cases-rename-save"));
check(rowNames().join(",") === "Aardvark,beta-line.json,gamma-line.json", "renamed row stays in place under sort");
check(api.sortState().key === "case_name" && api.sortState().dir === "asc", "sort kept after rename");
check(filterInput.value === "a", "filter kept after rename");
click(sortButtons[0]);
check(rowNames().join(",") === "gamma-line.json,beta-line.json,Aardvark", "next sort uses the new name");
filterInput.value = "Aardvark";
filterInput.fire("input", { target: filterInput });
check(rowNames().join(",") === "Aardvark", "filter finds the new name");
editRow = openRename("Aardvark");
input = editInput(editRow);
input.value = "Zeta";
input.fire("keydown", { key: "Enter", preventDefault() {} });
check(rowNames().join(",") === "Zeta", "renamed row stays visible until sorted again");
check(filterInput.value === "Aardvark" && api.sortState().dir === "desc", "filter and sort state kept");
click(sortButtons[0]);
check(dataRows().length === 0 && emptyNote.textContent === "No case matches that.", "next sort reapplies the filter");
api.close();
openButton.fire("click", { preventDefault() {} });
check(api.sortState().key === null && filterInput.value === "", "reopening resets view");
editRow = openRename("Zeta");
input = editInput(editRow);
input.value = "alpha-line.json";
click(byClass(editRow, "all-cases-rename-save"));
check(records[0].case_name === "alpha-line.json" && rowNames()[0] === "alpha-line.json", "case restored for export check");

// Tick the renamed case, rename with surrounding spaces, then export CSV and report pack.
const alphaBefore = JSON.stringify(records[0]);
const alphaRow = rowFor("alpha-line.json");
const pick = pickOf(alphaRow);
pick.checked = true;
pick.fire("change", { target: pick });
check(packButton.textContent === "SAVE REPORT PACK (1)", "one case ticked");
const indexBefore = dataRows().indexOf(alphaRow);
editRow = openRename("alpha-line.json");
input = editInput(editRow);
input.value = "  Renamed alpha  ";
click(byClass(editRow, "all-cases-rename-save"));
check(records[0].case_name === "Renamed alpha", "final rename trimmed");
check(dataRows().indexOf(rowFor("Renamed alpha")) === indexBefore, "final rename stays in place");
check(pickOf(rowFor("Renamed alpha")).checked === true, "tick stays ticked after rename");
check(packButton.textContent === "SAVE REPORT PACK (1)", "pack count stays ticked after rename");
check(renameLine.hidden === false && api.renameUndoAvailable() === true, "undo line shown after final rename");
click(exportButton);
check(savedCsv.length === 1, "EXPORT ALL CASES saves one CSV");
const csvText = savedCsv[0].csv;
check(csvText.split("\n")[1].startsWith("Renamed alpha,"), "CSV starts with new name");
await packButton.fire("click", { preventDefault() {}, stopPropagation() {} });
check(savedHtml.length === 1, "SAVE REPORT PACK saves one file");
const pack = savedHtml[0].html;
check(pack.includes("<td>Renamed alpha</td>"), "pack cover shows new name");
check(pack.includes('<h2 class="pack-case-name">Renamed alpha</h2>'), "pack case page heading shows new name");
check(!pack.includes("alpha-line.json"), "pack has no old name");
check(pack.includes(payload.probe), "pack contains the unchanged saved report");
const builtRecord = built.at(-1);
const before = JSON.parse(alphaBefore);
check(builtRecord.case_name === "Renamed alpha", "report pack built from renamed record");
check(builtRecord.case_text === before.case_text && builtRecord.note === before.note
  && builtRecord.saved_at === before.saved_at, "report pack keeps saved result, note and date");

// The undo line goes away after the 10 s timer fires, keeping the new name.
const activeTimer = timers.filter((t) => !t.cleared && t.ms === 10000).at(-1);
check(activeTimer != null && activeTimer.ms === 10000, "active undo timer is 10 s");
activeTimer.fn();
check(renameLine.hidden === true && api.renameUndoAvailable() === false, "undo line hides at 10 s");
check(records[0].case_name === "Renamed alpha", "new name kept after undo expires");
console.log("__RESULT__" + JSON.stringify({ initialCsv, csv: csvText, pack, before, after: records[0], announced }));
"""
    script = script.replace("__ALL_JS__", json.dumps(ALL_JS.as_uri())).replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
    out = _node(script)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    res = json.loads(marker[len("__RESULT__"):])

    # Rename changes only the name; data, note, saved result and date stay identical.
    assert res["before"]["case_name"] == "alpha-line.json"
    assert res["after"]["case_name"] == "Renamed alpha"
    before_rest = {k: v for k, v in res["before"].items() if k != "case_name"}
    after_rest = {k: v for k, v in res["after"].items() if k != "case_name"}
    assert after_rest == before_rest
    original = records[0]
    assert res["after"]["case_text"] == original["case_text"]
    assert res["after"]["note"] == original["note"]
    assert res["after"]["saved_at"] == original["saved_at"]
    assert json.loads(res["after"]["case_text"])["results"] == json.loads(original["case_text"])["results"]

    # Exported CSV shows the new name in the same row; every other cell matches the baseline.
    base_rows = list(csv.reader(io.StringIO(res["initialCsv"])))
    new_rows = list(csv.reader(io.StringIO(res["csv"])))
    assert new_rows[0] == ["Case name", "Date saved", "Rows", "Detection limit", "Wait check", "Data check", "Note"]
    assert new_rows[0] == base_rows[0]
    assert [r[0] for r in base_rows[1:]] == ["alpha-line.json", "beta-line.json", "gamma-line.json"]
    assert [r[0] for r in new_rows[1:]] == ["Renamed alpha", "beta-line.json", "gamma-line.json"]
    for base_row, new_row in zip(base_rows[1:], new_rows[1:]):
        assert new_row[1:] == base_row[1:]
    assert new_rows[1][-1] == "alpha note"

    # Report pack cover, heading and saved report body: new name, unchanged report.
    pack = res["pack"]
    assert '<td>Renamed alpha</td>' in pack
    assert '<h2 class="pack-case-name">Renamed alpha</h2>' in pack
    assert "alpha-line.json" not in pack
    assert probe in pack
    assert pack.count('<section class="pack-case"') == 1
    assert "Case renamed." in res["announced"]


def test_saved_case_store_rename_updates_storage_and_keeps_other_fields():
    records = _records()[:2]
    payload = {"records": records}
    script = r"""
const m = await import(__IMPORT_URL__);
const payload = __PAYLOAD__;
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
    this.listeners = {}; this.children = []; this.parent = null; this._text = "";
    this.className = attrs.class || ""; this.hidden = "hidden" in attrs;
    this.disabled = "disabled" in attrs; this.open = "open" in attrs; this.value = "";
  }
  get textContent() { return this._text + this.children.map((k) => k.textContent).join(""); }
  set textContent(v) { this.children = []; this._text = String(v); }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  removeAttribute(n) { delete this.attrs[n]; }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  fire(t, e) { for (const fn of this.listeners[t] || []) fn(e); }
  focus() { if (this.ownerDocument) this.ownerDocument.activeElement = this; }
  appendChild(k) { k.parent = this; this.children.push(k); return k; }
  replaceChildren(...kids) { this.children = []; for (const k of kids) this.appendChild(k); }
  showModal() { this.open = true; }
  close() { if (this.open) { this.open = false; this.fire("close", {}); } }
}
const doc = { activeElement: null, createElement(tag) { return new El(tag, {}, doc); } };
const el = (tag, attrs = {}) => new El(tag, attrs, doc);
const dialog = el("dialog", { id: "cases-import-dlg" });
const savedList = el("ul", { id: "cases-saved-list" });
const api = m.wireImportCases({
  dialog, summary: el("p"), note: el("p", { hidden: "" }), filled: el("p", { hidden: "" }),
  skipped: el("ul"), skippedWrap: el("div", { hidden: "" }), savedList,
  savedCount: el("span"), emptyNote: el("p", { hidden: "" }), searchInput: el("input"),
  searchCount: el("p"), clearButton: el("button"), noMatch: el("p", { hidden: "" }),
  closeButton: el("button"), openButton: el("button"), fileInput: el("input"), storage,
  announce: () => {}, notify: () => {},
  requestImport: async () => ({ cases: [], skipped: [], filled: [], summary: "0 cases imported, 0 skipped" }),
});
const alpha = payload.records[0];
const beta = payload.records[1];
const before = JSON.stringify({ alpha, beta });
api.addSavedCase(alpha);
api.addSavedCase(beta);

let res = api.renameCase(0, "   ");
check(res.ok === false && res.error === "A case needs a name.", "store refuses blank");
res = api.renameCase(0, "  beta-line.json  ");
check(res.ok === false && res.error === "That name is already used.", "store refuses used name");
check(JSON.stringify(api.saved()) === JSON.stringify([alpha, beta]), "refused rename changes nothing");
res = api.renameCase(0, "  Alpha renamed  ");
check(res.ok === true && res.record.case_name === "Alpha renamed", "store trims and saves");
check(api.saved()[0].case_name === "Alpha renamed", "in-memory list updated");
const afterRest = { ...api.saved()[0] };
delete afterRest.case_name;
const beforeRest = { ...alpha };
delete beforeRest.case_name;
check(Object.keys(afterRest).length === Object.keys(beforeRest).length
  && Object.keys(afterRest).every((k) => JSON.stringify(afterRest[k]) === JSON.stringify(beforeRest[k])),
  "store keeps case text, note, date and saved result");
const stored = JSON.parse(store.get(m.SAVED_CASES_KEY));
check(stored[0].case_name === "Alpha renamed" && stored[1].case_name === "beta-line.json", "storage has new name in place");
check(stored[0].case_text === alpha.case_text && stored[0].note === alpha.note, "storage keeps other fields");
check(savedList.children[0].children[0].textContent === "Alpha renamed", "saved list card shows new name");

blockWrites = true;
const blockedBefore = store.get(m.SAVED_CASES_KEY);
const blockedList = JSON.stringify(api.saved());
res = api.renameCase(0, "Blocked rename");
check(res.ok === false && res.error === "The case could not be renamed.", "blocked storage refuses rename");
check(store.get(m.SAVED_CASES_KEY) === blockedBefore, "blocked storage writes nothing");
check(JSON.stringify(api.saved()) === blockedList, "blocked storage keeps list");
check(JSON.stringify(JSON.parse(before).alpha).length > 0, "baseline present");
console.log("__RESULT__" + JSON.stringify({ saved: api.saved() }));
"""
    script = script.replace("__IMPORT_URL__", json.dumps(IMPORT_JS.as_uri())).replace("__PAYLOAD__", json.dumps(payload))
    out = _node(script)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    res = json.loads(marker[len("__RESULT__"):])
    assert res["saved"][0]["case_name"] == "Alpha renamed"
    assert {k: v for k, v in res["saved"][0].items() if k != "case_name"} == {
        k: v for k, v in records[0].items() if k != "case_name"
    }


def test_rename_markup_docs_changelog_and_wiring():
    html = HTML.read_text(encoding="utf-8")
    mod = ALL_JS.read_text(encoding="utf-8")
    import_mod = IMPORT_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    changelog = CHANGELOG.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    doc = DOC.read_text(encoding="utf-8")

    assert 'class="case-delete-line all-cases-rename-line" id="all-cases-rename-line" hidden' in html
    assert '<span class="case-delete-msg">Case renamed.</span>' in html
    assert 'id="all-cases-rename-undo" type="button" aria-label="UNDO">UNDO</button>' in html
    assert html.index('id="all-cases-count"') < html.index('id="all-cases-rename-line"') < html.index('id="all-cases-empty"')
    help_html = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S).group(0)
    assert "RENAME" in help_html and "SAVE NAME" in help_html and "CANCEL" in help_html
    assert "Case renamed." in help_html and "UNDO" in help_html
    assert "A case needs a name." in help_html and "That name is already used." in help_html

    for needle in (
        'export const ALL_CASES_RENAME_TEXT = "RENAME"',
        'export const ALL_CASES_RENAME_SAVE_TEXT = "SAVE NAME"',
        'export const ALL_CASES_RENAME_CANCEL_TEXT = "CANCEL"',
        'export const ALL_CASES_RENAMED_LINE = "Case renamed."',
        'export const ALL_CASES_RENAME_BLANK = "A case needs a name."',
        'export const ALL_CASES_RENAME_USED = "That name is already used."',
        'export const ALL_CASES_RENAME_UNDO_MS = 10000',
        'export const ALL_CASES_UNDO_TEXT = "UNDO"',
        "export function cleanCaseName", "export function allCasesRenameError",
        'renameButton.textContent = ALL_CASES_RENAME_TEXT',
        'renameButton.className = "all-cases-rename"',
        'renameButton.addEventListener("click"',
        "buildRenameRow", "startRenameUndo", "undoRename",
        'input.addEventListener("keydown"',
        'event.key === "Enter"', 'event.key === "Escape"',
        "showRenameLine(!!renameUndo)",
    ):
        assert needle in mod, needle
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert not re.search(r"https?://", mod)
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon"):
        assert banned not in mod, banned

    assert 'renameCase: renameSavedCase' in import_mod
    assert 'CASE_RENAME_FAIL = "The case could not be renamed."' in import_mod
    assert 'CASE_NAME_MAX = 240' in import_mod
    for needle in (
        'renameLine: $("#all-cases-rename-line")', 'renameUndoButton: $("#all-cases-rename-undo")',
        "renameCase: (index, newName)", "importCases.renameCase(index, newName)",
        'return { ok: true, record: next[index] }',
    ):
        assert needle in js, needle

    for needle in (
        ".all-cases-rename", ".all-cases-rename:focus", ".all-cases-rename-form",
        ".all-cases-rename-label", ".all-cases-rename-input", ".all-cases-rename-input:focus",
        '.all-cases-rename-input[aria-invalid="true"]', ".all-cases-rename-error",
        "td.all-cases-rename-cell", ".all-cases-rename-line", "flex-wrap: wrap",
        "max-width: 100%", "overflow-wrap: anywhere", "calc(100vw - 20px)",
        "var(--display-text-scale, 1)", "@media print", "#all-cases-dlg",
    ):
        assert needle in css, needle
    assert ".case-delete-undo" not in css

    for text, label in ((readme, "README"), (doc, "Using PipeMemory"), (html, "Help")):
        assert "RENAME" in text, label
        assert "SAVE NAME" in text and "CANCEL" in text, label
        assert "Case renamed." in text and "UNDO" in text, label
        assert "A case needs a name." in text and "That name is already used." in text, label

    section = changelog[changelog.index("## Version 0.2"):]
    next_heading = section.find("\n## ", 1)
    section = section if next_heading < 0 else section[:next_heading]
    for needle in ("RENAME", "SAVE NAME", "CANCEL", "A case needs a name.",
                   "That name is already used.", "Case renamed.", "UNDO", "10 s",
                   "exported CSV", "report pack", "saved result"):
        assert needle in section, needle
    assert "no new dependency and no outside request" in section
