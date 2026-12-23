"""All cases sort and filter: every column both ways, combined filters, count,
empty state, export and pack order, hidden ticks, row open, markup and guards."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALL_JS = ROOT / "web" / "js" / "cases_all.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"

HEADER = ["Case name", "Date saved", "Rows", "Detection limit", "Wait check", "Data check"]
KEYS = ["case_name", "date_saved", "rows", "detection_limit", "wait_check", "data_check"]


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _obs(starts, dl=0.5):
    return [dict(t_start=float(t), tau=1.0, value=2.0, dl=dl, sampled=True, source="user") for t in starts]


def _text(starts, dl=0.5, results=None):
    return json.dumps({"scenario": "custom", "inputs": {"observations": _obs(starts, dl)}, "results": results or {}})


def _records():
    return [
        {
            "case_name": "alpha CASE", "saved_at": "2025-12-31T08:00:00Z", "note": "alpha note",
            "sample_days_count": "5", "detection_limit": "0.2", "unit": "mg/L", "status": "warning",
            "case_text": _text(range(5)),
        },
        {
            "case_name": "Beta case", "saved_at": "2026-01-02T08:00:00Z", "note": "beta note",
            "sample_days_count": "6", "detection_limit": "0.5", "unit": "ug/L", "status": "pass",
            "case_text": _text(range(6)),
        },
        {
            "case_name": "Gamma case", "saved_at": "2026-01-01T08:00:00Z", "note": "",
            "sample_days_count": "4", "detection_limit": "0.1", "unit": "ug/L", "status": "pass",
            "case_text": _text(range(4)),
        },
        {
            "case_name": "delta case", "saved_at": "2025-12-30T08:00:00Z", "note": "delta note",
            "sample_days_count": "7", "detection_limit": "0.3", "unit": "mg/L", "status": "pass",
            "case_text": _text(range(6)),
        },
        {
            "case_name": "Epsilon", "saved_at": "2026-01-03T08:00:00Z", "note": "",
            "sample_days_count": "3", "detection_limit": "2", "unit": "ug/L", "status": "warning",
            "case_text": _text(range(3)),
        },
        {
            "case_name": "zeta case", "saved_at": "2026-01-04T08:00:00Z", "note": "zeta note",
            "sample_days_count": "1", "status": "pass",
            "case_text": _text([0, 100, 104, 108, 112, 116], dl=None),
        },
        {
            "case_name": "omega case", "note": "omega note",
        },
    ]


def _expected_orders():
    return {
        "case_name": (
            ["alpha CASE", "Beta case", "delta case", "Epsilon", "Gamma case", "omega case", "zeta case"],
            ["zeta case", "omega case", "Gamma case", "Epsilon", "delta case", "Beta case", "alpha CASE"],
        ),
        "date_saved": (
            ["delta case", "alpha CASE", "Gamma case", "Beta case", "Epsilon", "zeta case", "omega case"],
            ["zeta case", "Epsilon", "Beta case", "Gamma case", "alpha CASE", "delta case", "omega case"],
        ),
        "rows": (
            ["zeta case", "Epsilon", "Gamma case", "alpha CASE", "Beta case", "delta case", "omega case"],
            ["delta case", "Beta case", "alpha CASE", "Gamma case", "Epsilon", "zeta case", "omega case"],
        ),
        "detection_limit": (
            ["Gamma case", "Beta case", "Epsilon", "alpha CASE", "delta case", "zeta case", "omega case"],
            ["delta case", "alpha CASE", "Epsilon", "Beta case", "Gamma case", "zeta case", "omega case"],
        ),
        "wait_check": (
            ["alpha CASE", "Gamma case", "Epsilon", "Beta case", "delta case", "zeta case", "omega case"],
            ["zeta case", "Beta case", "delta case", "Epsilon", "Gamma case", "alpha CASE", "omega case"],
        ),
        "data_check": (
            ["zeta case", "Beta case", "Gamma case", "delta case", "Epsilon", "alpha CASE", "omega case"],
            ["Epsilon", "alpha CASE", "zeta case", "Beta case", "Gamma case", "delta case", "omega case"],
        ),
    }


def _labels():
    return {
        "case_name": ("Case name, sorted A to Z", "Case name, sorted Z to A"),
        "date_saved": ("Date saved, sorted oldest to newest", "Date saved, sorted newest to oldest"),
        "rows": ("Rows, sorted smallest to largest", "Rows, sorted largest to smallest"),
        "detection_limit": ("Detection limit, sorted smallest to largest", "Detection limit, sorted largest to smallest"),
        "wait_check": ("Wait check, sorted A to Z", "Wait check, sorted Z to A"),
        "data_check": ("Data check, sorted A to Z", "Data check, sorted Z to A"),
    }


def test_all_cases_sort_filter_count_order_and_row_open():
    payload = {
        "records": _records(),
        "header": HEADER,
        "keys": KEYS,
        "orders": _expected_orders(),
        "labels": _labels(),
    }
    script = """
