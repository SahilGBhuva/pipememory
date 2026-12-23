"""First-run walk fixes: the header Saved cases button opens the existing saved-cases panel."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "web" / "app.html"
APP_JS = ROOT / "web" / "js" / "app.js"
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
README = ROOT / "README.md"
DOCS = ROOT / "docs" / "Using PipeMemory.md"
client = TestClient(A.app)


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_saved_cases_header_button_opens_panel_without_csv_and_returns_focus():
    html = client.get("/app").text
    assert '<button class="btn" id="btn-saved-cases" aria-haspopup="dialog" aria-controls="cases-import-dlg"' in html
    assert '>Saved cases</button>' in html
    assert html.index('id="btn-save-case"') < html.index('id="btn-saved-cases"') < html.index('id="btn-compare"')
    # The existing Import cases CSV picker stays in place.
    assert 'id="btn-import-cases"' in html and '>Import cases</button>' in html
    assert 'id="cases-import-file" accept=".csv,text/csv" hidden aria-label="Choose a case CSV file to import"' in html
    assert 'Press <strong>Saved cases</strong> in the header' in html

    js = APP_JS.read_text(encoding="utf-8")
    assert 'savedButton: $("#btn-saved-cases")' in js and "wireImportCases({" in js
    assert "savedButton" in IMPORT_JS.read_text(encoding="utf-8")
    assert "openDialog(savedButton)" in IMPORT_JS.read_text(encoding="utf-8")
    for path in (README, DOCS):
        text = path.read_text(encoding="utf-8")
        assert "**Saved cases** in the header" in text, path.name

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
const doc = {{ activeElement: null, createElement(tag) {{ return new El(tag, {{}}, doc); }} }};
const el = (tag, attrs = {{}}) => new El(tag, attrs, doc);
const dialog = el("dialog", {{ id: "cases-import-dlg" }});
dialog.showModal = () => {{ dialog.open = true; }};
dialog.close = () => {{ dialog.open = false; dialog.fire("close", {{}}); }};
const summary = el("p"), note = el("p", {{ hidden: "" }}), filled = el("p", {{ hidden: "" }});
const skipped = el("ul"), skippedWrap = el("div", {{ hidden: "" }});
const savedList = el("ul"), savedCount = el("span"), emptyNote = el("p", {{ hidden: "" }});
const closeButton = el("button"), openButton = el("button", {{ id: "btn-import-cases" }});
const savedButton = el("button", {{ id: "btn-saved-cases" }});
const fileInput = el("input");
const caseAlpha = {{
  case_name: "alpha-line.json", pipe_material: "HDPE", inner_radius_cm: "1.028", wall_thickness_cm: "0.308",
  detection_limit: "0.5", unit: "µg/L", sample_days_count: "4", budget: "0", forecast_day: "57",
  sample_wait_hours: "72", fit_q05: "1", fit_q25: "2", fit_q50: "3", fit_q75: "4", fit_q95: "5",
  forecast_low: "1", forecast_high: "5", status: "pass", saved_at: "2026-12-20T10:00:00Z",
}};
const api = m.wireImportCases({{
  dialog, summary, note, filled, skipped, skippedWrap, savedList, savedCount, emptyNote,
  closeButton, openButton, savedButton, fileInput, storage,
  announce: () => {{}}, notify: () => {{}},
  requestImport: async () => ({{ cases: [caseAlpha], skipped: [], filled: [], summary: "1 case imported, 0 skipped" }}),
}});
check(api, "wireImportCases returns a controller");
check(dialog.open === false && doc.activeElement === null, "panel starts closed");
savedButton.fire("click", {{ preventDefault() {{}} }});
check(dialog.open === true && doc.activeElement === dialog, "Saved cases opens the panel with focus on it");
check(!fileInput.clicked, "Saved cases does not open the CSV picker");
dialog.fire("keydown", {{ key: "Escape", preventDefault() {{}} }});
check(dialog.open === false && doc.activeElement === savedButton, "Escape returns focus to Saved cases");
openButton.fire("click", {{ preventDefault() {{}} }});
check(fileInput.clicked === 1 && fileInput.value === "", "Import cases still opens the CSV picker");
fileInput.files = [{{ text: async () => "case_name,pipe_material\\nalpha-line.json,HDPE\\n" }}];
fileInput.fire("change", {{}});
await new Promise((r) => setTimeout(r, 30));
check(dialog.open === true && savedCount.textContent === "1", "CSV import still opens the panel and lists the case");
dialog.fire("keydown", {{ key: "Escape", preventDefault() {{}} }});
check(dialog.open === false && doc.activeElement === openButton, "Escape after CSV import returns focus to Import cases");
console.log(JSON.stringify({{ ok: true }}));
"""
    assert json.loads(_node(script))["ok"] is True
