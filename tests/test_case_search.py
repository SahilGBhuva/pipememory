"""Saved-case search, notes, export note column, and filtered Run all."""
from __future__ import annotations

import copy
import csv
import io
import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
RUN_JS = ROOT / "web" / "js" / "cases_run.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
client = TestClient(A.app)

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]
OLD_HEADER = [
    "case_name", "pipe_material", "inner_radius_cm", "wall_thickness_cm", "detection_limit", "unit",
    "sample_days_count", "budget", "forecast_day", "sample_wait_hours",
    "fit_q05", "fit_q25", "fit_q50", "fit_q75", "fit_q95",
    "forecast_low", "forecast_high", "status", "saved_at",
]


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


def _save_custom(note="", **overrides):
    body = _body(**overrides)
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
    req = dict(scenario="custom", inputs=inputs, options=options, results=analyzed.json())
    if note:
        req["note"] = note
    saved = client.post("/api/case/save", json=req)
    assert saved.status_code == 200, saved.text
    return saved.json()


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_saved_case_search_edit_note_export_and_filtered_run_all():
    alpha = _save_custom("first sample alpha", inner_radius_cm=1.028, wall_cm=0.308)
    beta = _save_custom("second sample beta", inner_radius_cm=0.603, wall_cm=0.190, forecast_stagnation_hours=120)
    alpha_json = json.loads(alpha["text"])
    beta_json = json.loads(beta["text"])
    assert alpha_json["note"] == "first sample alpha"
    assert beta_json["note"] == "second sample beta"
    assert alpha["saved_case"]["note"] == "first sample alpha"
    assert beta["saved_case"]["note"] == "second sample beta"

    script = f"""
const imp = await import({json.dumps(IMPORT_JS.as_uri())});
const run = await import({json.dumps(RUN_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const store = new Map();
const storage = {{ getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) }};
class El {{
  constructor(tag, attrs = {{}}, doc = null) {{
    this.tag = tag.toLowerCase(); this.attrs = {{ ...attrs }}; this.ownerDocument = doc;
    this.hidden = "hidden" in attrs; this.listeners = {{}}; this.children = []; this.parent = null;
    this.textContent = ""; this.className = ""; this.value = ""; this.files = []; this._open = "open" in attrs;
    this.type = "";
  }}
  get open() {{ return this._open; }}
  set open(v) {{ this._open = !!v; }}
  getAttribute(n) {{ return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }}
  setAttribute(n, v) {{ this.attrs[n] = String(v); if (n === "hidden") this.hidden = true; if (n === "open") this._open = true; }}
  removeAttribute(n) {{ delete this.attrs[n]; if (n === "hidden") this.hidden = false; if (n === "open") this._open = false; }}
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }}
  fire(t, e) {{ for (const fn of this.listeners[t] || []) fn(e); }}
  focus() {{ if (this.ownerDocument) this.ownerDocument.activeElement = this; }}
  appendChild(k) {{ k.parent = this; this.children.push(k); return k; }}
  replaceChildren(...kids) {{ this.children = []; for (const k of kids) this.appendChild(k); }}
  click() {{ this.clicked = (this.clicked || 0) + 1; }}
  async text() {{ return this._text || ""; }}
  querySelector(sel) {{
    const m = /^\\.import-case\\[data-case-index="(\\d+)"\\] \\.([\\w-]+)$/.exec(sel);
    if (!m) return null;
    const card = this.children.find((c) => c.attrs && c.attrs["data-case-index"] === m[1]);
    if (!card) return null;
    return all(card).find((n) => String(n.className).split(/\\s+/).includes(m[2])) || null;
  }}
}}
const doc = {{ activeElement: null, createElement(tag) {{ return new El(tag, {{}}, doc); }} }};
const el = (tag, attrs = {{}}) => new El(tag, attrs, doc);
const all = (node, out = []) => {{ for (const c of node.children) {{ out.push(c); all(c, out); }} return out; }};
const byId = (node, id) => all(node).find((n) => n.attrs.id === id);
const byClass = (node, cls) => all(node).find((n) => String(n.className).split(/\\s+/).includes(cls));
const dialog = el("dialog", {{ id: "cases-import-dlg" }});
dialog.showModal = () => {{ dialog.open = true; }};
dialog.close = () => {{ dialog.open = false; dialog.fire("close", {{}}); }};
const summary = el("p"), note = el("p", {{ hidden: "" }}), filled = el("p", {{ hidden: "" }});
const skipped = el("ul"), skippedWrap = el("div", {{ hidden: "" }});
const savedList = el("ul"), savedCount = el("span"), emptyNote = el("p", {{ hidden: "hidden" }});
const searchInput = el("input"), searchCount = el("p"), clearButton = el("button"), noMatch = el("p", {{ hidden: "hidden" }});
const closeButton = el("button"), openButton = el("button"), fileInput = el("input");
const announced = [], notified = [];
const api = imp.wireImportCases({{
  dialog, summary, note, filled, skipped, skippedWrap, savedList, savedCount, emptyNote,
  searchInput, searchCount, clearButton, noMatch,
  closeButton, openButton, fileInput, storage,
  announce: (line) => announced.push(line), notify: (line, err) => notified.push([line, err]),
  requestImport: async () => ({{ cases: [], skipped: [], filled: [], summary: "0 cases imported, 0 skipped" }}),
}});
const alpha = {json.dumps({**alpha["saved_case"], "case_name": "alpha-line.json", "note": "first sample alpha", "case_text": alpha["text"]})};
const beta = {json.dumps({**beta["saved_case"], "case_name": "beta-line.json", "note": "second sample beta", "case_text": beta["text"]})};
api.addSavedCase(alpha);
api.addSavedCase(beta);
check(savedCount.textContent === "2" && savedList.children.length === 2 && emptyNote.hidden === true, "two saved cases listed");
check(searchCount.textContent === "Showing 2 of 2 cases", "initial count line");
check(noMatch.hidden === true, "no-match note hidden at start");
const card0 = savedList.children[0];
check(card0.children[0].className === "import-case-name" && card0.children[0].textContent === "alpha-line.json", "case name first");
check(card0.children[1].className === "import-case-note" && card0.children[1].textContent === "first sample alpha",
      "note shown under the case name");
check(savedList.children[1].children[1].textContent === "second sample beta", "second note shown");

let before = announced.length;
searchInput.value = "alpha";
searchInput.fire("input", {{}});
check(api.filtered().length === 1 && api.filtered()[0].case_name === "alpha-line.json", "search filters by case name");
check(savedList.children.length === 1 && savedList.children[0].children[0].textContent === "alpha-line.json", "list filters by name");
check(searchCount.textContent === "Showing 1 of 2 cases", "count line after name match");
check(announced.length === before + 1 && announced.at(-1) === "Showing 1 of 2 cases", "one announcement for name search");

before = announced.length;
searchInput.value = "second sample";
searchInput.fire("input", {{}});
check(api.filtered().length === 1 && api.filtered()[0].case_name === "beta-line.json", "search filters by note");
check(savedList.children[0].children[1].textContent === "second sample beta", "note stays visible on filtered card");
check(searchCount.textContent === "Showing 1 of 2 cases", "count line after note match");
check(announced.length === before + 1, "one announcement for note search");

before = announced.length;
searchInput.value = "no-such-case";
searchInput.fire("input", {{}});
check(savedList.children.length === 0, "empty search result renders no cards");
check(noMatch.hidden === false && noMatch.textContent === "No case matches that.", "empty search message shown");
check(searchCount.textContent === "Showing 0 of 2 cases", "count line for no match");
check(announced.length === before + 1 && announced.at(-1) === "No case matches that.", "one announcement for empty result");

before = announced.length;
clearButton.fire("click", {{ preventDefault() {{}} }});
check(searchInput.value === "" && api.query() === "", "Clear empties the search box");
check(savedList.children.length === 2 && noMatch.hidden === true, "Clear shows all cases again");
check(searchCount.textContent === "Showing 2 of 2 cases", "Clear restores the count line");
check(announced.length === before + 1, "one announcement for Clear");

// Edit the second case note from the list.
const betaCard = savedList.children[1];
const editButton = byClass(betaCard, "import-case-edit");
check(editButton && editButton.textContent === "EDIT NOTE", "EDIT NOTE action on each card");
editButton.fire("click", {{ preventDefault() {{}} }});
const editing = byClass(savedList.children[1], "case-note-edit");
check(editing, "edit form opens in the card");
const editInput = byId(editing, "case-note-edit-input");
check(editInput && editInput.value === "second sample beta" && editInput.attrs.maxlength === "120", "edit note field is labelled and capped");
check(all(editing).some((n) => n.tag === "label" && n.textContent === "Note (optional)"), "edit note label");
before = announced.length;
editInput.value = "edited beta note";
byId(editing, "case-note-edit-save").fire("click", {{ preventDefault() {{}} }});
check(announced.length === before + 1, "one announcement after saving a note edit");
const focusedNote = byClass(savedList.children[1], "import-case-note");
check(doc.activeElement === focusedNote && focusedNote.textContent === "edited beta note",
      "saving a note moves focus to the saved note, not the body");
check(focusedNote.attrs.tabindex === "-1", "saved note can receive focus");
const stored = JSON.parse(store.get(imp.SAVED_CASES_KEY));
check(stored.find((c) => c.case_name === "beta-line.json").note === "edited beta note", "edited note stored in pm-saved-cases");
check(byClass(savedList.children[1], "import-case-note").textContent === "edited beta note", "edited note shown in list");

searchInput.value = "edited";
searchInput.fire("input", {{}});
check(api.filtered().length === 1 && api.filtered()[0].case_name === "beta-line.json", "search finds edited note");
check(searchCount.textContent === "Showing 1 of 2 cases", "count after edited note search");

// Run all saved cases: active search uses the filtered list; no search keeps the file picker.
let runRequests = [];
const runDialog = el("dialog"), runSummary = el("p"), runBody = el("tbody");
runDialog.showModal = () => {{ runDialog.open = true; }};
runDialog.close = () => {{ runDialog.open = false; }};
const runOpen = el("button"), runClose = el("button"), runFiles = el("input"), runDownload = el("button");
const runAnnounced = [];
 const runApi = run.wireRunAllCases({{
  dialog: runDialog, summary: runSummary, tbody: runBody, openButton: runOpen, closeButton: runClose,
  fileInput: runFiles, downloadButton: runDownload,
  getFilteredCases: () => (api.query().trim() ? api.runEntries() : null),
  announce: (line) => runAnnounced.push(line), notify: () => {{}},
  requestRun: async (cases, total, filtered) => {{
    runRequests.push({{ cases, total, filtered }});
    return {{ rows: cases.map((c) => ({{ case_name: c.name, day_forecast_range: "Day 57: 1.0–2.0 µg/L",
      test_plan_count: "1", sample_wait_hours: "72", result: "PASS" }})),
      summary: `Ran ${{cases.length}} of ${{total}}. ${{cases.length}} case run, 0 skipped`,
      skipped: 0, csv: "Case name\\n" }};
  }},
  saveCsv: () => {{}},
}});
runOpen.fire("click", {{ preventDefault() {{}} }});
await new Promise((r) => setTimeout(r, 20));
check(!runFiles.clicked, "active search does not open the file picker");
check(runRequests.length === 1 && runRequests[0].filtered === true && runRequests[0].total === 1, "filtered run sends filtered total");
check(runRequests[0].cases.length === 1 && runRequests[0].cases[0].name === "beta-line.json", "filtered run sends only matching case");
check(runSummary.textContent.startsWith("Ran 1 of 1"), "filtered run summary has filtered counts");
check(runBody.children.length === 1, "filtered run table has one row");
api.setQuery("");
runOpen.fire("click", {{ preventDefault() {{}} }});
await new Promise((r) => setTimeout(r, 20));
check(runFiles.clicked === 1, "no search still opens the file picker");
check(runRequests.length === 1, "no search does not run the filtered list");

// Old saved case with no note still loads and shows no note.
api.addSavedCase({{ case_name: "old-line.json", saved_at: "2026-12-20T10:00:02Z", pipe_material: "HDPE" }});
const oldCard = savedList.children[2];
check(oldCard && byClass(oldCard, "import-case-name").textContent === "old-line.json", "old saved case still listed");
check(!all(oldCard).some((n) => String(n.className).split(/\\s+/).includes("import-case-note")), "old saved case shows no note");
const storedNow = JSON.parse(store.get(imp.SAVED_CASES_KEY));
console.log("__RESULT__" + JSON.stringify({{
  alpha: storedNow.find((c) => c.case_name === "alpha-line.json"),
  beta: storedNow.find((c) => c.case_name === "beta-line.json"),
  old: storedNow.find((c) => c.case_name === "old-line.json"),
}}));
"""
    out = _node(script)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    records = json.loads(marker[len("__RESULT__"):])
    assert records["alpha"]["note"] == "first sample alpha"
    assert records["beta"]["note"] == "edited beta note"
    assert records["old"].get("note") in (None, "")

    # Export saved cases: the old 19 columns keep their order and note is the last column.
    export_entries = [
        {"name": records["alpha"]["case_name"], "text": records["alpha"]["case_text"], "note": records["alpha"]["note"]},
        {"name": records["beta"]["case_name"], "text": records["beta"]["case_text"], "note": records["beta"]["note"]},
    ]
    exported = client.post("/api/cases/export", json={"cases": export_entries})
    assert exported.status_code == 200, exported.text
    parsed = list(csv.reader(io.StringIO(exported.text)))
    assert parsed[0] == OLD_HEADER + ["note"]
    assert len(parsed) == 3
    by_name = {row[0]: row for row in parsed[1:]}
    assert by_name["alpha-line.json"][-1] == "first sample alpha"
    assert by_name["beta-line.json"][-1] == "edited beta note"
    assert len(by_name["beta-line.json"]) == 20

    # The saved case file also keeps its own note when no edited note override is sent.
    own_note = client.post("/api/cases/export", json={"cases": [
        {"name": "beta-line.json", "text": records["beta"]["case_text"]},
    ]})
    own_rows = list(csv.DictReader(io.StringIO(own_note.text)))
    assert own_rows[0]["note"] == "second sample beta"
    assert list(own_rows[0].keys()) == OLD_HEADER + ["note"]

    # Run all with a filtered list says Ran n of m with the filtered count; no search stays as before.
    filtered_run = client.post("/api/cases/run-all", json={
        "cases": [{"name": "beta-line.json", "text": records["beta"]["case_text"]}],
        "total": 1, "filtered": True,
    })
    assert filtered_run.status_code == 200, filtered_run.text
    run_data = filtered_run.json()
    assert run_data["summary"].startswith("Ran 1 of 1.")
    assert run_data["total"] == 1 and len(run_data["rows"]) == 1
    assert run_data["rows"][0]["case_name"] == "beta-line.json" and run_data["rows"][0]["result"] == "PASS"

    plain_run = client.post("/api/cases/run-all", json={
        "cases": [
            {"name": "alpha-line.json", "text": records["alpha"]["case_text"]},
            {"name": "beta-line.json", "text": records["beta"]["case_text"]},
        ],
        "total": 2,
    })
    plain_data = plain_run.json()
    assert plain_data["summary"] == "2 cases run, 0 skipped"

    # Old case file without a note opens fine and exports an empty note cell.
    old_case = json.loads(records["alpha"]["case_text"])
    old_case.pop("note", None)
    old_text = json.dumps(old_case)
    opened = client.post("/api/case/open", json={"text": old_text})
    assert opened.status_code == 200, opened.text
    old_export = client.post("/api/cases/export", json={"cases": [{"name": "old-case.json", "text": old_text}]})
    old_row = list(csv.DictReader(io.StringIO(old_export.text)))[0]
    assert old_row["note"] == ""
    assert list(old_row.keys()) == OLD_HEADER + ["note"]

    # Old 19-column CSV still imports; missing note defaults to empty.
    old_csv_rows = []
    for line in parsed[1:]:
        old_csv_rows.append(dict(zip(OLD_HEADER, line[:19])))
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=OLD_HEADER, lineterminator="\n")
    writer.writeheader()
    writer.writerows(old_csv_rows)
    imported_old = client.post("/api/cases/import", json={"text": buf.getvalue(), "existing": []})
    assert imported_old.status_code == 200, imported_old.text
    old_import = imported_old.json()
    assert old_import["summary"] == "2 cases imported, 0 skipped"
    assert all(c["note"] == "" for c in old_import["cases"])
    assert {"column": "note", "default": "(empty)"} in old_import["filled"]

    # Note length is capped at 120 characters.
    base_req = {
        "scenario": old_case["scenario"], "inputs": old_case["inputs"],
        "options": old_case["options"], "results": old_case["results"],
    }
    assert client.post("/api/case/save", json={**base_req, "note": "x" * 120}).status_code == 200
    assert client.post("/api/case/save", json={**base_req, "note": "x" * 121}).status_code == 422