const m = await import(__ALL_JS__);
const payload = __PAYLOAD__;
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const same = (a, b, msg) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(msg + ": got " + JSON.stringify(a) + " want " + JSON.stringify(b)); };
class El {
  constructor(tag, attrs = {}, doc = null, text = "") {
    this.tag = tag.toLowerCase(); this.tagName = tag.toUpperCase();
    this.attrs = { ...attrs }; this.ownerDocument = doc;
    this.listeners = {}; this.children = []; this.parent = null; this.parentNode = null;
    this._text = text; this.className = attrs.class || "";
    this.hidden = "hidden" in attrs; this.disabled = "disabled" in attrs; this.open = "open" in attrs;
    this.checked = "checked" in attrs; this.indeterminate = false;
    this.value = attrs.value ?? ""; this.type = attrs.type || ""; this.title = attrs.title || "";
  }
  get textContent() { return this._text + this.children.map((k) => k.textContent).join(""); }
  set textContent(v) { this.children = []; this._text = String(v); }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  removeAttribute(n) { delete this.attrs[n]; }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  fire(t, e) {
    let result;
    for (const fn of this.listeners[t] || []) { const out = fn(e); if (out !== undefined) result = out; }
    return result;
  }
  focus() { if (this.ownerDocument) this.ownerDocument.activeElement = this; }
  appendChild(k) { k.parent = this; k.parentNode = this; this.children.push(k); return k; }
  replaceChildren(...kids) { this.children = []; for (const k of kids) this.appendChild(k); }
  showModal() { this.open = true; }
  close() { if (this.open) { this.open = false; this.fire("close", {}); } }
}
const doc = { activeElement: null, createElement(tag) { return new El(tag, {}, doc); } };
const el = (tag, attrs = {}, text = "") => new El(tag, attrs, doc, text);
const dialog = el("dialog", { id: "all-cases-dlg" });
const tbody = el("tbody");
const emptyNote = el("p", { id: "all-cases-empty", hidden: "" }, "No saved cases yet.");
const exportButton = el("button", { id: "all-cases-export", disabled: "" }, "EXPORT ALL CASES");
const openButton = el("button", { id: "btn-all-cases" }, "All cases");
const closeButton = el("button", { id: "all-cases-close" }, "Close");
const selectAll = el("input", { id: "all-cases-select-all", type: "checkbox", disabled: "", "aria-label": "Select all cases" });
const packButton = el("button", { id: "all-cases-pack", disabled: "" }, "SAVE REPORT PACK");
const filterInput = el("input", { id: "all-cases-filter-name", type: "text", value: "" });
const onlyNeed = el("input", { id: "all-cases-filter-need", type: "checkbox" });
const countLine = el("p", { id: "all-cases-count" });
const headerButtons = {};
const headerParts = {};
for (let i = 0; i < payload.keys.length; i += 1) {
  const key = payload.keys[i];
  const th = el("th", { scope: "col", "aria-label": payload.header[i] });
  const btn = el("button", { type: "button", "data-sort": key, class: "all-cases-sort" }, payload.header[i]);
  const arrow = el("span", { class: "all-cases-sort-arrow", "aria-hidden": "true" });
  btn.appendChild(arrow);
  th.appendChild(btn);
  headerButtons[key] = btn;
  headerParts[key] = { th, btn, arrow };
}
const sortButtons = payload.keys.map((key) => headerButtons[key]);
const records = payload.records.slice();
const originalSnapshot = JSON.stringify(records);
const opened = [], savedCsv = [], savedPack = [], builtNames = [], notified = [], announced = [];
let packCounter = 0;
const api = m.wireAllCases({
  dialog, tbody, emptyNote, exportButton, openButton, closeButton,
  selectAll, packButton, filterInput, onlyNeed, countLine, sortButtons,
  getCases: () => records.slice(),
  onOpen: (record, index) => { opened.push({ record, index }); },
  buildCaseReport: async (record) => {
    builtNames.push(record.case_name);
    return '<!doctype html><html><body><main class="sheet">Report ' + record.case_name + '</main></body></html>';
  },
  saveHtml: (html, filename) => { savedPack.push({ html, name: filename }); },
  announce: (line) => announced.push(line),
  notify: (line, err) => notified.push([line, err]),
  saveCsv: (csv, filename) => { savedCsv.push({ csv, name: filename }); },
  today: () => "2026-12-23",
});
check(api, "wireAllCases returns a controller");
const rowPick = (tr) => tr.children[0].children[0].children[0];
const rowName = (tr) => tr.children[0].children[0].children[1].textContent;
const shownNames = () => tbody.children.map(rowName);
const findRow = (name) => {
  const tr = tbody.children.find((row) => rowName(row) === name);
  if (!tr) throw new Error("row not shown: " + name);
  return tr;
};
const tick = (name, on = true) => {
  const pick = rowPick(findRow(name));
  pick.checked = on;
  pick.fire("change", { target: pick });
};
const clickSort = (key) => headerParts[key].btn.fire("click", { preventDefault() {}, stopPropagation() {} });
const typeInto = (text) => { filterInput.value = text; filterInput.fire("input", { target: filterInput }); };
const setNeed = (on) => { onlyNeed.checked = on; onlyNeed.fire("change", { target: onlyNeed }); };
const clickExport = () => exportButton.fire("click", {});
const clickPack = async () => { await packButton.fire("click", { preventDefault() {} }); };
const csvNames = (csv) => csv.split("\\n").slice(1).filter(Boolean).map((line) => line.split(",")[0]);

