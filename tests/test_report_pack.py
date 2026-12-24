"""Report pack: ticked cases only in table order, cover counts, exact reports, bad case."""
from __future__ import annotations

import copy
import html as html_mod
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
UNREADABLE = "This case could not be read."
CUSTOM_NAME = 'north "deep" <well>.json'
FIELD_NAME = "field-mg-l.json"
EPA_NAME = "epa-lab.json"
MISSING_NAME = "unreadable-missing.json"
BAD_NAME = "unreadable-bad.json"


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _save_custom(observations):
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
                                                    results=analyzed.json(), note="pack custom"))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _save_field(observations):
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
    saved = client.post("/api/case/save", json=dict(scenario="field", inputs=inputs, options=options,
                                                    results=analyzed.json(), note="pack field"))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _save_epa():
    body = {"sheet": "Fig2a", "observed_days": [0, 1, 2, 3], "budget": 0}
    analyzed = client.post("/api/epa/analyze", json=body)
    assert analyzed.status_code == 200, analyzed.text
    saved = client.post("/api/case/save", json=dict(
        scenario="epa", inputs=body,
        options={"reveal_target": False, "show_holdout": False, "slow_path": False},
        results=analyzed.json(), note="pack epa",
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _record(saved, name, saved_at, note=""):
    rec = dict(saved["saved_case"])
    rec["case_name"] = name
    rec["saved_at"] = saved_at
    rec["note"] = note
    if saved.get("text"):
        rec["case_text"] = saved["text"]
    return rec


def _pack_records():
    custom = _save_custom([
        dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
        dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
        dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
        dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
    ])
    field = _save_field([
        dict(t_start=float(i * 4), tau=1.0, value=2.0 + i * 0.1, dl=50.0, sampled=True, source="user")
        for i in range(7)
    ])
    epa = _save_epa()
    records = [
        _record(custom, CUSTOM_NAME, "2026-12-23T11:30:00Z", "custom pack note"),
        _record(field, FIELD_NAME, "2026-12-22T08:00:00Z", "field pack note"),
        {"case_name": MISSING_NAME, "saved_at": "2026-12-21T07:00:00Z", "note": "no case text"},
        _record(epa, EPA_NAME, "2026-12-20T06:30:00Z", "epa pack note"),
        {"case_name": BAD_NAME, "saved_at": "2026-12-19T06:00:00Z", "note": "", "case_text": "{not json"},
    ]
    return records


def _single_report(rec: dict) -> str:
    """Build one case's report as the app's SAVE REPORT FILE does after opening it."""
    opened = client.post("/api/case/open", json={"text": rec["case_text"]})
    assert opened.status_code == 200, opened.text
    c = opened.json()
    payload = {
        "state": c["results"], "data_file": None, "sample": False,
        "case_build": c["saved_build"] or None, "case_note": c["build_note"] or None,
    }
    if c["scenario"] == "field" and c["inputs"].get("limit_unit") == "mg/L":
        payload["limit_unit"] = "mg/L"
    report = client.post("/api/report-file", json=payload)
    assert report.status_code == 200, report.text
    return report.text


def _visible_text(fragment: str) -> str:
    from html.parser import HTMLParser

    class Collector(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.parts: list[str] = []

        def handle_data(self, data):
            self.parts.append(data)

    parser = Collector()
    parser.feed(fragment)
    parser.close()
    return "".join(parser.parts)


def _words(text: str) -> list[str]:
    return re.findall(r"\S+", text)


def _clean(fragment: str) -> str:
    return html_mod.unescape(fragment).strip()


def _pack_pages(pack: str):
    starts = list(re.finditer(r'<section class="pack-case(?: [^"]*)?" id="pack-case-(\d+)">', pack))
    pages = []
    body_end = pack.index("</body>")
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else body_end
        pages.append(pack[match.start():end].strip())
    return pages


def test_report_pack_holds_ticked_cases_in_order_with_exact_reports_and_bad_case():
    records = _pack_records()
    reports = {}
    for rec in records:
        if rec["case_name"] in (CUSTOM_NAME, FIELD_NAME, EPA_NAME):
            reports[rec["case_name"]] = _single_report(rec)

    payload = {"records": records, "reports": reports}
    script = """
const m = await import("__ALL_JS__");
const payload = __PAYLOAD__;
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
class El {
  constructor(tag, attrs = {}, doc = null) {
    this.tag = tag.toLowerCase(); this.attrs = { ...attrs }; this.ownerDocument = doc;
    this.listeners = {}; this.children = []; this.parent = null;
    this._text = ""; this.className = ""; this.hidden = "hidden" in attrs;
    this.disabled = "disabled" in attrs; this.open = "open" in attrs;
    this.checked = "checked" in attrs; this.indeterminate = false;
    this.type = attrs.type || "";
  }
  get textContent() {
    if (this.children.length) return this.children.map((k) => k.textContent).join("");
    return this._text;
  }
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
const dialog = el("dialog", { id: "all-cases-dlg" });
const tbody = el("tbody");
const emptyNote = el("p", { id: "all-cases-empty", hidden: "" });
const exportButton = el("button", { id: "all-cases-export", disabled: "" });
const packButton = el("button", { id: "all-cases-pack", disabled: "", "aria-label": "SAVE REPORT PACK" });
const openButton = el("button", { id: "btn-all-cases" });
const closeButton = el("button", { id: "all-cases-close" });
const selectAll = el("input", { type: "checkbox", id: "all-cases-select-all", disabled: "" });
let current = payload.records.slice();
const opened = [], savedHtml = [], savedCsv = [], notified = [], announced = [], built = [];
const api = m.wireAllCases({
  dialog, tbody, emptyNote, exportButton, openButton, closeButton, selectAll, packButton,
  getCases: () => current.slice(),
  onOpen: (record, index) => { opened.push(record.case_name); },
  buildCaseReport: (record) => {
    const name = record && record.case_name;
    built.push(name);
    if (Object.prototype.hasOwnProperty.call(payload.reports, name)) return payload.reports[name];
    if (name === "unreadable-missing.json") throw new Error("Case not opened. No case text.");
    return "";
  },
  saveHtml: (html, filename) => savedHtml.push({ html, filename }),
  saveCsv: (csv, filename) => savedCsv.push({ csv, filename }),
  announce: (line) => announced.push(line),
  notify: (line, err) => notified.push([line, err]),
  today: () => "2026-12-23",
});
check(api, "wireAllCases returns a controller");
check(m.allCasesPackName("2026-12-23") === "pipememory-report-pack-2026-12-23.html", "pack file name has date");
check(/^pipememory-report-pack-\\d{4}-\\d{2}-\\d{2}\\.html$/.test(m.allCasesPackName("not a date")), "bad date is safe");
// Pack button is off with nothing ticked.
check(packButton.disabled === true, "pack button off at start");
check(packButton.textContent === "SAVE REPORT PACK", "off label: " + packButton.textContent);
check(packButton.getAttribute("aria-label") === "SAVE REPORT PACK", "off full name");
packButton.fire("click", { preventDefault() {} });
await new Promise((r) => setTimeout(r, 5));
check(savedHtml.length === 0 && built.length === 0, "off pack button does nothing");
check(selectAll.disabled === false && selectAll.checked === false, "tick-all ready and off");
const rowsOf = () => tbody.children;
check(rowsOf().length === payload.records.length, "one row per saved case");
check(rowsOf().every((tr) => tr.children.length === 6), "six data cells per row");
const pickOf = (tr) => tr.children[0].children[0].children[0];
const buttonOf = (tr) => tr.children[0].children[0].children[1];
const nameOf = (tr) => buttonOf(tr).textContent;
const cellText = (td) => {
  const wrap = td.children && td.children[0];
  const nameBtn = wrap && wrap.children && wrap.children[1];
  if (nameBtn && nameBtn.className === "all-cases-open") return nameBtn.textContent;
  return td.textContent;
};
const expectedTable = rowsOf().map((tr) => tr.children.map(cellText));
for (const tr of rowsOf()) {
  check(pickOf(tr).getAttribute("aria-label") === "Select case " + nameOf(tr), "tick box label: " + pickOf(tr).getAttribute("aria-label"));
}

// Row click still opens; a click on the tick box target does not open.
const firstRow = rowsOf()[0];
firstRow.fire("click", { target: pickOf(firstRow), preventDefault() {} });
check(opened.length === 0, "tick box click does not open case");
firstRow.fire("click", { target: firstRow.children[1], preventDefault() {} });
check(opened.length === 1 && opened[0] === payload.records[0].case_name, "rest of row opens its case");
openButton.fire("click", { preventDefault() {} });
check(dialog.open === true && rowsOf().length === payload.records.length, "panel opens again");
for (const tr of rowsOf()) {
  check(pickOf(tr).checked === false, "reopen clears ticks");
}
check(packButton.disabled === true, "pack off on reopen");

// Tick boxes change count and toggle the button; only ticked cases are picked.
const trByName = (name) => rowsOf().find((tr) => nameOf(tr) === name);
const tick = (name, on) => {
  const pick = pickOf(trByName(name));
  pick.checked = on;
  pick.fire("change", {});
};
tick("epa-lab.json", true);
check(packButton.disabled === false && packButton.textContent === "SAVE REPORT PACK (1)", "count 1: " + packButton.textContent);
check(packButton.getAttribute("aria-label") === "SAVE REPORT PACK (1)", "count 1 full name");
tick("epa-lab.json", false);
check(packButton.disabled === true && packButton.textContent === "SAVE REPORT PACK", "off after untick");
check(api.selected().length === 0, "no selected cases after untick");

// Tick-all selects every row and clears every row.
selectAll.checked = true;
selectAll.fire("change", {});
check(packButton.disabled === false && packButton.textContent === "SAVE REPORT PACK (5)", "tick-all count: " + packButton.textContent);
check(api.selected().length === 5 && rowsOf().every((tr) => pickOf(tr).checked === true), "tick-all ticks every row");
check(selectAll.checked === true && selectAll.indeterminate === false, "tick-all on");
selectAll.checked = false;
selectAll.fire("change", {});
check(packButton.disabled === true && packButton.textContent === "SAVE REPORT PACK", "tick-all off label");
check(api.selected().length === 0 && rowsOf().every((tr) => pickOf(tr).checked === false), "tick-all clears every row");

// Tick in reverse table order; the pack must still follow table order.
const chosen = ["epa-lab.json", "unreadable-missing.json", "field-mg-l.json", "north \\"deep\\" <well>.json"];
for (const name of chosen) tick(name, true);
check(packButton.textContent === "SAVE REPORT PACK (4)", "count 4: " + packButton.textContent);
check(selectAll.checked === false && selectAll.indeterminate === true, "tick-all shows mixed ticks");
check(api.selected().map((r) => r.case_name).join("|") ===
  ["north \\"deep\\" <well>.json", "field-mg-l.json", "unreadable-missing.json", "epa-lab.json"].join("|"),
  "selected cases stay in table order");

packButton.fire("click", { preventDefault() {} });
for (let i = 0; i < 100 && savedHtml.length === 0; i++) await new Promise((r) => setTimeout(r, 5));
check(savedHtml.length === 1, "one pack saved");
check(savedHtml[0].filename === "pipememory-report-pack-2026-12-23.html", "download name: " + savedHtml[0].filename);
check(built.join("|") === ["north \\"deep\\" <well>.json", "field-mg-l.json", "unreadable-missing.json", "epa-lab.json"].join("|"),
  "reports built in table order: " + built.join("|"));
check(built.length === 4, "one report attempt per ticked case");
check(notified.at(-1)[0] === "Report pack saved: pipememory-report-pack-2026-12-23.html" && notified.at(-1)[1] === false, "saved notice");
check(announced.at(-1) === "Report pack saved as pipememory-report-pack-2026-12-23.html.", "saved announcement");
check(packButton.disabled === false && packButton.textContent === "SAVE REPORT PACK (4)", "button back after save");
check(savedCsv.length === 0, "pack does not change CSV export");
console.log("__RESULT__" + JSON.stringify({ table: expectedTable, html: savedHtml[0].html, filename: savedHtml[0].filename }));
""".replace("__ALL_JS__", ALL_JS.as_uri()).replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
    out = _node(script)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    res = json.loads(marker[len("__RESULT__"):])
    pack = res["html"]

    assert res["filename"] == "pipememory-report-pack-2026-12-23.html"
    table = res["table"]
    table_rows = {row[0]: row for row in table}
    selected_names = [CUSTOM_NAME, FIELD_NAME, MISSING_NAME, EPA_NAME]
    assert [row[0] for row in table] == [CUSTOM_NAME, FIELD_NAME, MISSING_NAME, EPA_NAME, BAD_NAME]

    # Pack is a local, script-free document that can print each case on its own page.
    assert not re.search(r"<script\b", pack, re.I)
    assert not re.search(r"<(?:link|img|iframe|object|embed)\b", pack, re.I)
    assert not re.search(r"https?://", pack, re.I)
    assert not re.search(r"@import\b", pack, re.I)
    assert not re.search(r"<[^>]+\s(?:src|href)\s*=", pack, re.I)
    assert ".pack-cover { break-after: page; page-break-after: always; }" in pack
    assert ".pack-case { break-before: page; page-break-before: always; }" in pack
    assert "@media print" in pack

    # One cover page with the date, count, and the All cases table for ticked rows only.
    assert pack.count('<section class="pack-cover"') == 1
    pages = _pack_pages(pack)
    assert len(pages) == 4
    cover = pack[pack.index('<section class="pack-cover"'):pack.index(pages[0])]
    assert "<b>Date:</b> 2026-12-23" in cover
    assert "<b>Number of cases:</b> 4" in cover
    cover_headers = [_clean(h) for h in re.findall(r"<th scope=\"col\">(.*?)</th>", cover, re.S)]
    assert cover_headers == HEADER
    tbody = cover[cover.index("<tbody>"):cover.index("</tbody>")]
    cover_rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", tbody, re.S):
        cover_rows.append([_clean(c) for c in re.findall(r"<td>(.*?)</td>", tr, re.S)])
    assert cover_rows == [table_rows[name] for name in selected_names]
    assert len(cover_rows) == 4
    assert BAD_NAME not in pack
    assert "unreadable-bad.json" not in pack

    # One page per ticked case in table order, starting with a case name heading.
    headings = []
    for page in pages:
        assert re.match(r'<section class="pack-case(?: [^"]*)?" id="pack-case-\d+">\s*<h2 class="pack-case-name">', page)
        found = re.search(r'<h2 class="pack-case-name">(.*?)</h2>', page, re.S)
        assert found
        headings.append(_clean(found.group(1)))
    assert headings == selected_names

    # Each readable page holds that case's exact single saved report, word for word.
    for idx, name in enumerate((CUSTOM_NAME, FIELD_NAME, EPA_NAME)):
        page = pages[selected_names.index(name)]
        single = reports[name]
        single_main = re.search(r'<main class="sheet">[\s\S]*?</main>', single)
        assert single_main, name
        assert single_main.group(0) in page, name
        page_after_h2 = page.split("</h2>", 1)[1]
        assert _words(_visible_text(page_after_h2)) == _words(_visible_text(single_main.group(0))), name
        single_body = re.search(r"<body[^>]*>([\s\S]*?)</body>", single, re.I)
        assert single_body, name
        assert _words(_visible_text(page_after_h2)) == _words(_visible_text(single_body.group(1))), name

    # A bad case gets its own line and does not stop the other pages or the pack.
    bad_page = pages[selected_names.index(MISSING_NAME)]
    assert f'<h2 class="pack-case-name">{html_mod.escape(MISSING_NAME, quote=True)}</h2>' in bad_page
    assert f'<p class="pack-case-unreadable">{UNREADABLE}</p>' in bad_page
    assert "<main" not in bad_page
    assert _clean(re.search(r'<h2 class="pack-case-name">(.*?)</h2>', bad_page, re.S).group(1)) == MISSING_NAME


def test_report_pack_markup_css_wiring_and_doc_guards():
    html = HTML.read_text(encoding="utf-8")
    mod = ALL_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    changelog = CHANGELOG.read_text(encoding="utf-8")

    # Panel markup: pack button next to export, tick-all in the header, off by default.
    assert 'id="all-cases-export" type="button" disabled>EXPORT ALL CASES</button>' in html
    assert 'id="all-cases-pack" type="button" disabled aria-label="SAVE REPORT PACK" title="Save one report pack with the ticked cases">SAVE REPORT PACK</button>' in html
    assert html.index('id="all-cases-export"') < html.index('id="all-cases-pack"') < html.index('id="all-cases-empty"')
    assert 'id="all-cases-select-all" class="all-cases-check all-cases-select-all" aria-label="Select all cases" title="Select all cases" disabled' in html
    all_chunk = html[html.index('id="all-cases-dlg"'):html.index('id="tip"')]
    assert "http://" not in all_chunk and "https://" not in all_chunk
    assert "aria-live" not in all_chunk and 'role="status"' not in all_chunk

    # Module stays local and dependency-free; pack helpers and labels are exported.
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert not re.search(r"https?://", mod)
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon"):
        assert banned not in mod, banned
    for needle in (
        'export const ALL_CASES_PACK_TEXT = "SAVE REPORT PACK"',
        'export const ALL_CASES_PACK_PREFIX = "pipememory-report-pack-"',
        'export const ALL_CASES_UNREADABLE = "This case could not be read."',
        "export function allCasesPackName", "export function reportPackParts", "export function reportPackHtml",
        'setAttr(pick, "aria-label", `Select case ${row.case_name}`)',
        ".pack-case { break-before: page; page-break-before: always; }",
        ".pack-cover { break-after: page; page-break-after: always; }",
    ):
        assert needle in mod, needle

    # App wiring: tick-all, pack button, and the exact single-report payload after case open.
    for needle in (
        'selectAll: $("#all-cases-select-all")',
        'packButton: $("#all-cases-pack")',
        "buildCaseReport: (record) => savedCaseReportHtml(record)",
        "saveHtml: (html, filename) => downloadReportFile(html, filename)",
        "async function savedCaseReportHtml(record)",
        'api("/api/case/open", { text })',
        "state: c.results, data_file: null, sample: false",
        "case_build: c.saved_build || null, case_note: c.build_note || null",
        'c.scenario === "field" && c.inputs?.limit_unit === "mg/L"',
        "fetch(REPORT_FILE_URL",
    ):
        assert needle in js, needle
    report_fn = js[js.index("async function savedCaseReportHtml"):js.index("function casesExportLine")]
    assert "http://" not in report_fn and "https://" not in report_fn

    # CSS: tick boxes, focus, wrapping, mobile width, larger-text scale, print hide.
    for needle in (
        "dialog.all-cases-dlg", "table-layout: fixed", "overflow-wrap: anywhere",
        "word-break: break-word", "white-space: normal", "calc(100vw - 20px)",
        "var(--display-text-scale, 1)", ".all-cases-pick", ".all-cases-check",
        ".all-cases-select-all", ".all-cases-check:focus", ".all-cases-open:focus",
    ):
        assert needle in css, needle
    assert "#all-cases-dlg" in css[css.index("@media print"):]

    # Newest changelog entry lists the pack while older entries keep their words.
    first = next(line for line in changelog.splitlines() if line.startswith("- ") and "sorting and filters" in line)
    for needle in (
        "SAVE REPORT PACK", "SAVE REPORT PACK (3)", "Select case <case name>",
        "pipememory-report-pack-<date>.html", "This case could not be read.",
        "one page per ticked case", "word for word", "no script", "no new dependency and no outside request",
    ):
        assert needle in first, needle
    for forbidden in ("SAVE REPORT FILE", "LARGER TEXT", "HIGH CONTRAST"):
        assert forbidden not in first, forbidden
    assert "pipememory-report-" not in first.replace("pipememory-report-pack-<date>.html", "")