def test_saved_case_search_static_ui_labels_order_and_wiring():
    html = HTML.read_text(encoding="utf-8")
    import_js = IMPORT_JS.read_text(encoding="utf-8")
    run_js = RUN_JS.read_text(encoding="utf-8")
    app_js = APP_JS.read_text(encoding="utf-8")

    assert 'id="case-note-input" name="note" maxlength="120"' in html
    assert '<label for="case-note-input">Note (optional)</label>' in html
    assert '<label for="cases-search">Search saved cases</label>' in html
    assert 'id="cases-search-clear" type="button">Clear</button>' in html
    assert 'id="cases-search-count">Showing 0 of 0 cases</p>' in html
    assert 'id="cases-search-empty" hidden>No case matches that.</p>' in html
    assert html.index('id="cases-search"') < html.index('id="cases-saved-list"')
    assert html.index('id="cases-search-clear"') < html.index('id="cases-saved-list"')
    assert html.index('id="cases-search-count"') < html.index('id="cases-saved-list"')
    assert 'id="cases-import-empty"' in html and 'id="cases-saved-list"' in html

    assert 'searchInput: $("#cases-search")' in app_js
    assert 'clearButton: $("#cases-search-clear")' in app_js
    assert 'noMatch: $("#cases-search-empty")' in app_js
    assert 'getFilteredCases: () => (importCases ? importCases.runEntries() : null)' in app_js
    assert 'filtered ? { cases, total, filtered: true } : { cases, total }' in app_js
    assert 'savedCaseNote(local)' in app_js
    assert 'cleanSavedNote' in app_js and 'addSavedCase(record)' in app_js

    assert 'export const SAVED_SEARCH_EMPTY = "No case matches that.";' in import_js
    assert 'export function filterSavedCases' in import_js
    assert 'export function savedCaseNote' in import_js
    assert 'Note (optional)' in import_js and 'EDIT NOTE' in import_js
    assert 'export function savedCasesCountLine' in import_js
    assert 'getFilteredCases' in run_js and 'runFiltered' in run_js
    assert 'RUN_ALL_URL' in run_js and 'filtered: true' in app_js
    assert "https://" not in import_js and "http://" not in import_js
    assert "https://" not in run_js and "http://" not in run_js