// Pure helpers: wait check detection, filters and count line examples.
check(m.allCasesNeedsMoreSamples({ wait_check: "1 more sample is needed." }) === true, "one more sample is needed");
check(m.allCasesNeedsMoreSamples({ wait_check: "2 more samples are needed." }) === true, "samples plural needed");
check(m.allCasesNeedsMoreSamples({ wait_check: "Enough samples are in hand." }) === false, "enough is not need");
check(m.allCasesNeedsMoreSamples({ wait_check: "The data cannot say yet." }) === false, "sparse is not need");
check(m.allCasesNeedsMoreSamples({ wait_check: "-" }) === false, "missing wait is not need");
check(m.allCasesCountLine(6, 20, 8, 6) === "Showing 6 of 20 cases. 8 ticked.", "count line hidden tick example");
check(m.allCasesCountLine(6, 20, 4, 4) === "Showing 6 of 20 cases.", "count line no hidden tick");
check(m.allCasesCountLine(0, 20, 8, 0) === "Showing 0 of 20 cases. 8 ticked.", "count line empty with ticks");
check(m.allCasesFilteredRows(payload.records, "CASE").length === 6, "filter ignores case");
check(m.allCasesCountLine(7, 7) === "Showing 7 of 7 cases.", "count line plain");

api.open();
check(dialog.open === true, "panel opens");
check(countLine.textContent === "Showing 7 of 7 cases.", "initial count line");
check(exportButton.disabled === false, "export on with cases");
check(packButton.disabled === true && packButton.textContent === "SAVE REPORT PACK", "pack off before ticks");
check(emptyNote.hidden === true, "empty line hidden with cases");
same(shownNames(), ["zeta case", "Epsilon", "Beta case", "Gamma case", "alpha CASE", "delta case", "omega case"], "default newest-first order");

