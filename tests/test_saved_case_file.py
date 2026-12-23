"""Saved case files: save one small local file per saved case, open it on another computer."""
from __future__ import annotations

import copy
import csv
import io
import json
import subprocess
from functools import lru_cache
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import casefile as CF
from webapp import report as RPT
from webapp import selfcheck as SC
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

BASE_CSV = "day,value\n0,1.2\n4,2.4\n8,3.1\n12,4.6\n16,5.2\n20,6.4\n"
ADDED_ROW = dict(t_start=24, tau=1.0, value=7.2, dl=0.5, sampled=True, source="user")
ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]


def _node(script: str, payload=None) -> str:
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT,
        input=json.dumps(payload or {}), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


@lru_cache(maxsize=1)
def _field_saved_case() -> dict:
    parsed = client.post("/api/field/parse_csv", json={"text": BASE_CSV})
    assert parsed.status_code == 200, parsed.text
    obs = copy.deepcopy(parsed.json()["observations"])
    obs[2]["value"] = 9.4  # a row value edited in the table
    obs.append(dict(ADDED_ROW))  # a hand-added row
    forecast_day = min(365, max(57, 24 + 6))
    body = dict(observations=obs, budget=3, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=forecast_day)
    ran = client.post("/api/field/analyze", json=body)
    assert ran.status_code == 200, ran.text
    inputs = {k: body[k] for k in (
        "observations", "geometry", "budget", "objective", "threshold",
        "forecast_stagnation_hours", "forecast_day",
    )}
    options = {"flush_log_ok": False, "slow_path": False}
    saved = client.post("/api/case/save", json=dict(
        scenario="field", inputs=inputs, options=options, results=ran.json(),
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


@lru_cache(maxsize=1)
def _custom_saved_case() -> dict:
    body = dict(
        observations=copy.deepcopy(ROWS), budget=0, objective="qoi_var", threshold=5,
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
    saved = client.post("/api/case/save", json=dict(
        scenario="custom", inputs=inputs, options=options, results=analyzed.json(),
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


def test_case_file_save_and_open_round_trip_rows_note_settings_summary_rename_and_copy_use():
    saved = _field_saved_case()
    saved_case = saved["saved_case"]
    record = {
        **saved_case,
        "case_name": "north-field.json",
        "saved_at": "2026-12-23T10:00:00Z",
        "note": "field note v2",
        "case_text": saved["text"],
    }
    saved_file = client.post("/api/case-file/save", json={
        "case_name": record["case_name"], "note": record["note"],
        "saved_at": record["saved_at"], "text": record["case_text"],
    })
    assert saved_file.status_code == 200, saved_file.text
    out = saved_file.json()
    assert out["filename"] == "pipememory-case-north-field.json"
    assert out["line"] == "Case file saved: pipememory-case-north-field.json."
    text = out["text"]
    assert text.endswith("\n") and len(text.encode("utf-8")) < 20_000
    assert text.replace("\n", "").isprintable()
    data = json.loads(text)
    assert data["format"] == "pipememory-case" and data["format_version"] == 1
    assert data["scenario"] == "field" and data["case_name"] == "north-field.json"
    assert data["note"] == "field note v2"
    assert data["saved_at"] == "2026-12-23T10:00:00Z"
    assert data["version"] == S.APP_VERSION and data["build"] == SC.build_commit()

    # Rows: the edited value and the hand-added row are both in the file.
    rows = data["inputs"]["observations"]
    assert len(rows) == 7
    assert rows[2]["t_start"] == 8 and rows[2]["value"] == 9.4
    assert rows[-1]["t_start"] == 24 and rows[-1]["value"] == 7.2

    # Settings, rows and the result summary are the same as the saved case.
    original = json.loads(saved["text"])
    assert data["inputs"] == original["inputs"] and data["options"] == original["options"]
    assert data["results"] == original["results"]
    assert data["inputs"]["geometry"] == "HDPE A 3/4in" and data["inputs"]["budget"] == 3
    assert data["inputs"]["forecast_day"] == original["inputs"]["forecast_day"]
    assert data["options"] == {"flush_log_ok": False, "slow_path": False}
    assert data["results"]["qoi"]["quantiles"] == original["results"]["qoi"]["quantiles"]

    # Open on an empty list: the same case comes back with its rows, note, settings and summary.
    opened = client.post("/api/case-file/open", json={
        "text": text, "file_name": out["filename"], "existing_names": [],
    })
    assert opened.status_code == 200, opened.text
    o = opened.json()
    assert set(o) == {"record", "case_name", "original_name", "renamed", "line"}
    assert "results" not in o  # no forecast rerun and no new screen result
    assert o["case_name"] == "north-field.json" and o["renamed"] is False
    assert o["line"] == "Case file opened: north-field.json."
    rec = o["record"]
    expected = {
        **saved_case, "case_name": "north-field.json",
        "saved_at": "2026-12-23T10:00:00Z", "note": "field note v2",
    }
    for col in CF.CSV_COLUMNS:
        assert rec[col] == expected[col], col
    assert rec["note"] == "field note v2" and rec["case_text"] == text
    assert json.loads(rec["case_text"])["inputs"]["observations"][2]["value"] == 9.4
    assert json.loads(rec["case_text"])["inputs"]["observations"][-1]["t_start"] == 24

    # The stored case text still opens with the normal Open case and keeps every row.
    rerun = client.post("/api/case/open", json={"text": rec["case_text"]})
    assert rerun.status_code == 200, rerun.text
    rr = rerun.json()
    assert rr["scenario"] == "field" and rr["inputs"]["observations"] == data["inputs"]["observations"]
    assert rr["options"] == data["options"] and rr["saved_build"] == data["build"]

    # Export CSV and run all saved cases see the opened case with the same numbers.
    exp = client.post("/api/cases/export", json={"cases": [
        {"name": rec["case_name"], "text": rec["case_text"], "note": rec["note"], "saved_at": rec["saved_at"]},
    ]})
    assert exp.status_code == 200, exp.text
    lines = list(csv.DictReader(io.StringIO(exp.text)))
    assert len(lines) == 1
    row = lines[0]
    assert row["case_name"] == "north-field.json" and row["note"] == "field note v2"
    assert row["sample_days_count"] == "7" and row["budget"] == "3"
    assert row["saved_at"] == "2026-12-23T10:00:00Z"
    q = data["results"]["qoi"]["quantiles"]
    assert abs(float(row["forecast_low"]) - q["q05"]) <= 1e-3 * max(abs(q["q05"]), 1.0)
    assert abs(float(row["forecast_high"]) - q["q95"]) <= 1e-3 * max(abs(q["q95"]), 1.0)
    run_all = client.post("/api/cases/run-all", json={
        "cases": [{"name": rec["case_name"], "text": rec["case_text"]}], "total": 1,
    })
    assert run_all.status_code == 200, run_all.text
    ran = run_all.json()
    assert ran["rows"][0]["case_name"] == "north-field.json" and ran["rows"][0]["result"] == "PASS"
    assert ran["rows"][0]["sample_wait_hours"] == "72"

    # Same name on the saved list: keep the old one and add the new one as '<name> (2)', then (3).
    dup = client.post("/api/case-file/open", json={
        "text": text, "file_name": out["filename"], "existing_names": ["north-field.json"],
    })
    assert dup.status_code == 200, dup.text
    d = dup.json()
    assert d["case_name"] == "north-field.json (2)" and d["renamed"] is True
    assert d["original_name"] == "north-field.json"
    assert d["line"] == "Case file opened as north-field.json (2): a case with that name is already saved."
    assert d["record"]["case_name"] == "north-field.json (2)"
    assert json.loads(d["record"]["case_text"])["case_name"] == "north-field.json (2)"
    assert d["record"]["note"] == "field note v2" and d["record"]["sample_days_count"] == "7"
    dup3 = client.post("/api/case-file/open", json={
        "text": text, "file_name": out["filename"],
        "existing_names": ["north-field.json", "north-field.json (2)"],
    })
    assert dup3.json()["case_name"] == "north-field.json (3)"
    renamed_file = client.post("/api/case-file/save", json={
        "case_name": d["case_name"], "note": d["record"]["note"],
        "saved_at": d["record"]["saved_at"], "text": d["record"]["case_text"],
    })
    assert renamed_file.status_code == 200, renamed_file.text
    assert renamed_file.json()["filename"] == "pipememory-case-north-field-2.json"

    # Older case files with no case name use the chosen file name; no note stays empty.
    legacy = _custom_saved_case()["text"]
    legacy_open = client.post("/api/case-file/open", json={
        "text": legacy, "file_name": "pipememory-custom-case.json", "existing_names": [],
    })
    assert legacy_open.status_code == 200, legacy_open.text
    lo = legacy_open.json()
    assert lo["case_name"] == "pipememory-custom-case.json" and lo["renamed"] is False
    assert lo["record"]["note"] == ""
    assert lo["line"] == "Case file opened: pipememory-custom-case.json."

    # Custom case rows, settings, options and note come back too.
    custom = _custom_saved_case()
    custom_rec = {
        **custom["saved_case"], "case_name": "lab-custom.json",
        "note": "custom note", "case_text": custom["text"],
    }
    cf = client.post("/api/case-file/save", json={
        "case_name": custom_rec["case_name"], "note": custom_rec["note"],
        "saved_at": custom_rec["saved_at"], "text": custom_rec["case_text"],
    })
    assert cf.status_code == 200, cf.text
    assert cf.json()["filename"] == "pipememory-case-lab-custom.json"
    co = client.post("/api/case-file/open", json={
        "text": cf.json()["text"], "file_name": cf.json()["filename"], "existing_names": [],
    })
    assert co.status_code == 200, co.text
    cdata = json.loads(custom["text"])
    crec = co.json()["record"]
    assert crec["note"] == "custom note" and crec["case_name"] == "lab-custom.json"
    assert crec["pipe_material"] == "HDPE" and crec["inner_radius_cm"] == "1.028"
    assert json.loads(crec["case_text"])["inputs"] == cdata["inputs"]
    assert json.loads(crec["case_text"])["options"] == cdata["options"]

    # Wrong files: one plain line, no case.
    for wrong in ("hello", "day,value\n0,1.0\n", json.dumps({"x": 1}), json.dumps([1, 2, 3]), ""):
        bad = client.post("/api/case-file/open", json={
            "text": wrong, "file_name": "notes.txt", "existing_names": [],
        })
        assert bad.status_code == 422
        assert bad.json()["detail"] == "This is not a PipeMemory case file.", wrong

    # Bad data in a real case file: the same words Open case uses.
    broken = json.loads(text)
    broken["inputs"]["observations"][0]["value"] = 1e9
    bad_text = json.dumps(broken)
    bad = client.post("/api/case-file/open", json={
        "text": bad_text, "file_name": "bad.json", "existing_names": [],
    })
    open_bad = client.post("/api/case/open", json={"text": bad_text})
    assert bad.status_code == 422 and open_bad.status_code == 422
    assert bad.json()["detail"] == open_bad.json()["detail"]
    assert bad.json()["detail"].startswith("Field inputs.observations[0].value must be from 0 to")
    assert "1.79e+06 µg/L" in bad.json()["detail"] and "got 1e+09" in bad.json()["detail"]
    cut = client.post("/api/case-file/open", json={
        "text": text[: len(text) // 2], "file_name": "cut.json", "existing_names": [],
    })
    assert cut.status_code == 422
    assert cut.json()["detail"] == "Case file is damaged: the text is not valid JSON."


def test_saved_case_file_buttons_js_saved_list_search_export_run_delete_undo_and_no_current_change():
    custom_a = _custom_saved_case()
    alpha = {**custom_a["saved_case"], "case_name": "alpha-line.json",
             "note": "first sample alpha", "case_text": custom_a["text"]}
    beta = {**custom_a["saved_case"], "case_name": "beta-line.json", "saved_at": "2026-12-23T11:00:00Z",
            "note": "second sample beta", "case_text": custom_a["text"]}
    alpha_file = client.post("/api/case-file/save", json={
        "case_name": alpha["case_name"], "note": alpha["note"],
        "saved_at": alpha["saved_at"], "text": alpha["case_text"],
    }).json()
    existing_with_alpha = ["alpha-line.json", "beta-line.json"]
    renamed = client.post("/api/case-file/open", json={
        "text": alpha_file["text"], "file_name": alpha_file["filename"],
        "existing_names": existing_with_alpha,
    }).json()
    assert renamed["case_name"] == "alpha-line.json (2)"
    gamma_file = client.post("/api/case-file/save", json={
        "case_name": "gamma-line.json", "note": "third sample gamma",
        "saved_at": "2026-12-23T12:00:00Z", "text": beta["case_text"],
    }).json()
    good2 = client.post("/api/case-file/open", json={
        "text": gamma_file["text"], "file_name": gamma_file["filename"],
        "existing_names": existing_with_alpha + ["alpha-line.json (2)"],
    }).json()
    assert good2["case_name"] == "gamma-line.json"
    broken = json.loads(alpha_file["text"])
    broken["inputs"]["observations"][0]["value"] = 1e9
    bad_detail = client.post("/api/case-file/open", json={
        "text": json.dumps(broken), "file_name": "bad.json", "existing_names": [],
    }).json()["detail"]
    assert bad_detail.startswith("Field inputs.observations[0].value")

    payload = {
        "alpha": alpha, "beta": beta, "alpha_file": alpha_file, "renamed": renamed,
        "good2": good2, "gamma_file": gamma_file, "bad_detail": bad_detail,
    }
    script = r"""
import fs from "node:fs";
const m = await import("./web/js/cases_import.js");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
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
    this.textContent = ""; this.className = ""; this.value = ""; this.files = [];
    this._open = "open" in attrs; this.type = "";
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
const dialog = el("dialog", { id: "cases-import-dlg" });
dialog.showModal = () => { dialog.open = true; };
dialog.close = () => { dialog.open = false; dialog.fire("close", {}); };
const summary = el("p"), note = el("p", { hidden: "" }), filled = el("p", { hidden: "" });
const skipped = el("ul"), skippedWrap = el("div", { hidden: "" });
const savedList = el("ul", { id: "cases-saved-list" }), savedCount = el("span"), emptyNote = el("p", { hidden: "hidden" });
const searchInput = el("input"), searchCount = el("p"), clearButton = el("button"), noMatch = el("p", { hidden: "hidden" });
const closeButton = el("button"), openButton = el("button"), fileInput = el("input");
const fileMessage = el("p", { hidden: "hidden" }), openCaseFileButton = el("button"), caseFileInput = el("input");
const announced = [], notified = [], savedFiles = [], saveRequests = [], openRequests = [];
let openReply = async () => { throw new Error(m.CASE_FILE_OPEN_FAIL); };
const api = m.wireImportCases({
  dialog, summary, note, filled, skipped, skippedWrap, savedList, savedCount, emptyNote,
  searchInput, searchCount, clearButton, noMatch, closeButton, openButton, fileInput, storage,
  fileMessage, openCaseFileButton, caseFileInput,
  announce: (line) => announced.push(line), notify: (line, err) => notified.push([line, err]),
  requestImport: async () => ({ cases: [], skipped: [], filled: [], summary: "0 cases imported, 0 skipped" }),
  requestCaseFileSave: async (payload) => { saveRequests.push(payload); return data.alpha_file; },
  requestCaseFileOpen: async (payload) => { openRequests.push(payload); return openReply(payload); },
  saveFile: (text, filename) => savedFiles.push([text, filename]),
});
openReply = async (payload) => {
  if (payload.text === data.alpha_file.text) return data.renamed;
  if (payload.text === data.gamma_file.text) return data.good2;
  if (payload.text === "hello") throw new Error(m.CASE_FILE_NOT_CASE);
  if (payload.text === "bad data") throw new Error(data.bad_detail);
  throw new Error(m.CASE_FILE_OPEN_FAIL);
};
const click = (node) => node.fire("click", { preventDefault() {}, stopPropagation() {} });
const names = () => api.saved().map((c) => c.case_name);
const alpha = data.alpha, beta = data.beta;

api.addSavedCase(alpha);
api.addSavedCase(beta);
check(savedCount.textContent === "2" && savedList.children.length === 2, "two saved cases listed");
for (const card of savedList.children) {
  const saveBtn = byClass(card, "import-case-savefile");
  check(saveBtn && saveBtn.textContent === "SAVE CASE FILE" && saveBtn.type === "button", "SAVE CASE FILE on each case");
  check(saveBtn.getAttribute("aria-label") === "SAVE CASE FILE", "SAVE CASE FILE is named");
  check(!saveBtn.disabled && typeof saveBtn.focus === "function", "SAVE CASE FILE is Tab-reachable");
  check(byClass(card, "import-case-edit") && byClass(card, "import-case-delete"), "EDIT NOTE and DELETE stay");
}

// SAVE CASE FILE downloads one small file for that case and announces once.
let before = announced.length;
click(byClass(savedList.children[0], "import-case-savefile"));
await new Promise((r) => setTimeout(r, 20));
check(saveRequests.length === 1, "one save request");
check(saveRequests[0].case_name === "alpha-line.json" && saveRequests[0].note === "first sample alpha", "save request name and note");
check(saveRequests[0].saved_at === alpha.saved_at && saveRequests[0].text === alpha.case_text, "save request time and case text");
check(savedFiles.length === 1 && savedFiles[0][1] === "pipememory-case-alpha-line.json", "file name uses the case name");
check(savedFiles[0][0] === data.alpha_file.text, "downloaded text is the case file JSON");
check(fileMessage.hidden === false && fileMessage.textContent === "Case file saved: pipememory-case-alpha-line.json.", "one plain saved line");
check(announced.length === before + 1 && announced.at(-1) === fileMessage.textContent, "one announcement when a case file is saved");
check(notified.length >= 1 && notified.at(-1)[1] === false, "saved line is not an error");
check(api.saved().length === 2 && JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 2, "saving changes no saved case");

// Same-name open: keep the old case, add the new one as '<name> (2)', say so in one plain line.
searchInput.value = "alpha";
searchInput.fire("input", {});
check(api.filtered().length === 1 && api.filtered()[0].case_name === "alpha-line.json", "search shows alpha only");
before = announced.length;
const opened = await api.openCaseFileText(data.alpha_file.text, "pipememory-case-alpha-line.json");
check(opened && opened.renamed === true && opened.record.case_name === "alpha-line.json (2)", "same name added as (2)");
check(openRequests.length === 1 && openRequests[0].file_name === "pipememory-case-alpha-line.json", "chosen file name passed to the check");
check(JSON.stringify(openRequests[0].existing_names) === JSON.stringify(["alpha-line.json", "beta-line.json"]), "existing names passed to the check");
check(names().join(",") === "alpha-line.json,beta-line.json,alpha-line.json (2)", "old case kept and new one added");
const stored = JSON.parse(store.get(m.SAVED_CASES_KEY));
check(stored.length === 3 && stored[2].case_name === "alpha-line.json (2)", "new case stored");
check(stored[2].note === "first sample alpha" && stored[2].case_text === data.renamed.record.case_text, "note, rows and settings stored");
check(fileMessage.textContent === data.renamed.line, "rename line shown");
check(fileMessage.textContent === "Case file opened as alpha-line.json (2): a case with that name is already saved.", "exact rename line");
check(announced.length === before + 1 && announced.at(-1) === data.renamed.line, "one announcement when a case file is opened");
check(searchInput.value === "" && api.query() === "", "search cleared so the new case is listed");
check(savedList.children.length === 3 && byClass(savedList.children[2], "import-case-name").textContent === "alpha-line.json (2)", "saved list shows the new case");
check(byClass(savedList.children[2], "import-case-savefile").textContent === "SAVE CASE FILE", "opened case has SAVE CASE FILE");

// Search, run all (filtered) and delete + undo all see the new case.
searchInput.value = "alpha";
searchInput.fire("input", {});
check(api.filtered().map((c) => c.case_name).join(",") === "alpha-line.json,alpha-line.json (2)", "search finds the new case");
check(api.runEntries().length === 2 && api.runEntries()[1].name === "alpha-line.json (2)" && api.runEntries()[1].text === data.renamed.record.case_text, "run all sees the new case");
before = announced.length;
click(byClass(savedList.children[1], "import-case-delete"));
check(byClass(savedList.children[1], "case-delete-confirm"), "delete confirm on the new case");
click(byClass(savedList.children[1], "import-case-delete-yes"));
check(api.saved().map((c) => c.case_name).join(",") === "alpha-line.json,beta-line.json", "delete removes the new case");
const undo = byClass(savedList.children[0], "case-delete-undo");
check(undo && byClass(savedList.children[0], "case-delete-msg").textContent === "Case deleted.", "delete undo line shown");
before = announced.length;
click(undo);
check(api.saved().map((c) => c.case_name).join(",") === "alpha-line.json,beta-line.json,alpha-line.json (2)", "undo restores the new case");
check(announced.length === before + 1 && announced.at(-1) === "Case restored.", "one undo announcement");
check(api.filtered().length === 2 && byClass(savedList.children[1], "import-case-name").textContent === "alpha-line.json (2)", "search list sees the restored new case");
check(api.runEntries().length === 2, "run all sees the restored new case");
click(clearButton);
check(savedList.children.length === 3, "Clear shows all three cases again");

// Wrong file and bad data: one plain line, one announcement, no list or storage change.
const beforeNames = names().join(",");
const beforeRaw = store.get(m.SAVED_CASES_KEY);
before = announced.length;
const wrong = await api.openCaseFileText("hello", "notes.txt");
check(wrong === null, "wrong file refused");
check(fileMessage.hidden === false && fileMessage.textContent === "This is not a PipeMemory case file.", "wrong file plain line");
check(announced.length === before + 1 && announced.at(-1) === "This is not a PipeMemory case file.", "one refusal announcement");
check(names().join(",") === beforeNames && store.get(m.SAVED_CASES_KEY) === beforeRaw, "wrong file adds no case");
check(notified.at(-1)[1] === true, "wrong file is an error line");
before = announced.length;
const bad = await api.openCaseFileText("bad data", "bad.json");
check(bad === null, "bad data refused");
check(fileMessage.textContent === data.bad_detail && fileMessage.textContent.includes("Field inputs.observations[0].value"), "bad data uses the data check words");
check(announced.length === before + 1 && announced.at(-1) === data.bad_detail, "one bad-data announcement");
check(names().join(",") === beforeNames && store.get(m.SAVED_CASES_KEY) === beforeRaw, "bad data adds no half case");
check(savedList.children.length === 3, "saved list still has the same three cases");

// OPEN CASE FILE button opens a picker; the chosen file adds one case with one announcement.
openCaseFileButton.fire("click", { preventDefault() {} });
check(caseFileInput.clicked === 1, "OPEN CASE FILE opens the file picker");
caseFileInput.files = [{ name: "pipememory-case-gamma-line.json", text: async () => data.gamma_file.text }];
before = announced.length;
caseFileInput.fire("change", {});
await new Promise((r) => setTimeout(r, 30));
check(names().join(",") === "alpha-line.json,beta-line.json,alpha-line.json (2),gamma-line.json", "picked file adds the case");
check(fileMessage.textContent === "Case file opened: gamma-line.json.", "opened line");
check(announced.length === before + 1 && announced.at(-1) === "Case file opened: gamma-line.json.", "one announcement for the picked file");
check(JSON.parse(store.get(m.SAVED_CASES_KEY)).length === 4, "four saved cases stored");

// Closing the dialog clears the line and leaves the saved list alone.
api.close();
check(fileMessage.hidden === true && fileMessage.textContent === "", "close hides the case-file line");
api.open();
check(savedList.children.length === 4, "reopen shows all four cases");
check(!savedList.children.some((c) => String(c.textContent).includes("Case file opened")), "line is not part of the saved list");

// Blocked storage on open: keep the list and storage as they were, show one plain line.
const blockedBefore = names().join(",");
const blockedRaw = store.get(m.SAVED_CASES_KEY);
blockWrites = true;
before = announced.length;
const blocked = await api.openCaseFileText(data.gamma_file.text, "pipememory-case-gamma-line.json");
check(blocked === null, "blocked storage refuses the open");
check(fileMessage.textContent === m.CASE_FILE_ADD_FAIL && announced.length === before + 1, "blocked open line and one announcement");
check(names().join(",") === blockedBefore && store.get(m.SAVED_CASES_KEY) === blockedRaw, "blocked open changes nothing");
blockWrites = false;

console.log("__RESULT__" + JSON.stringify({ saved: api.saved() }));
"""
    out = _node(script, payload)
    marker = next(line for line in out.splitlines() if line.startswith("__RESULT__"))
    saved_records = json.loads(marker[len("__RESULT__"):])["saved"]
    assert [c["case_name"] for c in saved_records] == [
        "alpha-line.json", "beta-line.json", "alpha-line.json (2)", "gamma-line.json",
    ]
    renamed_rec = next(c for c in saved_records if c["case_name"] == "alpha-line.json (2)")
    assert renamed_rec["note"] == "first sample alpha"
    assert renamed_rec["case_text"] == renamed["record"]["case_text"]
    assert renamed_rec["sample_days_count"] == "4" and renamed_rec["budget"] == "0"
    gamma_rec = next(c for c in saved_records if c["case_name"] == "gamma-line.json")
    assert gamma_rec["note"] == "third sample gamma"
    assert gamma_rec["case_text"] == good2["record"]["case_text"]

    # Export CSV and run all with the opened records see both new cases.
    entries = [
        {"name": c["case_name"], "text": c["case_text"], "note": c["note"], "saved_at": c["saved_at"]}
        for c in saved_records
    ]
    exported = client.post("/api/cases/export", json={"cases": entries})
    assert exported.status_code == 200, exported.text
    csv_rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert [r["case_name"] for r in csv_rows] == [
        "alpha-line.json", "beta-line.json", "alpha-line.json (2)", "gamma-line.json",
    ]
    assert csv_rows[2]["note"] == "first sample alpha" and csv_rows[2]["sample_days_count"] == "4"
    assert csv_rows[3]["note"] == "third sample gamma" and csv_rows[3]["sample_days_count"] == "4"
    run_all = client.post("/api/cases/run-all", json={
        "cases": [{"name": c["case_name"], "text": c["case_text"]} for c in saved_records],
        "total": len(saved_records),
    })
    assert run_all.status_code == 200, run_all.text
    run_rows = run_all.json()["rows"]
    assert [r["case_name"] for r in run_rows] == [
        "alpha-line.json", "beta-line.json", "alpha-line.json (2)", "gamma-line.json",
    ]
    assert all(r["result"] == "PASS" for r in run_rows)

    # Opening a case file does not touch the current result: the wiring has no result path.
    app_js = APP_JS.read_text(encoding="utf-8")
    start = app_js.index("importCases = wireImportCases({")
    block = app_js[start:app_js.index("\n});", start)]
    for forbidden in ("applyOpenedCase", 'api("/api/case/open"', "refresh(", "runCustom", "S.mode",
                      "S.caseFileName", "renderCh2(", "#glance", "#case-note", "loadFrames", "saveLastRun"):
        assert forbidden not in block, forbidden
    assert 'fetch(CASE_FILE_SAVE_URL' in block and 'fetch(CASE_FILE_OPEN_URL' in block
    assert "api(\"/api/case/open\", { text })" in app_js  # the normal Open case path stays


def test_saved_case_file_markup_labels_css_wiring_a11y_and_changelog():
    html = HTML.read_text(encoding="utf-8")
    mod = IMPORT_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    # Markup: OPEN CASE FILE beside the saved cases list, named hidden picker, one plain message line.
    assert 'id="btn-open-case-file" type="button"' in html
    assert '>OPEN CASE FILE</button>' in html
    assert 'id="cases-open-case-file" accept=".json,.txt,application/json,text/plain" hidden aria-label="Choose a case file to open"' in html
    assert 'class="saved-cases-head"' in html and 'id="cases-file-msg" hidden></p>' in html
    assert html.index('id="btn-open-case-file"') < html.index('id="cases-saved-list"')
    assert html.index('id="cases-open-case-file"') < html.index('id="cases-saved-list"')
    assert html.index('id="cases-file-msg"') < html.index('id="cases-saved-list"')
    assert html.index('id="cases-saved-list"') < html.index('</dialog>', html.index('id="cases-saved-list"'))
    assert 'disabled' not in html[html.index('id="btn-open-case-file"'):html.index('id="cases-open-case-file"')]
    import_chunk = html[html.index('id="cases-import-dlg"'):html.index('id="cases-run-dlg"')]
    assert "aria-live" not in import_chunk or import_chunk.count("aria-live") == 1  # only the existing import summary
    assert "http://" not in import_chunk and "https://" not in import_chunk

    # Module: local only, no dependency/network; labels, URLs and lines are exported.
    for needle in (
        'CASE_FILE_SAVE_URL = "/api/case-file/save"',
        'CASE_FILE_OPEN_URL = "/api/case-file/open"',
        'CASE_FILE_SAVE_TEXT = "SAVE CASE FILE"',
        'CASE_FILE_OPEN_TEXT = "OPEN CASE FILE"',
        'CASE_FILE_NOT_CASE = "This is not a PipeMemory case file."',
        "export function caseFileSavedLine", "export function caseFileOpenedLine", "export function caseFileRenamedLine",
        'saveFileBtn.type = "button"', 'saveFileBtn.textContent = CASE_FILE_SAVE_TEXT',
        'saveFileBtn.className = "btn import-case-savefile"',
        "async function saveCaseFileAt", "async function openCaseFileText",
        "existing_names: existingCaseNames()", "const next = saved.concat(clean).slice(-SAVED_CASES_MAX);",
        "if (!writeSavedCases(storage, next))", "showFileMessage(line, false);",
    ):
        assert needle in mod, needle
    assert "http://" not in mod and "https://" not in mod
    assert not __import__("re").search(r"(?m)^\s*import\s", mod), "no dependency in cases_import.js"
    assert "fetch(" not in mod and "XMLHttpRequest" not in mod and "new Image" not in mod

    # Wiring: app.js passes the message line, the OPEN CASE FILE button/picker and the two local URLs.
    for needle in (
        'CASE_FILE_SAVE_URL, CASE_FILE_OPEN_URL', 'fileMessage: $("#cases-file-msg")',
        'openCaseFileButton: $("#btn-open-case-file")', 'caseFileInput: $("#cases-open-case-file")',
        "requestCaseFileSave: async (payload)", "requestCaseFileOpen: async (payload)",
        'fetch(CASE_FILE_SAVE_URL', 'fetch(CASE_FILE_OPEN_URL',
        'saveFile: (text, filename) => download(new Blob([text], { type: "application/json" }), filename)',
    ):
        assert needle in js, needle
    assert 'id="cases-open-case-file"' in html and '$("#cases-open-case-file")' in js
    assert "http://" not in mod and "https://" not in mod
    assert "https://" not in css and "http://" not in css

    # CSS: wrapping head and buttons inside the dialog, error colour, no fixed widths.
    for needle in (".saved-cases-head", "flex-wrap: wrap", ".import-case-savefile", ".case-file-err",
                   ".import-dlg [hidden] { display: none; }", "overflow-wrap: anywhere"):
        assert needle in css, needle

    # No new live region: the one live region in the page stays the app-wide status line.
    assert html.count('id="live-status"') == 1
    assert "role=\"status\"" not in html[html.index('id="cases-file-msg"') - 80:html.index('id="cases-file-msg"') + 80]

    # Print report stays unchanged and carries no case-file controls.
    r = client.post("/api/epa/analyze", json={"sheet": "Fig2a", "observed_days": [0, 1, 2, 3], "budget": 0}).json()
    page = RPT.print_report_html(r, generated="2026-12-23", build="abc1234")
    for needle in ("SAVE CASE FILE", "OPEN CASE FILE", "cases-file-msg", "pipememory-case-"):
        assert needle not in page, needle

    # Changelog: newest bullet describes the case file and keeps the shared required words.
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    first_bullet = next(line for line in lines if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("SAVE CASE FILE", "OPEN CASE FILE", "pipememory-case-<case name or date>.json",
                   "This is not a PipeMemory case file.", "<name> (2)", "one announcement", "no outside request",
                   "What is new", "Result chart", "Limits", "unchanged", "DELETE", "Delete this case?",
                   "YES, DELETE", "CANCEL", "Case deleted.", "UNDO", "The case could not be deleted."):
        assert needle in first_bullet, needle
    assert sum(1 for line in lines if line.startswith("- ")) >= 8
