"""Saved-case delete: inline confirm, cancel, Tab away/click elsewhere, undo, export row drop and blocked storage."""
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
from webapp import report as RPT

ROOT = Path(__file__).resolve().parents[1]
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]
EXPECTED_HEADER = [
    "case_name", "pipe_material", "inner_radius_cm", "wall_thickness_cm", "detection_limit", "unit",
    "sample_days_count", "budget", "forecast_day", "sample_wait_hours",
    "fit_q05", "fit_q25", "fit_q50", "fit_q75", "fit_q95",
    "forecast_low", "forecast_high", "status", "saved_at", "note",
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


def _export_rows(records):
    entries = [{"name": c["case_name"], "text": c["case_text"], "note": c.get("note", "")} for c in records]
    response = client.post("/api/cases/export", json={"cases": entries})
    assert response.status_code == 200, response.text
    rows = list(csv.DictReader(io.StringIO(response.text)))
    return rows, list(csv.reader(io.StringIO(response.text)))[0]


def test_saved_case_delete_confirm_cancel_undo_export_and_blocked_storage():
    alpha = _save_custom("first sample alpha", inner_radius_cm=1.028, wall_cm=0.308)
    beta = _save_custom("second sample beta", inner_radius_cm=0.603, wall_cm=0.190, forecast_stagnation_hours=120)
    gamma = _save_custom("third sample gamma", inner_radius_cm=1.300, wall_cm=0.239, budget=1)
    alpha_rec = {**alpha["saved_case"], "case_name": "alpha-line.json", "note": "first sample alpha", "case_text": alpha["text"]}
    beta_rec = {**beta["saved_case"], "case_name": "beta-line.json", "note": "second sample beta", "case_text": beta["text"]}
    gamma_rec = {**gamma["saved_case"], "case_name": "gamma-line.json", "note": "third sample gamma", "case_text": gamma["text"]}

    baseline_rows, baseline_header = _export_rows([alpha_rec, beta_rec, gamma_rec])
    assert baseline_header == EXPECTED_HEADER
    assert [r["case_name"] for r in baseline_rows] == ["alpha-line.json", "beta-line.json", "gamma-line.json"]

    script = r"""
const m = await import("__IMPORT_URL__");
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
    this.type = "";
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
  removeChild(k) { const i = this.children.indexOf(k); if (i >= 0) { this.children.splice(i, 1); k.parent = null; } return k; }
  replaceChildren(...kids) { this.children = []; for (const k of kids) this.appendChild(k); }
  remove() { if (this.parent) this.parent.removeChild(this); }
  contains(node) { if (!node) return false; if (node === this) return true; return this.children.some((c) => c.contains(node)); }
  click() { this.clicked = (this.clicked || 0) + 1; }
  async text() { return this._text || ""; }
}
const doc = { activeElement: null, createElement(tag) { return new El(tag, {}, doc); } };
const el = (tag, attrs = {}) => new El(tag, attrs, doc);
const all = (node, out = []) => { for (const c of node.children) { out.push(c); all(c, out); } return out; };
const byClass = (node, cls) => all(node).find((n) => String(n.className).split(/\s+/).includes(cls));
const byId = (node, id) => all(node).find((n) => n.attrs.id === id);
const dialog = el("dialog", { id: "cases-import-dlg" });
dialog.showModal = () => { dialog.open = true; };
dialog.close = () => { dialog.open = false; dialog.fire("close", {}); };
const summary = el("p"), note = el("p", { hidden: "" }), filled = el("p", { hidden: "" });
const skipped = el("ul"), skippedWrap = el("div", { hidden: "" });
const savedList = el("ul", { id: "cases-saved-list" }), savedCount = el("span"), emptyNote = el("p", { hidden: "hidden" });
const searchInput = el("input"), searchCount = el("p"), clearButton = el("button"), noMatch = el("p", { hidden: "hidden" });
const closeButton = el("button"), openButton = el("button"), fileInput = el("input");
const announced = [], notified = [];
const api = m.wireImportCases({
  dialog, summary, note, filled, skipped, skippedWrap, savedList, savedCount, emptyNote,
  searchInput, searchCount, clearButton, noMatch, closeButton, openButton, fileInput, storage,
  announce: (line) => announced.push(line), notify: (line, err) => notified.push([line, err]),
  requestImport: async () => ({ cases: [], skipped: [], filled: [], summary: "0 cases imported, 0 skipped" }),
});
const click = (node) => node.fire("click", { preventDefault() {}, stopPropagation() {} });
const names = () => api.saved().map((c) => c.case_name);

const alpha = __ALPHA__;
const beta = __BETA__;
const gamma = __GAMMA__;
const betaBefore = JSON.stringify(beta);
api.addSavedCase(alpha);
api.addSavedCase(beta);
api.addSavedCase(gamma);
check(savedCount.textContent === "3" && savedList.children.length === 3, "three cases listed");
for (const card of savedList.children) {
  const del = byClass(card, "import-case-delete");
  const edit = byClass(card, "import-case-edit");
  check(del && del.textContent === "DELETE" && del.type === "button", "DELETE action on each case");
  check(edit && edit.textContent === "EDIT NOTE", "EDIT NOTE stays on each case");
}

// CANCEL keeps the case, removes the prompt and returns focus to DELETE; one announcement on ask.
let before = announced.length;
click(byClass(savedList.children[1], "import-case-delete"));
let betaCard = savedList.children[1];
let confirm = byClass(betaCard, "case-delete-confirm");
check(confirm && byClass(betaCard, "case-delete-question").textContent === "Delete this case?", "inline question shown");
check(byClass(betaCard, "import-case-delete-yes").textContent === "YES, DELETE", "YES, DELETE button");
check(byClass(betaCard, "import-case-delete-cancel").textContent === "CANCEL", "CANCEL button");
check(names().join(",") === "alpha-line.json,beta-line.json,gamma-line.json", "ask removes nothing");
check(JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 3, "ask leaves stored cases alone");
check(announced.length === before + 1 && announced.at(-1) === "Delete this case?", "one announcement on ask");
check(doc.activeElement === confirm, "focus moves to the inline prompt");
check(byClass(betaCard, "import-case-delete-yes").type === "button" && byClass(betaCard, "import-case-delete-cancel").type === "button",
      "confirm and cancel are native buttons");
click(byClass(betaCard, "import-case-delete-cancel"));
check(!byClass(savedList.children[1], "case-delete-confirm"), "CANCEL closes inline prompt");
check(names().join(",") === "alpha-line.json,beta-line.json,gamma-line.json", "CANCEL keeps the case");
check(announced.length === before + 1, "CANCEL does not add an announcement");
check(doc.activeElement === byClass(savedList.children[1], "import-case-delete"), "CANCEL returns focus to DELETE");

// Moving focus out of the row (Tab away) keeps the case.
before = announced.length;
click(byClass(savedList.children[1], "import-case-delete"));
check(byClass(savedList.children[1], "case-delete-confirm"), "prompt reopens");
doc.activeElement = closeButton;
savedList.fire("focusout", { relatedTarget: closeButton });
await new Promise((r) => setTimeout(r, 20));
check(!byClass(savedList.children[1], "case-delete-confirm"), "Tab away closes inline prompt");
check(names().length === 3 && JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 3, "Tab away keeps the case");
check(announced.length === before + 1 && announced.at(-1) === "Delete this case?", "Tab away adds no announcement");

// Clicking elsewhere keeps the case.
before = announced.length;
click(byClass(savedList.children[1], "import-case-delete"));
const confirmClickAway = byClass(savedList.children[1], "case-delete-confirm");
check(confirmClickAway, "prompt opens before click-away");
dialog.fire("click", { target: summary });
check(!confirmClickAway.parent && !byClass(savedList.children[1], "case-delete-confirm"), "clicking elsewhere closes prompt");
check(names().length === 3 && JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 3, "clicking elsewhere keeps the case");
check(announced.length === before + 1, "clicking elsewhere adds no announcement");

// Closing the dialog with an inline prompt open clears the prompt on reopen and keeps the case.
doc.activeElement = closeButton;
click(byClass(savedList.children[1], "import-case-delete"));
check(byClass(savedList.children[1], "case-delete-confirm"), "prompt opens before close");
api.close();
check(!byClass(savedList.children[1], "case-delete-confirm"), "close removes inline prompt from the list");
check(names().length === 3 && JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 3, "close keeps the case");
api.open();
check(!byClass(savedList.children[1], "case-delete-confirm"), "reopen shows no stale prompt");
check(savedList.children.length === 3, "reopen shows all three cases");
api.close();

// Search text stays unchanged while confirming, deleting and undoing.
searchInput.value = "beta";
searchInput.fire("input", {});
check(api.filtered().length === 1 && api.filtered()[0].case_name === "beta-line.json", "search finds beta");
const betaCardFiltered = savedList.children[0];
const beforeDeleteAnn = announced.length;
click(byClass(betaCardFiltered, "import-case-delete"));
check(byClass(savedList.children[0], "case-delete-confirm"), "confirm shown while searching");
check(announced.length === beforeDeleteAnn + 1 && announced.at(-1) === "Delete this case?", "one ask announcement");
const beforeConfirmAnn = announced.length;
click(byClass(savedList.children[0], "import-case-delete-yes"));
const remaining = api.saved().map((c) => ({ ...c }));
check(remaining.map((c) => c.case_name).join(",") === "alpha-line.json,gamma-line.json", "only beta removed");
check(JSON.parse(store.get(m.SAVED_CASES_KEY)).map((c) => c.case_name).join(",") === "alpha-line.json,gamma-line.json", "storage has two cases");
check(searchInput.value === "beta" && api.query() === "beta", "search text unchanged by delete");
check(savedCount.textContent === "2" && searchCount.textContent === "Showing 0 of 2 cases", "counts updated");
check(noMatch.hidden === false && noMatch.textContent === "No case matches that.", "no-match line still works");
check(emptyNote.hidden === true, "empty note hidden while undo line is shown");
const undoLine = savedList.children[0];
check(undoLine && undoLine.className.includes("case-delete-undo-line"), "top line is the undo line");
check(byClass(undoLine, "case-delete-msg").textContent === "Case deleted.", "Case deleted. line");
const undoBtn = byClass(undoLine, "case-delete-undo");
check(undoBtn && undoBtn.textContent === "UNDO" && undoBtn.type === "button", "UNDO button at top of list");
check(announced.length === beforeConfirmAnn + 1, "one delete announcement");
check(announced.at(-1) === "Case deleted.", "delete announcement text");
check(doc.activeElement === savedList, "focus returns to the list after delete");
check(!savedList.children.some((c) => String(c.textContent).includes("second sample beta")), "deleted note gone from list");

// UNDO puts the same case back at its original index with its note, name, numbers and settings.
const beforeUndoAnn = announced.length;
click(undoBtn);
const restored = api.saved().map((c) => ({ ...c }));
check(restored.map((c) => c.case_name).join(",") === "alpha-line.json,beta-line.json,gamma-line.json", "undo restores original place");
check(JSON.stringify(restored[1]) === betaBefore, "undo restores exact record including note and case text");
check(JSON.parse(store.get(m.SAVED_CASES_KEY))[1].case_name === "beta-line.json", "undo stores restored case in place");
check(JSON.parse(store.get(m.SAVED_CASES_KEY))[1].note === "second sample beta", "undo stores note");
check(!savedList.children.some((c) => String(c.className).includes("case-delete-undo-line")), "undo line disappears");
check(savedList.children.length === 1 && byClass(savedList.children[0], "import-case-name").textContent === "beta-line.json", "filtered list shows restored case");
check(searchInput.value === "beta" && api.query() === "beta", "search text unchanged by undo");
check(searchCount.textContent === "Showing 1 of 3 cases", "counts restored");
check(announced.length === beforeUndoAnn + 1, "one undo announcement");
check(announced.at(-1) === "Case restored.", "undo announcement text");
check(doc.activeElement === savedList, "focus returns to the list after undo");
click(clearButton);
check(savedList.children.length === 3 && api.filtered().length === 3, "Clear shows all cases again");

// Another delete replaces the earlier undo; UNDO restores only the latest deleted case.
click(byClass(savedList.children[2], "import-case-delete"));
click(byClass(savedList.children[2], "import-case-delete-yes"));
check(names().join(",") === "alpha-line.json,beta-line.json", "gamma deleted");
click(byClass(savedList.children[1], "import-case-delete"));
click(byClass(savedList.children[1], "import-case-delete-yes"));
check(names().join(",") === "beta-line.json", "alpha deleted after gamma");
check(savedList.children.filter((c) => String(c.className).includes("case-delete-undo-line")).length === 1, "only one undo line");
click(byClass(savedList.children[0], "case-delete-undo"));
check(names().join(",") === "alpha-line.json,beta-line.json", "latest undo restores alpha only");
check(!names().includes("gamma-line.json"), "older deleted gamma stays gone");

// Blocked storage: keep the list as it was and show the one-line message.
const blockedBefore = JSON.stringify(api.saved());
const storedBefore = store.get(m.SAVED_CASES_KEY);
blockWrites = true;
const beforeBlockedAnn = announced.length;
click(byClass(savedList.children[1], "import-case-delete"));
click(byClass(savedList.children[1], "import-case-delete-yes"));
const errorLine = savedList.children[0];
check(errorLine && errorLine.className.includes("case-delete-error") && errorLine.textContent === "The case could not be deleted.",
      "blocked storage shows the one-line message");
check(JSON.stringify(api.saved()) === blockedBefore && api.saved().length === 2, "blocked storage keeps the list as it was");
check(store.get(m.SAVED_CASES_KEY) === storedBefore, "blocked storage writes nothing");
check(!savedList.children.some((c) => String(c.className).includes("case-delete-confirm")), "blocked storage closes prompt");
check(announced.length === beforeBlockedAnn + 2, "ask then one error announcement");
check(announced.at(-1) === "The case could not be deleted.", "blocked storage announces the message");
check(notified.some(([line, err]) => line === "The case could not be deleted." && err === true), "blocked storage shows the error line");
check(savedList.children.slice(1).map((c) => byClass(c, "import-case-name").textContent).join(",") === "alpha-line.json,beta-line.json",
      "both remaining cards stay");
blockWrites = false;

console.log("__RESULT__" + JSON.stringify({ remaining, restored, blocked: api.saved(), betaBefore }));
"""
    script = (script.replace("__IMPORT_URL__", IMPORT_JS.as_uri())
              .replace("__ALPHA__", json.dumps(alpha_rec))
              .replace("__BETA__", json.dumps(beta_rec))
              .replace("__GAMMA__", json.dumps(gamma_rec)))
    out = _node(script)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    data = json.loads(marker[len("__RESULT__"):])

    # After delete, export has one fewer row and no deleted case.
    assert [c["case_name"] for c in data["remaining"]] == ["alpha-line.json", "gamma-line.json"]
    after_rows, after_header = _export_rows(data["remaining"])
    assert after_header == EXPECTED_HEADER
    assert len(after_rows) == len(baseline_rows) - 1 == 2
    assert [r["case_name"] for r in after_rows] == ["alpha-line.json", "gamma-line.json"]
    assert "beta-line.json" not in [r["case_name"] for r in after_rows]
    assert after_rows[0]["note"] == "first sample alpha" and after_rows[1]["note"] == "third sample gamma"
    assert after_rows[0]["inner_radius_cm"] == "1.028" and after_rows[1]["inner_radius_cm"] == "1.3"

    # Undo restores the exact record and the export holds all three cases again in the same order.
    assert [c["case_name"] for c in data["restored"]] == ["alpha-line.json", "beta-line.json", "gamma-line.json"]
    assert data["restored"][1] == beta_rec
    assert json.loads(data["betaBefore"]) == beta_rec
    assert data["restored"][1]["note"] == "second sample beta"
    assert data["restored"][1]["case_text"] == beta["text"]
    undo_rows, undo_header = _export_rows(data["restored"])
    assert undo_header == EXPECTED_HEADER
    assert [r["case_name"] for r in undo_rows] == ["alpha-line.json", "beta-line.json", "gamma-line.json"]
    assert len(undo_rows) == len(baseline_rows) == 3
    assert undo_rows[1]["note"] == "second sample beta"


def test_saved_case_delete_markup_css_wiring_and_changelog_are_local():
    html = HTML.read_text(encoding="utf-8")
    mod = IMPORT_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    # Saved list can take programmatic focus and keeps its accessible name.
    assert 'id="cases-saved-list" aria-label="Saved cases" tabindex="-1"' in html
    assert 'id="cases-search"' in html and html.index('id="cases-search"') < html.index('id="cases-saved-list"')

    # Labels and 10-second undo constant are defined locally, with no request or dependency.
    assert 'DELETE_ACTION_TEXT = "DELETE"' in mod
    assert 'DELETE_CONFIRM_LINE = "Delete this case?"' in mod
    assert 'DELETE_YES_TEXT = "YES, DELETE"' in mod and 'DELETE_CANCEL_TEXT = "CANCEL"' in mod
    assert 'DELETE_UNDO_TEXT = "UNDO"' in mod and 'CASE_DELETED_LINE = "Case deleted."' in mod
    assert 'CASE_DELETED_FAIL = "The case could not be deleted."' in mod
    assert "CASE_UNDO_MS = 10000" in mod
    assert "writeSavedCases(storage, next)" in mod and "The case could not be deleted." in mod
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in cases_import.js"
    assert "fetch(" not in mod and "XMLHttpRequest" not in mod and "new Image" not in mod
    assert "window.open" not in mod and "window.print" not in mod

    # Existing wiring still passes storage, announce and notify; export stays file-picker based and untouched.
    assert "wireImportCases({" in js and "storage: customSetupStorage()" in js
    assert "announce," in js and "notify: (line, isError) => toast(line, isError)" in js
    assert "const localSaved = importCases?.saved?.() ?? [];" in js
    assert 'fetch("/api/cases/export"' in js and 'id="cases-files"' in html
    assert "getFilteredCases: () => (importCases ? importCases.runEntries() : null)" in js
    assert 'fetch(IMPORT_URL' in js and 'IMPORT_URL = "/api/cases/import"' in mod
    assert "savedCaseNote(local)" in js

    # CSS: inline confirm and top line wrap inside the dialog, error line, focus target, high contrast border.
    assert ".import-case-actions" in css and "flex-wrap: wrap" in css
    assert ".import-case-delete" in css and ".case-delete-confirm" in css and ".case-delete-line" in css
    assert ".case-delete-error" in css and ".case-delete-undo" not in css
    assert ".case-delete-confirm .btn, .case-delete-line .btn" in css
    assert "#cases-saved-list:focus" in css
    assert "html.display-high-contrast .case-delete-confirm" in css
    assert "html.display-high-contrast .case-delete-line" in css
    assert "forced-color-adjust" not in css
    assert "user-scalable" not in html

    # Print report stays unchanged and carries no delete controls.
    r = client.post("/api/custom/analyze", json=_body()).json()
    page = RPT.print_report_html(r, generated="2026-12-22", build="abc1234")
    for needle in ("Delete this case?", "YES, DELETE", "Case deleted.", "UNDO", "cases-saved-list", "import-case-delete"):
        assert needle not in page, needle

    # Changelog: newest What is new entry carries delete details and keeps generic required words; Display entry stays.
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    first_bullet = next(line for line in lines if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("DELETE", "Delete this case?", "YES, DELETE", "CANCEL", "Case deleted.", "UNDO",
                   "The case could not be deleted.", "What is new", "Result chart", "Limits",
                   "no outside request", "unchanged"):
        assert needle in first_bullet, needle
    assert any(line.startswith("- ") and "LARGER TEXT" in line and "HIGH CONTRAST" in line for line in lines)
    assert any(line.startswith("- ") and "SAVE REPORT FILE" in line for line in lines)