// Every column heading sorts ascending on first press and flips on second press.
for (const key of payload.keys) {
  const [ascOrder, descOrder] = payload.orders[key];
  const [ascLabel, descLabel] = payload.labels[key];
  const part = headerParts[key];
  clickSort(key);
  same(shownNames(), ascOrder, key + " ascending order");
  check(part.btn.getAttribute("aria-label") === ascLabel, key + " ascending label: " + part.btn.getAttribute("aria-label"));
  check(part.th.getAttribute("aria-sort") === "ascending", key + " aria-sort ascending");
  check(part.arrow.textContent === "↑", key + " ascending arrow");
  check(part.btn.className.includes("is-sorted"), key + " sorted class");
  for (const other of payload.keys.filter((name) => name !== key)) {
    check(headerParts[other].btn.getAttribute("aria-label") === null, key + " clears old label on " + other);
    check(headerParts[other].th.getAttribute("aria-sort") === null, key + " clears old aria-sort on " + other);
    check(headerParts[other].arrow.textContent === "", key + " clears old arrow on " + other);
  }
  clickSort(key);
  same(shownNames(), descOrder, key + " descending order");
  check(part.btn.getAttribute("aria-label") === descLabel, key + " descending label: " + part.btn.getAttribute("aria-label"));
  check(part.th.getAttribute("aria-sort") === "descending", key + " aria-sort descending");
  check(part.arrow.textContent === "↓", key + " descending arrow");
}
check(opened.length === 0, "sorting does not open a case");
same(JSON.parse(originalSnapshot), records, "sorting does not change saved cases");

// Filters work together with the right count, empty line and buttons off.
api.open();
check(countLine.textContent === "Showing 7 of 7 cases.", "reset count line");
tick("alpha CASE");
tick("Beta case");
tick("Gamma case");
tick("omega case");
check(packButton.textContent === "SAVE REPORT PACK (4)" && packButton.disabled === false, "pack counts visible ticks");
check(countLine.textContent === "Showing 7 of 7 cases.", "no tick suffix when all ticks are shown");
typeInto("CASE");
same(shownNames(), ["zeta case", "Epsilon", "Beta case", "Gamma case", "alpha CASE", "delta case", "omega case"].filter((name) => name.toLowerCase().includes("case")), "name filter ignores case");
check(shownNames().length === 6, "name filter keeps six cases");
check(countLine.textContent === "Showing 6 of 7 cases.", "count after name filter");
setNeed(true);
same(shownNames(), ["Gamma case", "alpha CASE"], "both filters together");
check(shownNames().length === 2, "both filters keep two cases");
check(countLine.textContent === "Showing 2 of 7 cases. 4 ticked.", "count with both filters and hidden ticks");
check(packButton.textContent === "SAVE REPORT PACK (2)" && packButton.disabled === false, "pack counts only shown ticks");
same(shownNames().map((name) => rowPick(findRow(name)).checked), [true, true], "shown ticks stay checked");
typeInto("e");
same(shownNames(), ["Epsilon", "Gamma case", "alpha CASE"], "both filters keep three cases");
check(countLine.textContent === "Showing 3 of 7 cases. 4 ticked.", "count three shown four ticked");
check(selectAll.indeterminate === true && selectAll.checked === false && selectAll.disabled === false, "tick-all reflects shown rows");
typeInto("no-such-case");
check(shownNames().length === 0, "no rows for unmatched filter");
check(countLine.textContent === "Showing 0 of 7 cases. 4 ticked.", "count line when empty with hidden ticks");
check(emptyNote.hidden === false && emptyNote.textContent === "No case matches that.", "empty filter line shown");
check(exportButton.disabled === true, "export off when filters keep nothing");
check(packButton.disabled === true && packButton.textContent === "SAVE REPORT PACK", "pack off and unnumbered when filters keep nothing");
check(selectAll.disabled === true && selectAll.checked === false, "tick-all off when filters keep nothing");
const savedBeforeEmpty = savedCsv.length;
const packBeforeEmpty = savedPack.length;
clickExport();
await clickPack();
check(savedCsv.length === savedBeforeEmpty, "export does nothing when empty");
check(savedPack.length === packBeforeEmpty, "pack does nothing when empty");
typeInto("");
setNeed(false);
check(shownNames().length === 7, "clearing filters shows every case again");
check(countLine.textContent === "Showing 7 of 7 cases.", "count line after clearing filters");
check(emptyNote.hidden === true && emptyNote.textContent === "No saved cases yet.", "empty line hides after clearing filters");
for (const name of ["alpha CASE", "Beta case", "Gamma case", "omega case"]) {
  check(rowPick(findRow(name)).checked === true, "hidden tick kept for " + name);
}
check(packButton.textContent === "SAVE REPORT PACK (4)", "hidden ticks return when filters clear");

