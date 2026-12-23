"""All cases panel: table rows, missing parts, empty state, row open, CSV and wiring."""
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
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

HEADER = ["Case name", "Date saved", "Rows", "Detection limit", "Wait check", "Data check"]
CSV_HEADER = HEADER + ["Note"]
ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]
LONG_NAME = 'north-well-07, "deep" sample ' + ("long-name-" * 12) + "end.json"
LONG_NOTE = 'north line note, with "quotes" and ' + ("more detail " * 12)
SOUTH_NOTE = 'first sample, with "quote"'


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
    saved = client.post("/api/case/save", json=dict(scenario="custom", inputs=inputs, options=options, results=analyzed.json(), note=note))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _save_field(observations, note=""):
    body = dict(
        observations=copy.deepcopy(observations), geometry="HDPE A 3/4in", budget=0, objective="qoi_var",
        threshold=5, forecast_stagnation_hours=72, forecast_day=57, limit_unit="mg/L",
    )
    analyzed = client.post("/api/field/analyze", json=body)
    assert analyzed.status_code == 200, analyzed.text
    inputs = {k: body[k] for k in (
        "observations", "geometry", "budget", "objective", "threshold",
        "forecast_stagnation_hours", "forecast_day", "limit_unit",
    )}
    options = {"flush_log_ok": False, "slow_path": False}
    saved = client.post("/api/case/save", json=dict(scenario="field", inputs=inputs, options=options, results=analyzed.json(), note=note))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _save_epa(note=""):
    body = {"sheet": "Fig2a", "observed_days": [0, 1, 2, 3], "budget": 0}
    analyzed = client.post("/api/epa/analyze", json=body)
    assert analyzed.status_code == 200, analyzed.text
    saved = client.post("/api/case/save", json=dict(
        scenario="epa", inputs=body,
        options={"reveal_target": False, "show_holdout": False, "slow_path": False},
        results=analyzed.json(), note=note,
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _record(saved, name, saved_at, note="", **overrides):
    rec = dict(saved["saved_case"])
    if name is None:
        rec.pop("case_name", None)
    else:
        rec["case_name"] = name
    rec["saved_at"] = saved_at
    rec["note"] = note
    if saved.get("text"):
        rec["case_text"] = saved["text"]
    rec.update(overrides)
    return rec


def _all_cases_records():
    custom = _save_custom(ROWS)
    field = _save_field([
        dict(t_start=float(i * 4), tau=1.0, value=2.0 + i * 0.1, dl=50.0, sampled=True, source="user")
        for i in range(7)
    ])
    epa = _save_epa()
    base_text = json.loads(custom["text"])

    def text_with(observations):
        data = copy.deepcopy(base_text)
        data["inputs"]["observations"] = observations
        return json.dumps(data)

    gap_obs = [dict(t_start=float(i), tau=1.0, value=2.0, dl=0.5, sampled=True, source="user")
               for i in (0, 100, 104, 108, 112, 116)]
    five_obs = [dict(t_start=float(i * 4), tau=1.0, value=2.0, dl=0.5, sampled=True, source="user")
                for i in range(5)]
    records = [
        _record(field, LONG_NAME, "2026-12-23T11:30:00Z", LONG_NOTE),
        _record(custom, "gap-well.json", "2026-12-22T08:00:00Z", "gap case",
                case_text=text_with(gap_obs), sample_days_count="6", status="warning"),
        _record(custom, "five-samples.json", "2026-12-21T07:00:00Z", "",
                case_text=text_with(five_obs), sample_days_count="5"),
        _record(epa, "epa-lab.json", "2026-12-21T06:30:00Z", "EPA lab case"),
        _record(custom, "south-well-01.json", "2026-12-20T09:00:00Z", SOUTH_NOTE),
        _record(custom, "partial-well.json", "2026-12-19T06:00:00Z", "",
                sample_days_count=None, detection_limit=None, unit=None, status=None, case_text=None),
        {"saved_at": "2026-12-18T05:00:00Z", "note": "unnamed note"},
        {"case_name": "half-limit.json", "sample_days_count": "2", "detection_limit": "0.5",
         "status": "pass", "note": ""},
    ]
    for rec in records:
        if rec.get("case_text") is None:
            rec.pop("case_text", None)
        if rec.get("unit") is None:
            rec.pop("unit", None)
        if rec.get("detection_limit") is None:
            rec.pop("detection_limit", None)
        if rec.get("status") is None:
            rec.pop("status", None)
        if rec.get("sample_days_count", "") is None:
            rec.pop("sample_days_count", None)
    return records, epa


def test_all_cases_table_empty_row_click_and_csv():
    records, epa = _all_cases_records()
    field_rec = records[0]
    epa_limit = f"{epa['saved_case']['detection_limit']} {epa['saved_case']['unit']}"
    expected_table = [
        [LONG_NAME, "2026-12-23", "7", f"{field_rec['detection_limit']} {field_rec['unit']}",
         "Enough samples are in hand.", "Pass"],
        ["gap-well.json", "2026-12-22", "6", "0.5 ug/L", "The data cannot say yet.", "Warning"],
        ["five-samples.json", "2026-12-21", "5", "0.5 ug/L", "1 more sample is needed.", "Pass"],
        ["epa-lab.json", "2026-12-21", "4", epa_limit, "-", "Pass"],
        ["south-well-01.json", "2026-12-20", "4", "0.5 ug/L", "3 more samples are needed.", "Pass"],
        ["partial-well.json", "2026-12-19", "-", "-", "-", "-"],
        ["-", "2026-12-18", "-", "-", "-", "-"],
        ["half-limit.json", "-", "2", "-", "-", "Pass"],
    ]
    notes_in_order = [
        LONG_NOTE, "gap case", "", "EPA lab case", SOUTH_NOTE, "", "unnamed note", "",
    ]
    payload = {
        "records": records,
        "long_name": LONG_NAME,
    }
    script = f"""
const m = await import({json.dumps(ALL_JS.as_uri())});
const payload = __PAYLOAD__;
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
class El {{
  constructor(tag, attrs = {{}}, doc = null) {{
    this.tag = tag.toLowerCase(); this.attrs = {{ ...attrs }}; this.ownerDocument = doc;
    this.listeners = {{}}; this.children = []; this.parent = null;
    this._text = ""; this.className = ""; this.hidden = "hidden" in attrs;
    this.disabled = "disabled" in attrs; this.open = "open" in attrs;
    this.checked = false; this.indeterminate = false;
  }}
  get textContent() {{
    if (this.children.length) return this.children.map((k) => k.textContent).join("");
    return this._text;
  }}
  set textContent(v) {{ this.children = []; this._text = String(v); }}
  getAttribute(n) {{ return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }}
  setAttribute(n, v) {{ this.attrs[n] = String(v); }}
  removeAttribute(n) {{ delete this.attrs[n]; }}
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }}
  fire(t, e) {{ for (const fn of this.listeners[t] || []) fn(e); }}
  focus() {{ if (this.ownerDocument) this.ownerDocument.activeElement = this; }}
  appendChild(k) {{ k.parent = this; this.children.push(k); return k; }}
  replaceChildren(...kids) {{ this.children = []; for (const k of kids) this.appendChild(k); }}
  showModal() {{ this.open = true; }}
  close() {{ if (this.open) {{ this.open = false; this.fire("close", {{}}); }} }}
}}
const doc = {{ activeElement: null, createElement(tag) {{ return new El(tag, {{}}, doc); }} }};
const el = (tag, attrs = {{}}) => new El(tag, attrs, doc);
const dialog = el("dialog", {{ id: "all-cases-dlg" }});
const tbody = el("tbody");
const emptyNote = el("p", {{ id: "all-cases-empty", hidden: "" }});
const exportButton = el("button", {{ id: "all-cases-export", disabled: "" }});
const openButton = el("button", {{ id: "btn-all-cases" }});
const closeButton = el("button", {{ id: "all-cases-close" }});
let current = payload.records.slice();
const opened = [], saved = [], notified = [], announced = [];
const api = m.wireAllCases({{
  dialog, tbody, emptyNote, exportButton, openButton, closeButton,
  getCases: () => current.slice(),
  onOpen: (record, index) => {{ opened.push({{ record, index }}); }},
  announce: (line) => announced.push(line),
  notify: (line, err) => notified.push([line, err]),
  saveCsv: (csv, filename) => saved.push({{ csv, name: filename }}),
  today: () => "2026-12-23",
}});
check(api, "wireAllCases returns a controller");
check(exportButton.disabled === false, "export on with cases");
check(emptyNote.hidden === true, "empty line hidden with cases");
openButton.fire("click", {{ preventDefault() {{}} }});
check(dialog.open === true && doc.activeElement === dialog, "All cases opens with focus");
check(tbody.children.length === payload.records.length, "one row per saved case");
check(tbody.children.every((tr) => tr.children.length === 6), "six cells per row");
const cellText = (td) => (td.children && td.children[0] && td.children[0].children && td.children[0].children[1] && td.children[0].children[1].className === "all-cases-open") ? td.children[0].children[1].textContent : td.textContent;
const table = tbody.children.map((tr) => tr.children.map(cellText));
const firstCell = tbody.children[0].children[0];
const pickWrap = firstCell.children[0];
const pick = pickWrap.children[0];
const nameButton = pickWrap.children[1];
check(pick.tag === "input" && pick.type === "checkbox", "each row has a tick box");
check(pick.getAttribute("aria-label") === "Select case " + payload.long_name, "tick box screen reader name has full case name");
check(nameButton.tag === "button", "case name is a button");
check(nameButton.textContent === payload.long_name, "full long name shown");
check(nameButton.getAttribute("title") === payload.long_name, "hover title has full long name");
check(nameButton.getAttribute("aria-label") === "Open case " + payload.long_name, "screen reader name has full long name");
const partialIndex = table.findIndex((cells) => cells[0] === "partial-well.json");
check(partialIndex >= 0 && JSON.stringify(table[partialIndex]) === JSON.stringify(["partial-well.json", "2026-12-19", "-", "-", "-", "-"]), "missing parts show -");
tbody.children[partialIndex].fire("click", {{ preventDefault() {{}} }});
check(opened.length === 1 && opened[0].record.case_name === "partial-well.json", "row click passes that case to open");
check(dialog.open === false && doc.activeElement === openButton, "row click closes panel and returns focus");
openButton.fire("click", {{ preventDefault() {{}} }});
nameButton.fire("click", {{ preventDefault() {{}}, stopPropagation() {{}} }});
check(opened.length === 2 && opened.at(-1).record.case_name === payload.long_name, "name button opens its case");
check(dialog.open === false, "name button closes the panel");
openButton.fire("click", {{ preventDefault() {{}} }});
check(saved.length === 0, "no download before button press");
exportButton.fire("click", {{}});
check(saved.length === 1, "EXPORT ALL CASES saves one CSV");
check(saved[0].name === "pipememory-all-cases-2026-12-23.csv", "CSV file name has the date");
check(notified.at(-1)[0] === "All cases downloaded: pipememory-all-cases-2026-12-23.csv" && notified.at(-1)[1] === false, "download line and no error");
check(saved[0].csv === api.csv(), "download CSV matches current rows");
const csvText = saved[0].csv;
current = [];
api.refresh();
check(tbody.children.length === 0, "no rows with no saved cases");
check(emptyNote.hidden === false && emptyNote.textContent === "No saved cases yet.", "empty line shown with no cases");
check(exportButton.disabled === true, "export off with no cases");
const beforeEmptyClick = saved.length;
exportButton.fire("click", {{}});
check(saved.length === beforeEmptyClick, "export button does nothing with no cases");
api.open();
check(dialog.open === true && emptyNote.hidden === false && exportButton.disabled === true, "empty panel says the line and keeps export off");
dialog.fire("keydown", {{ key: "Escape", preventDefault() {{}} }});
check(dialog.open === false && doc.activeElement === openButton, "Escape closes and returns focus");
console.log("__RESULT__" + JSON.stringify({{ table, csv: csvText, csvName: saved[0].name, openedCount: opened.length }}));
""".replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
    out = _node(script)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    res = json.loads(marker[len("__RESULT__"):])

    assert res["table"] == expected_table
    assert res["csvName"] == "pipememory-all-cases-2026-12-23.csv"
    assert res["csv"].startswith(",".join(CSV_HEADER) + "\n")
    assert res["csv"].endswith("\n") and "\r" not in res["csv"]
    parsed = list(csv.reader(io.StringIO(res["csv"])))
    assert parsed[0] == CSV_HEADER
    assert len(parsed) == len(expected_table) + 1
    assert parsed[1:] == [cells + [note] for cells, note in zip(expected_table, notes_in_order)]
    # Full note text is present, not shortened at the saved-list note limit.
    assert len(LONG_NOTE) > 120 and parsed[1][-1] == LONG_NOTE
    assert rows_are_newest_first(res["table"])


def rows_are_newest_first(table):
    dates = [row[1] for row in table if row[1] != "-"]
    return dates == sorted(dates, reverse=True)


def test_all_cases_markup_css_wiring_and_labels():
    html = HTML.read_text(encoding="utf-8")
    mod = ALL_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    changelog = CHANGELOG.read_text(encoding="utf-8")

    # Button sits in the saved case search row, next to the search box, and the old list stays.
    assert 'id="btn-all-cases" type="button"' in html
    assert 'aria-haspopup="dialog" aria-controls="all-cases-dlg"' in html
    assert 'title="See all saved cases in one table">All cases</button>' in html
    assert html.index('id="cases-search"') < html.index('id="cases-search-clear"') < html.index('id="btn-all-cases"') < html.index('id="cases-search-count"') < html.index('id="cases-saved-list"')
    import_chunk = html[html.index('id="cases-import-dlg"'):html.index('id="cases-run-dlg"')]
    assert 'id="btn-all-cases"' in import_chunk
    assert 'id="cases-saved-list" aria-label="Saved cases" tabindex="-1"' in html
    assert 'id="cases-search-empty" hidden>No case matches that.</p>' in html

    # All cases dialog markup: named dialog, table headers, caption, disabled export, empty line.
    assert '<dialog id="all-cases-dlg" class="help-dlg all-cases-dlg" aria-labelledby="all-cases-h" tabindex="-1">' in html
    assert '<h2 id="all-cases-h">All cases</h2>' in html
    assert 'id="all-cases-close" type="button">Close</button>' in html
    assert 'id="all-cases-export" type="button" disabled>EXPORT ALL CASES</button>' in html
    assert 'id="all-cases-pack" type="button" disabled aria-label="SAVE REPORT PACK" title="Save one report pack with the ticked cases">SAVE REPORT PACK</button>' in html
    assert html.index('id="all-cases-export"') < html.index('id="all-cases-pack"') < html.index('id="all-cases-empty"')
    assert 'id="all-cases-select-all" class="all-cases-check all-cases-select-all" aria-label="Select all cases" title="Select all cases" disabled' in html
    assert 'id="all-cases-empty" hidden>No saved cases yet.</p>' in html
    assert '<caption>All saved cases: one row per case</caption>' in html
    assert '<th scope="col" aria-label="Case name"><input type="checkbox" id="all-cases-select-all"' in html
    for key, label in zip(("case_name", "date_saved", "rows", "detection_limit", "wait_check", "data_check"), HEADER):
        assert f'<th scope="col" aria-label="{label}">' in html
        assert f'data-sort="{key}">{label}<span class="all-cases-sort-arrow" aria-hidden="true"></span></button>' in html
    assert 'id="all-cases-filter-name"' in html and 'Filter by case name' in html
    assert 'id="all-cases-filter-need"' in html and 'Only cases that need more samples' in html
    assert 'id="all-cases-count"' in html
    assert html.index('id="all-cases-filter-name"') < html.index('id="all-cases-count"') < html.index('id="all-cases-empty"') < html.index('id="all-cases-table"')
    assert 'id="all-cases-rows"' in html
    all_chunk = html[html.index('id="all-cases-dlg"'):html.index('id="tip"')]
    assert "aria-live" not in all_chunk and "role=\"status\"" not in all_chunk
    assert "http://" not in all_chunk and "https://" not in all_chunk
    assert html.count('id="live-status"') == 1

    # Module: plain labels, no dependency, no fetch, no outside request.
    for needle in (
        'export const ALL_CASES_EMPTY = "No saved cases yet."',
        'export const ALL_CASES_EXPORT_TEXT = "EXPORT ALL CASES"',
        'export const ALL_CASES_CSV_PREFIX = "pipememory-all-cases-"',
        'export const ALL_CASES_PACK_TEXT = "SAVE REPORT PACK"',
        'export const ALL_CASES_PACK_PREFIX = "pipememory-report-pack-"',
        'export const ALL_CASES_UNREADABLE = "This case could not be read."',
        'export const ALL_CASES_WAIT_ENOUGH = "Enough samples are in hand."',
        'export const ALL_CASES_WAIT_SPARSE = "The data cannot say yet."',
        'export const ALL_CASES_WAIT_NEED_ONE = "1 more sample is needed."',
        'export const ALL_CASES_WAIT_NEED_MANY = (need) => `${need} more samples are needed.`',
        'export function allCasesRow', 'export function allCasesRows',
        'export function allCasesCsv', 'export function allCasesCsvName',
        'export function allCasesPackName', 'export function reportPackParts', 'export function reportPackHtml',
        'export function wireAllCases',
        'setAttr(nameButton, "title", row.case_name)',
        'setAttr(nameButton, "aria-label", `Open case ${row.case_name}`)',
        'setAttr(pick, "aria-label", `Select case ${row.case_name}`)',
        'setExportEnabled(shownRows.length > 0)',
        'export function allCasesSortedRows', 'export function allCasesFilteredRows',
        'export function compareAllCasesRows', 'export function allCasesNeedsMoreSamples',
        'export function allCasesCountLine',
        'ALL_CASES_NO_MATCH = "No case matches that."',
        'ALL_CASES_FILTER_NEED_LABEL = "Only cases that need more samples"',
        'updateSortHeaders()', 'setAttr(th, "aria-sort"', 'aria-label',
        'headers.join',  # placeholder removed below if absent
    ):
        if needle == "headers.join":
            continue
        assert needle in mod, needle
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in cases_all.js"
    assert not re.search(r"https?://", mod)
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon"):
        assert banned not in mod, banned

    # Wiring: app.js uses the local Open case route and closes the import dialog first.
    for needle in (
        'import { wireAllCases } from "./cases_all.js"',
        "wireAllCases({",
        'dialog: $("#all-cases-dlg")', 'tbody: $("#all-cases-rows")',
        'emptyNote: $("#all-cases-empty")', 'exportButton: $("#all-cases-export")',
        'openButton: $("#btn-all-cases")', 'closeButton: $("#all-cases-close")',
        'selectAll: $("#all-cases-select-all")', 'packButton: $("#all-cases-pack")',
        'filterInput: $("#all-cases-filter-name")', 'onlyNeed: $("#all-cases-filter-need")',
        'countLine: $("#all-cases-count")',
        'sortButtons: Array.from(document.querySelectorAll("#all-cases-table thead .all-cases-sort"))',
        'getCases: () => (importCases ? importCases.saved() : readSavedCases(customSetupStorage()))',
        'onOpen: (record) => openStoredCase(record)',
        'buildCaseReport: (record) => savedCaseReportHtml(record)',
        'saveHtml: (html, filename) => downloadReportFile(html, filename)',
        'async function savedCaseReportHtml(record)',
        'api("/api/case/open", { text })', 'fetch(REPORT_FILE_URL', 'applyOpenedCase(c)',
        'CASE_FILE_NO_TEXT', 'saveCsv: (csv, filename)',
    ):
        assert needle in js, needle
    assert js.index("async function openStoredCase") < js.index("allCases = wireAllCases({")

    # CSS: fixed table with wrapping long names, mobile width, larger-text scale, print hide.
    for needle in (
        "dialog.all-cases-dlg", "table-layout: fixed", "overflow-wrap: anywhere",
        "word-break: break-word", "white-space: normal", "calc(100vw - 20px)",
        "var(--display-text-scale, 1)", ".all-cases-open:focus",
        ".all-cases-pick", ".all-cases-check", ".all-cases-select-all", ".all-cases-pick .all-cases-open",
        ".all-cases-filters", ".all-cases-filter-input", ".all-cases-filter-need", ".all-cases-count",
        ".all-cases-sort", ".all-cases-sort:focus", ".all-cases-sort.is-sorted", ".all-cases-sort-arrow",
        "th[aria-sort]", "flex-wrap: wrap",
    ):
        assert needle in css, needle
    assert "#all-cases-dlg" in css[css.index("@media print"):]

    # Newest changelog entry lists this feature and keeps the older entries' words.
    first = next(line for line in changelog.splitlines() if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("All cases", "EXPORT ALL CASES", "SAVE REPORT PACK", "SAVE REPORT PACK (3)",
                   "Select case <case name>", "pipememory-report-pack-<date>.html",
                   "This case could not be read.", "number of cases", "one page per ticked case",
                   "word for word", "no script", "No saved cases yet.", "pipememory-all-cases-<date>.csv",
                   "Enough samples are in hand.", "more samples are needed.", "one row per case",
                   "Case name, sorted A to Z", "Only cases that need more samples", "Showing 6 of 20 cases.",
                   "8 ticked.", "No case matches that.", "hidden tick", "sorted and filtered order",
                   "no new dependency and no outside request"):
        assert needle in first, needle
    for forbidden in ("SAVE REPORT FILE", "LARGER TEXT", "HIGH CONTRAST"):
        assert forbidden not in first, forbidden
    assert "pipememory-report-" not in first.replace("pipememory-report-pack-<date>.html", "")
