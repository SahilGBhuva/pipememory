"""Import cases: read the Export all cases CSV back into saved cases with checks and safe defaults."""
from __future__ import annotations

import copy
import csv
import io
import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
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
CSV_COLUMNS = [
    "case_name", "pipe_material", "inner_radius_cm", "wall_thickness_cm", "detection_limit", "unit",
    "sample_days_count", "budget", "forecast_day", "sample_wait_hours",
    "fit_q05", "fit_q25", "fit_q50", "fit_q75", "fit_q95",
    "forecast_low", "forecast_high", "status", "saved_at", "note",
]


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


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


def _save_custom(body):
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
    saved = client.post("/api/case/save", json=dict(
        scenario="custom", inputs=inputs, options=options, results=analyzed.json(),
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _export_three():
    case_a = _save_custom(_body(material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
                                forecast_day=57, forecast_stagnation_hours=72, budget=0))
    case_b = _save_custom(_body(material="PEX", inner_radius_cm=0.603, wall_cm=0.190,
                                forecast_day=57, forecast_stagnation_hours=120, budget=1))
    case_c = _save_custom(_body(material="HDPE", inner_radius_cm=1.300, wall_cm=0.239,
                                forecast_day=57, forecast_stagnation_hours=336, budget=0))
    entries = [
        {"name": "alpha-line.json", "text": case_a["text"]},
        {"name": "beta-line.json", "text": case_b["text"]},
        {"name": "gamma-line.json", "text": case_c["text"]},
    ]
    exported = client.post("/api/cases/export", json={"cases": entries})
    assert exported.status_code == 200, exported.text
    return exported.text


def _write_csv(rows, fieldnames=CSV_COLUMNS):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def test_export_three_cases_import_round_trip_already_saved_and_bad_row():
    csv_text = _export_three()
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == 3
    assert list(rows[0].keys()) == CSV_COLUMNS
    assert [r["case_name"] for r in rows] == ["alpha-line.json", "beta-line.json", "gamma-line.json"]

    # Same file into an empty list: the same three cases with the same 19 values.
    first = client.post("/api/cases/import", json={"text": csv_text, "existing": []})
    assert first.status_code == 200, first.text
    first_data = first.json()
    assert first_data["summary"] == "3 cases imported, 0 skipped"
    assert first_data["cases"] == rows
    assert first_data["skipped"] == []
    assert first_data["filled"] == []

    # Import it again with those cases already saved: every row is skipped as already saved.
    existing = [{"case_name": c["case_name"], "saved_at": c["saved_at"]} for c in first_data["cases"]]
    again = client.post("/api/cases/import", json={"text": csv_text, "existing": existing})
    assert again.status_code == 200, again.text
    second = again.json()
    assert second["summary"] == "0 cases imported, 3 skipped"
    assert second["cases"] == []
    assert [s["reason"] for s in second["skipped"]] == ["already saved", "already saved", "already saved"]
    assert [s["case_name"] for s in second["skipped"]] == ["alpha-line.json", "beta-line.json", "gamma-line.json"]
    assert [s["row"] for s in second["skipped"]] == [2, 3, 4]

    # One bad row: keep the two good rows and give the skip line with the reason.
    parsed = list(csv.DictReader(io.StringIO(csv_text)))
    for row in parsed:
        if row["case_name"] == "beta-line.json":
            row["inner_radius_cm"] = "9.0"  # outside the allowed 0.3..3.0 cm
    bad_csv = _write_csv(parsed)
    mixed = client.post("/api/cases/import", json={"text": bad_csv, "existing": []})
    assert mixed.status_code == 200, mixed.text
    mixed_data = mixed.json()
    assert mixed_data["summary"] == "2 cases imported, 1 skipped"
    assert [c["case_name"] for c in mixed_data["cases"]] == ["alpha-line.json", "gamma-line.json"]
    assert mixed_data["cases"][0] == rows[0] and mixed_data["cases"][1] == rows[2]
    assert len(mixed_data["skipped"]) == 1
    skip = mixed_data["skipped"][0]
    assert skip["row"] == 3 and skip["case_name"] == "beta-line.json"
    assert "Inner radius" in skip["reason"] and "0.3" in skip["reason"] and "3" in skip["reason"]


def test_import_fills_a_missing_column_with_a_safe_default_and_names_it():
    csv_text = _export_three()
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    for row in rows:
        row.pop("saved_at")
        row.pop("status")
    fields = [c for c in CSV_COLUMNS if c not in ("saved_at", "status")]
    missing_csv = _write_csv(rows, fieldnames=fields)
    res = client.post("/api/cases/import", json={"text": missing_csv, "existing": []})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["summary"] == "3 cases imported, 0 skipped"
    assert data["filled"] == [
        {"column": "status", "default": "unknown"},
        {"column": "saved_at", "default": "(empty)"},
    ]
    assert all(c["status"] == "unknown" and c["saved_at"] == "" for c in data["cases"])
    # Every other column keeps the exported value.
    original = list(csv.DictReader(io.StringIO(csv_text)))
    for got, want in zip(data["cases"], original):
        for col in fields:
            assert got[col] == want[col], col

    # A CSV with no export column at all is refused and nothing is added.
    bad = client.post("/api/cases/import", json={"text": "a,b\n1,2\n", "existing": []})
    assert bad.status_code == 422
    assert "not a PIPEMEMORY export CSV" in bad.json()["detail"]
    empty = client.post("/api/cases/import", json={"text": "   ", "existing": []})
    assert empty.status_code == 422 and "empty" in empty.json()["detail"].lower()


def test_import_rows_follow_typed_case_rules_and_add_no_half_case():
    csv_text = _export_three()
    base = list(csv.DictReader(io.StringIO(csv_text)))[0]
    changes = [
        ("wall-zero", {"wall_thickness_cm": "0.0"}, "Wall thickness"),
        ("budget-eleven", {"budget": "11"}, "Lab budget"),
        ("wait-zero", {"sample_wait_hours": "0"}, "Sample wait"),
        ("pvc-pipe", {"pipe_material": "PVC"}, "Pipe material"),
        ("bad-dl", {"detection_limit": "-1"}, "Detection limit"),
        ("bad-fit", {"fit_q50": "abc"}, "Fit q50"),
        ("bad-days", {"sample_days_count": "0"}, "Sample days count"),
    ]
    rows = []
    for i, (name, change, _) in enumerate(changes):
        row = dict(base)
        row["case_name"] = f"{name}.json"
        row["saved_at"] = f"2026-12-20T10:00:{i:02d}Z"
        row.update(change)
        rows.append(row)
    res = client.post("/api/cases/import", json={"text": _write_csv(rows), "existing": []})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["summary"] == f"0 cases imported, {len(changes)} skipped"
    assert data["cases"] == []
    assert len(data["skipped"]) == len(changes)
    for i, (name, _, label) in enumerate(changes):
        skip = data["skipped"][i]
        assert skip["row"] == i + 2 and skip["case_name"] == f"{name}.json"
        assert skip["reason"].startswith(label), (name, skip["reason"])
        assert "already saved" not in skip["reason"]

    # Duplicate inside one file: first row kept, second row skipped as already saved.
    dup_rows = [dict(base), dict(base)]
    res_dup = client.post("/api/cases/import", json={"text": _write_csv(dup_rows), "existing": []})
    dup = res_dup.json()
    assert dup["summary"] == "1 case imported, 1 skipped"
    assert len(dup["cases"]) == 1 and dup["skipped"][0]["reason"] == "already saved"


def test_import_button_dialog_keyboard_and_saved_cases_list():
    html = HTML.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    mod = IMPORT_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    # Button sits right beside Export all cases, keeps its clear text, and has a named CSV picker.
    assert html.index('id="btn-export-cases"') < html.index('id="btn-import-cases"') < html.index('id="btn-export"')
    assert '>Export all cases</button>' in html and '>Import cases</button>' in html
    assert 'id="cases-import-file" accept=".csv,text/csv" hidden aria-label="Choose a case CSV file to import"' in html
    assert 'id="cases-import-dlg" class="help-dlg import-dlg" aria-labelledby="cases-import-h" tabindex="-1"' in html
    assert 'id="cases-import-summary" role="status" aria-live="polite"' in html
    assert 'id="cases-import-close"' in html and ">Close</button>" in html
    assert 'id="cases-import-skipped-wrap"' in html and 'id="cases-saved-list"' in html
    assert 'from "./cases_import.js"' in js and "wireImportCases({" in js
    assert 'fetch(IMPORT_URL' in js and 'IMPORT_URL = "/api/cases/import"' in mod
    assert not __import__("re").search(r"https?://", mod)
    assert not __import__("re").search(r"(?m)^\s*import\s", mod), "no dependency in cases_import.js"
    assert ".import-dlg" in css and "dialog.import-dlg" in css
    assert "#cases-import-dlg" in css[css.index("@media print"):]

    # The print report is unchanged: no import controls or list in it.
    r = S.custom_analyze(ROWS, inner_radius_cm=0.95, wall_cm=0.22, forecast_day=40,
                         flush_log_confirmed=True, budget=1)
    page = RPT.print_report_html(r, generated="2026-12-20", build="abc1234")
    for needle in ("Import cases", "cases-import", "cases-saved-list", "import-dlg"):
        assert needle not in page, needle

    # Fake-DOM walk: picker click, result panel, one line, skipped reasons, saved list,
    # second import passes existing keys, Escape closes back to the button.
    script = f"""
const m = await import({json.dumps(IMPORT_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const store = new Map();
const storage = {{ getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) }};
class El {{
  constructor(tag, attrs = {{}}, doc = null) {{
    this.tag = tag.toLowerCase(); this.attrs = {{ ...attrs }}; this.ownerDocument = doc;
    this.hidden = "hidden" in attrs; this.listeners = {{}}; this.children = []; this.parent = null;
    this.textContent = ""; this.className = ""; this.value = ""; this.files = []; this._open = "open" in attrs;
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
}}
const doc = {{
  activeElement: null,
  createElement(tag) {{ return new El(tag, {{}}, doc); }},
}};
const el = (tag, attrs = {{}}) => new El(tag, attrs, doc);
const dialog = el("dialog", {{ id: "cases-import-dlg" }});
dialog.showModal = () => {{ dialog.open = true; }};
dialog.close = () => {{ dialog.open = false; dialog.fire("close", {{}}); }};
const summary = el("p"), note = el("p", {{ hidden: "" }}), filled = el("p", {{ hidden: "" }});
const skipped = el("ul"), skippedWrap = el("div", {{ hidden: "" }});
const savedList = el("ul"), savedCount = el("span"), emptyNote = el("p", {{ hidden: "" }});
const closeButton = el("button"), openButton = el("button"), fileInput = el("input");
const announced = [], notified = [], existingSeen = [];
const caseAlpha = {{
  case_name: "alpha-line.json", pipe_material: "HDPE", inner_radius_cm: "1.028", wall_thickness_cm: "0.308",
  detection_limit: "0.5", unit: "µg/L", sample_days_count: "4", budget: "0", forecast_day: "57",
  sample_wait_hours: "72", fit_q05: "1", fit_q25: "2", fit_q50: "3", fit_q75: "4", fit_q95: "5",
  forecast_low: "1", forecast_high: "5", status: "pass", saved_at: "2026-12-20T10:00:00Z",
}};
const caseBeta = {{ ...caseAlpha, case_name: "beta-line.json", saved_at: "2026-12-20T10:00:01Z" }};
const replies = [
  {{ cases: [caseAlpha, caseBeta], skipped: [], filled: [{{ column: "saved_at", default: "(empty)" }}],
     summary: "2 cases imported, 0 skipped" }},
  {{ cases: [], skipped: [
       {{ row: 2, case_name: "alpha-line.json", reason: "already saved" }},
       {{ row: 3, case_name: "beta-line.json", reason: "already saved" }}],
     filled: [], summary: "0 cases imported, 2 skipped" }},
];
let failNext = false;
const requestImport = async (text, existing) => {{
  existingSeen.push(existing);
  if (failNext) throw new Error("The file is not a PIPEMEMORY export CSV: it has none of the export columns.");
  return replies.shift();
}};
const api = m.wireImportCases({{
  dialog, summary, note, filled, skipped, skippedWrap, savedList, savedCount, emptyNote,
  closeButton, openButton, fileInput, storage,
  announce: (line) => announced.push(line), notify: (line, err) => notified.push([line, err]), requestImport,
}});
check(api, "wireImportCases returns a controller");
check(savedCount.textContent === "0" && savedList.children.length === 0 && emptyNote.hidden === false,
      "starts with an empty saved-case list");
openButton.fire("click", {{ preventDefault() {{}} }});
check(fileInput.clicked === 1 && fileInput.value === "", "Import cases opens the CSV picker");
const file = {{ text: async () => "case_name,pipe_material\\nalpha-line.json,HDPE\\n" }};
fileInput.files = [file];
fileInput.fire("change", {{}});
await new Promise((r) => setTimeout(r, 20));
check(dialog.open === true, "result panel opens after the file is read");
check(summary.textContent === "2 cases imported, 0 skipped", "short summary line");
check(announced.includes("2 cases imported, 0 skipped"), "summary announced");
check(filled.hidden === false && filled.textContent === "Filled in missing columns: saved_at = (empty).",
      "missing column named");
check(skippedWrap.hidden === true, "no skipped list when none are skipped");
check(savedCount.textContent === "2" && savedList.children.length === 2 && emptyNote.hidden === true,
      "two saved cases listed");
const cardText = savedList.children[0].children.map((n) => n.textContent).join(" | ");
for (const needle of ("alpha-line.json", "2026-12-20T10:00:00Z", "1.028", "0.308", "57", "72", "µg/L", "pass")) {{
  check(cardText.includes(needle), "saved card shows " + needle);
}}
check(existingSeen[0].length === 0, "first import sends an empty existing list");
check(JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 2, "saved cases stay on this device");
fileInput.files = [file];
fileInput.fire("change", {{}});
await new Promise((r) => setTimeout(r, 20));
check(existingSeen[1].length === 2 && existingSeen[1][0].case_name === "alpha-line.json",
      "second import sends the saved name and time");
check(summary.textContent === "0 cases imported, 2 skipped", "second import summary");
check(skippedWrap.hidden === false && skipped.children.length === 2, "one line per skipped row");
const skipText = skipped.children.map((n) => n.textContent).join(" | ");
check(skipText.includes("Row 2 (alpha-line.json): already saved"), "already saved line");
check(skipText.includes("Row 3 (beta-line.json): already saved"), "already saved line 2");
check(savedList.children.length === 2 && JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 2,
      "pressing Import twice does not double the list");
check(notified.some(([line, err]) => line === "0 cases imported, 2 skipped" && err === true), "toast shows skips");
dialog.fire("keydown", {{ key: "Escape", preventDefault() {{}} }});
check(dialog.open === false && doc.activeElement === openButton, "Escape closes and returns focus to Import cases");
failNext = true;
fileInput.files = [{{ text: async () => "a,b\\n1,2\\n" }}];
fileInput.fire("change", {{}});
await new Promise((r) => setTimeout(r, 20));
check(dialog.open === true && summary.textContent.startsWith("Import failed: The file is not a PIPEMEMORY export CSV"),
      "failed import shows one plain error line");
check(summary.className.includes("fail") && savedList.children.length === 2, "failed import changes nothing");
check(m.savedCaseLines(caseAlpha)[0] === "alpha-line.json", "savedCaseLines plain first line");
check(m.filledColumnsLine([{{ column: "status", default: "unknown" }}]) === "Filled in missing columns: status = unknown.",
      "filled line wording");
console.log("import cases checks passed");
"""
    out = _node(script)
    assert "import cases checks passed" in out