// Tick-all changes shown rows only and keeps hidden ticks.
typeInto("e");
setNeed(true);
check(shownNames().length === 3, "three shown before tick-all");
selectAll.checked = true;
selectAll.fire("change", { target: selectAll });
check(countLine.textContent === "Showing 3 of 7 cases. 5 ticked.", "tick-all adds shown rows and keeps hidden ticks");
check(shownNames().every((name) => rowPick(findRow(name)).checked), "all shown rows ticked");
selectAll.checked = false;
selectAll.fire("change", { target: selectAll });
check(countLine.textContent === "Showing 3 of 7 cases. 2 ticked.", "untick-all clears shown rows and keeps hidden ticks");
check(shownNames().every((name) => !rowPick(findRow(name)).checked), "shown rows unticked");
typeInto("");
setNeed(false);
check(rowPick(findRow("Beta case")).checked === true && rowPick(findRow("omega case")).checked === true, "hidden ticks kept after tick-all");
check(opened.length === 0, "filtering and ticking do not open a case");
same(JSON.parse(originalSnapshot), records, "filtering does not change saved cases");

// Export and report pack follow the shown order; ticks stay tied to the case.
api.open();
tick("Beta case");
tick("alpha CASE");
tick("Gamma case");
tick("delta case");
clickSort("case_name");
check(shownNames().every((name) => ["alpha CASE", "Beta case", "Gamma case", "delta case"].includes(name) ? rowPick(findRow(name)).checked : true), "ticks follow ticked cases after sort");
check(countLine.textContent === "Showing 7 of 7 cases.", "no hidden tick suffix before filter");
clickExport();
check(savedCsv.length === 1, "export saves one CSV");
same(csvNames(savedCsv[0].csv), ["alpha CASE", "Beta case", "delta case", "Epsilon", "Gamma case", "omega case", "zeta case"], "export follows sorted rows");
typeInto("e");
setNeed(true);
same(shownNames(), ["alpha CASE", "Epsilon", "Gamma case"], "filtered sorted rows");
check(countLine.textContent === "Showing 3 of 7 cases. 4 ticked.", "count before pack");
builtNames.length = 0;
await clickPack();
check(savedPack.length === 1, "pack saves once");
same(builtNames, ["alpha CASE", "Gamma case"], "pack uses shown ticked rows in shown order");
same(csvNames((clickExport(), savedCsv.at(-1).csv)), ["alpha CASE", "Epsilon", "Gamma case"], "filtered export uses shown order");
const packHtml = savedPack[0].html;
check(packHtml.indexOf("pack-case-1") < packHtml.indexOf("pack-case-2"), "pack page order");
check(packHtml.includes('<h2 class="pack-case-name">alpha CASE</h2>') && packHtml.includes('<h2 class="pack-case-name">Gamma case</h2>'), "pack named pages");
check(!packHtml.includes('<h2 class="pack-case-name">Beta case</h2>') && !packHtml.includes('<h2 class="pack-case-name">delta case</h2>'), "hidden ticks not packed");
clickSort("case_name");
same(shownNames(), ["Gamma case", "Epsilon", "alpha CASE"], "filtered descending rows");
check(rowPick(findRow("Gamma case")).checked === true && rowPick(findRow("alpha CASE")).checked === true, "shown ticks stay checked after flip");
check(rowPick(findRow("Epsilon")).checked === false, "unticked shown row stays unticked");
check(countLine.textContent === "Showing 3 of 7 cases. 4 ticked.", "count stays same after flip");
builtNames.length = 0;
await clickPack();
same(builtNames, ["Gamma case", "alpha CASE"], "pack follows flipped shown order");
typeInto("");
setNeed(false);
same(shownNames(), ["zeta case", "omega case", "Gamma case", "Epsilon", "delta case", "Beta case", "alpha CASE"], "cleared filters keep descending sort");
for (const name of ["alpha CASE", "Beta case", "Gamma case", "delta case"]) {
  check(rowPick(findRow(name)).checked === true, "ticked case stays ticked after clearing filter: " + name);
}
check(countLine.textContent === "Showing 7 of 7 cases.", "all ticks shown after clearing");
check(packButton.textContent === "SAVE REPORT PACK (4)", "pack counts four after clearing");
builtNames.length = 0;
await clickPack();
same(builtNames, ["Gamma case", "delta case", "Beta case", "alpha CASE"], "pack follows sorted order after clearing filters");
clickExport();
same(csvNames(savedCsv.at(-1).csv), ["zeta case", "omega case", "Gamma case", "Epsilon", "delta case", "Beta case", "alpha CASE"], "export follows descending sorted rows");
check(opened.length === 0, "export and pack do not open a case");
same(JSON.parse(originalSnapshot), records, "export and pack do not change saved cases");

// A row click still opens that case after sorting and filtering.
api.open();
typeInto("delta");
clickSort("rows");
same(shownNames(), ["delta case"], "one row after filter and sort");
findRow("delta case").fire("click", { target: { tagName: "TD" }, preventDefault() {} });
check(opened.length === 1, "row click opens the shown case once");
check(opened[0].record.case_name === "delta case" && opened[0].index === 3, "row click passes that case and index");
check(dialog.open === false && doc.activeElement === openButton, "row click closes panel and returns focus");
same(JSON.parse(originalSnapshot), records, "row open does not change saved cases");
console.log("__RESULT__" + JSON.stringify({ checked: true, opened: opened.length, savedCsv: savedCsv.length, savedPack: savedPack.length }));
"""
    script = script.replace("__ALL_JS__", json.dumps(ALL_JS.as_uri())).replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
    out = _node(script)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    res = json.loads(marker[len("__RESULT__"):])
    assert res == {"checked": True, "opened": 1, "savedCsv": 3, "savedPack": 3}


def test_all_cases_sort_filter_markup_css_wiring_and_changelog():
    html = HTML.read_text(encoding="utf-8")
    mod = ALL_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    changelog = CHANGELOG.read_text(encoding="utf-8")

    keys = KEYS
    labels = HEADER
    for key, label in zip(keys, labels):
        assert f'<th scope="col" aria-label="{label}">' in html
        assert f'<button class="all-cases-sort" type="button" data-sort="{key}">{label}<span class="all-cases-sort-arrow" aria-hidden="true"></span></button>' in html
    assert 'for="all-cases-filter-name">Filter by case name</label>' in html
    assert 'id="all-cases-filter-name"' in html
    assert 'for="all-cases-filter-need"><input type="checkbox" id="all-cases-filter-need"' in html
    assert 'Only cases that need more samples</label>' in html
    assert 'id="all-cases-count"' in html
    assert html.index('id="all-cases-filter-name"') < html.index('id="all-cases-count"') < html.index('id="all-cases-empty"') < html.index('id="all-cases-table"')
    all_chunk = html[html.index('id="all-cases-dlg"'):html.index('id="tip"')]
    assert "aria-live" not in all_chunk and "role=\"status\"" not in all_chunk
    assert "http://" not in all_chunk and "https://" not in all_chunk

    for needle in (
        'export const ALL_CASES_NO_MATCH = "No case matches that."',
        'export const ALL_CASES_FILTER_NEED_LABEL = "Only cases that need more samples"',
        'export const ALL_CASES_SORT_DIRECTIONS = {',
        'case_name: { asc: "A to Z", desc: "Z to A" }',
        'date_saved: { asc: "oldest to newest", desc: "newest to oldest" }',
        'rows: { asc: "smallest to largest", desc: "largest to smallest" }',
        'export function allCasesNeedsMoreSamples',
        'export function allCasesFilteredRows',
        'export function allCasesSortedRows',
        'export function allCasesCountLine',
        'const label = `${columnLabel(key)}, sorted ${dirText}`;',
        'setAttr(btn, "aria-label", label);',
        'setAttr(th, "aria-sort", sortDir === "asc" ? "ascending" : "descending");',
        'removeAttr(btn, "aria-label");',
        'removeAttr(th, "aria-sort");',
        'arrow.textContent = sortDir === "asc" ? "↑" : "↓";',
        'allCasesCountLine(shownRows.length, rows.length, pickedAll.length, pickedShown.length)',
        'emptyNote.textContent = ALL_CASES_NO_MATCH;',
        'setExportEnabled(shownRows.length > 0);',
        'selectAll.disabled = shownRows.length === 0;',
        'for (const row of shownRows) selectedKeys.add(rowKey(row));',
        'for (const row of shownRows) selectedKeys.delete(rowKey(row));',
        'allCasesCsv(shownRows)',
        'const picked = selectedShownRows();',
        'if (!shownRows.length) return null;',
    ):
        assert needle in mod, needle
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert not re.search(r"https?://", mod)
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon"):
        assert banned not in mod, banned

    for needle in (
        'filterInput: $("#all-cases-filter-name")', 'onlyNeed: $("#all-cases-filter-need")',
        'countLine: $("#all-cases-count")',
        'sortButtons: Array.from(document.querySelectorAll("#all-cases-table thead .all-cases-sort"))',
    ):
        assert needle in js, needle

    for needle in (
        ".all-cases-filters", ".all-cases-filter-input", ".all-cases-filter-need", ".all-cases-count",
        ".all-cases-sort", ".all-cases-sort:hover", ".all-cases-sort:focus", ".all-cases-sort.is-sorted",
        ".all-cases-sort-arrow", 'th[aria-sort]', "white-space: normal", "overflow-wrap: anywhere",
        "flex-wrap: wrap", "var(--display-text-scale, 1)", "calc(100vw - 20px)", "@media print",
    ):
        assert needle in css, needle
    assert "#all-cases-dlg" in css[css.index("@media print"):]

    first = next(line for line in changelog.splitlines() if line.startswith("- ") and "sorting and filters" in line)
    assert first.startswith("- Add sorting and filters to the **All cases** panel")
    for needle in (
        "Case name, sorted A to Z", "Only cases that need more samples", "Filter by case name",
        "Showing 6 of 20 cases.", "8 ticked.", "No case matches that.", "EXPORT ALL CASES",
        "SAVE REPORT PACK", "sorted and filtered order", "hidden tick", "no outside request",
        "EXPORT ALL CASES", "SAVE REPORT PACK (3)", "pipememory-report-pack-<date>.html",
        "This case could not be read.", "word for word", "no script", "No saved cases yet.",
    ):
        assert needle in first, needle
    for forbidden in ("SAVE REPORT FILE", "LARGER TEXT", "HIGH CONTRAST"):
        assert forbidden not in first, forbidden
    assert "pipememory-report-" not in first.replace("pipememory-report-pack-<date>.html", "")
