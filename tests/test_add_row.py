"""Hand-added Field sample row: validation, data check re-run, clear result, undo, full/cut refusal, saved case."""
from __future__ import annotations

import copy
import csv
import io
import json
import math
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
FIELD_JS = ROOT / "web" / "js" / "field_file.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

BASE_CSV = "day,value\n0,1.2\n4,2.4\n8,3.1\n12,4.6\n16,5.2\n20,6.4\n"
ALIAS_CSV = "flush_day,result\n0,1.2\n4,2.4\n8,3.1\n12,4.6\n16,5.2\n20,6.4\n"
ADDED_ROW = dict(t_start=24, tau=3, value=7.2, dl=0.5, sampled=True, source="user")


def _node(script: str, payload=None) -> str:
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT,
        input=json.dumps(payload or {}), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _fmt_range(result: dict) -> str:
    q = result["qoi"]["quantiles"]

    def show(v: float) -> str:
        places = min(3, max(0, 2 - math.floor(math.log10(max(abs(v), 1e-9)))))
        return f"{v:.{places}f}"

    day = int(result["qoi"]["t_start"])
    return f"Day {day}: {show(q['q05'])}–{show(q['q95'])} µg/L"


def test_add_row_helpers_form_validation_data_check_undo_and_refusals():
    parsed = client.post("/api/field/parse_csv", json={"text": BASE_CSV})
    assert parsed.status_code == 200, parsed.text
    base = parsed.json()
    check = {"ok": True, **base["data_check"], "name": "lab.csv", "seconds": 0.123}
    alias = client.post("/api/field/parse_csv", json={"text": ALIAS_CSV})
    assert alias.status_code == 200, alias.text
    alias_check = {"ok": True, **alias.json()["data_check"], "name": "alias.csv", "seconds": 0.045}
    payload = {
        "base": base, "check": check, "alias_check": alias_check,
        "obs_count": len(base["observations"]),
        "backend_warnings": S.field_data_warnings([
            {"day": o["t_start"], "value": o["value"]} for o in base["observations"]
        ]),
    }
    script = r"""
import fs from "node:fs";
const m = await import("./web/js/field_file.js");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const base = data.base;
const obs = base.observations;
const checkData = data.check;
const cols = { day: "flush_day", value: "result" };

// Same header names the file uses, and the small named inline form.
check(JSON.stringify(m.fieldColumnNames("flush_day,result\n0,1\n")) === JSON.stringify(cols), "alias column names");
check(JSON.stringify(m.fieldColumnNames("day,value\n0,1\n")) === JSON.stringify({ day: "day", value: "value" }), "default column names");
const formHtml = m.fieldFileHtml({ name: "alias.csv", check: data.alias_check, warnings: [], columns: cols });
check(formHtml.includes('id="add-row-btn"') && formHtml.includes(">ADD A ROW</button>"), "ADD A ROW beside the data check");
check(formHtml.indexOf('id="data-check-clear"') > formHtml.indexOf('id="add-row-btn"'), "add row sits beside clear file");
check(formHtml.includes('id="field-add-row-form" aria-labelledby="field-add-row-h" hidden'), "form is named and hidden until opened");
check(formHtml.includes('id="field-add-row-h">Add a sample row<'), "form has a plain name");
check(formHtml.includes('<label for="field-add-day">flush_day</label>'), "time label uses the file column");
check(formHtml.includes('<label for="field-add-value">result</label>'), "value label uses the file column");
check(formHtml.includes('id="field-add-day"') && formHtml.includes('id="field-add-value"'), "one time field and one value field");
check(formHtml.includes('<button class="btn primary" id="field-add-submit" type="submit">ADD ROW</button>'), "submit button");
check(formHtml.includes('<button class="btn" id="field-add-cancel" type="button">CANCEL</button>'), "cancel button");
check(!formHtml.includes("aria-live"), "no extra live region in the form");
const badHtml = m.fieldFileHtml({ name: "bad.csv", check: m.dataCheckError("bad.csv", "Missing column: value."), warnings: [], columns: cols });
check(badHtml.includes('id="data-check-clear"') && !badHtml.includes('id="add-row-btn"'), "bad file has no add row button");

// Good row, ND and <DL rows.
const good = m.validateAddRow({ dayText: "24", valueText: "7.2", observations: obs, columns: cols });
check(good.ok === true && good.errors.day === "" && good.errors.value === "", "good row passes");
check(JSON.stringify(good.row) === JSON.stringify({ t_start: 24, tau: 3, value: 7.2, dl: 0.5, sampled: true, source: "user" }), "good row shape");
check(good.dayText === "24" && good.valueText === "7.2" && JSON.stringify(good.columns) === JSON.stringify(cols), "good row text and columns");
check(m.validateAddRow({ dayText: "24", valueText: "ND", observations: obs }).ok === true, "ND is accepted");
const lt = m.validateAddRow({ dayText: "24", valueText: "<0.8", observations: obs });
check(lt.ok === true && lt.row.value === null && lt.row.dl === 0.8, "<DL is accepted");

// Each bad row is refused with one plain line under the field, in existing data-check words.
const cases = [
  ["10", "7.2", "day", "Row 7 starts on day 10, before row 6 on day 20. Enter rows in time order, earliest flush first."],
  ["20", "7.2", "day", "Day 20 is listed twice."],
  ["24", "", "value", "Row 7: enter the lab result, or ND for a non-detect."],
  ["24", "abc", "value", "Row 7: the result must be a number, ND or <DL."],
  ["", "7.2", "day", "Row 7: enter the flush day (0–365)."],
  ["366", "7.2", "day", "Row 7: the flush day must be between 0 and 365 days."],
  ["24", "-1", "value", "Row 7: measured value must be a non-negative number (blank or 'ND' for a non-detect)."],
];
for (const [dayText, valueText, field, expected] of cases) {
  const got = m.validateAddRow({ dayText, valueText, observations: obs, columns: cols });
  check(got.ok === false, "refused: " + dayText + "/" + valueText);
  check(got.errors[field] === expected, "wording for " + dayText + "/" + valueText + ": " + got.errors[field]);
  check(obs.length === data.obs_count, "row not added until it passes");
}

// Added row goes in in time order, count and preview update, measured read time stays.
const addedObs = obs.map((o) => ({ ...o }));
addedObs.push(good.row);
addedObs.sort((a, b) => Number(a.t_start) - Number(b.t_start));
const nextCheck = m.dataCheckAfterAdd(checkData, addedObs);
check(nextCheck.rows_read === 7 && nextCheck.first_day === "0" && nextCheck.last_day === "24", "data check count and days re-run");
check(nextCheck.seconds === 0.123, "measured read time kept");
check(nextCheck.rows.length === 5 && nextCheck.rows[0].day === "0" && nextCheck.rows[4].day === "16", "first 5 preview rows kept");
check(m.dataCheckAfterAdd(null, addedObs) === null, "no check made from nothing");

// Warnings re-run in the same words as the backend.
const warnObs = obs.map((o) => ({ ...o }));
warnObs.push({ ...good.row, t_start: 100, value: 0 });
const frontWarn = m.fieldDataWarnings(warnObs);
check(frontWarn.includes("Gap of 80 days between day 20 and day 100."), "gap warning added");
check(frontWarn.includes("Value 0 µg/L on day 100 is zero or below zero."), "zero warning added");
const backendWarn = data.backend_warnings;
check(JSON.stringify(m.fieldDataWarnings(obs)) === JSON.stringify(backendWarn), "existing warnings unchanged");
const few = m.fieldDataWarnings(obs.slice(0, 5));
check(few.includes("Fewer than 6 measurement points: 5 found."), "fewer points warning");
const preview100 = m.dataCheckAfterAdd(checkData, warnObs);
check(preview100.rows_read === 7 && preview100.last_day === "100", "check after warning row");

// Full file and cut file refuse with plain reasons.
const fullCheck = { ...checkData, rows_read: 20000 };
check(m.addRowRefusal(fullCheck, 20000) === "This file is full at 20,000 rows.", "full file line");
check(m.addRowRefusal({ ...checkData, rows_read: 4 }, 19999) === "", "below full is allowed");
const cutCheck = { ...checkData, cut: true, rows_read: 20000 };
const cutLine = m.addRowRefusal(cutCheck, 20000);
check(cutLine === "A row cannot be added because this file was cut at 20,000 rows.", "cut file reason");
check(/cut at 20,000 rows/.test(cutLine), "cut reason is plain");
check(m.addRowRefusal({ ...checkData, cut: true, rows_read: 10 }, 10) === cutLine, "cut refused even with a small preview");

// Undo removes that one row and puts the count back.
check(m.ROW_UNDO_TEXT === "UNDO" && m.ROW_UNDO_MS === 10000, "undo label and 10 seconds");
check(m.ROW_ADDED_ANNOUNCE === "Row added." && m.ROW_UNDONE_ANNOUNCE === "Row undone.", "single add and undo announcements");
check(m.ROW_CHANGED_LINE === "The data changed. Run again.", "changed line exact");
const undoneObs = addedObs.map((o) => ({ ...o }));
const removed = addedObs.find((o) => o.t_start === 24 && o.value === 7.2);
m.removeAddedRow(undoneObs, removed);
check(undoneObs.length === 6, "undo puts the count back");
check(!undoneObs.some((o) => o.t_start === 24), "undo removes the added row");
m.removeAddedRow(undoneObs, { ...removed });
check(undoneObs.length === 6, "undo twice removes nothing more");

// Pending storage keeps the hand-added row and column names across a refresh.
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const storage = new MemoryStorage();
const rec = m.pendingDataCheckRecord({
  name: "alias.csv", check: nextCheck, warnings: [], observations: addedObs,
  forecast_day: base.forecast_day, columns: cols,
});
check(!!rec && m.writeDataCheck(storage, rec), "pending check stored after add");
const back = m.readDataCheck(storage);
check(back.name === "alias.csv" && back.check.rows_read === 7, "pending check count reloads");
check(back.observations.length === 7 && back.observations[6].t_start === 24 && back.observations[6].value === 7.2, "pending row reloads");
check(JSON.stringify(back.columns) === JSON.stringify(cols), "pending column names reload");
m.clearDataCheck(storage);
check(m.readDataCheck(storage) === null, "clear removes pending row");
console.log("OK");
"""
    out = _node(script, payload)
    assert out.strip() == "OK", out


def test_add_row_wiring_keyboard_clear_result_and_undo_ui():
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    mod = FIELD_JS.read_text(encoding="utf-8")

    assert "dataChanged: false" in js
    for name in ("validateAddRow", "dataCheckAfterAdd", "fieldDataWarnings", "fieldColumnNames",
                 "addRowRefusal", "removeAddedRow", "ROW_ADDED_ANNOUNCE", "ROW_UNDONE_ANNOUNCE",
                 "ROW_CHANGED_LINE", "ROW_UNDO_MS", "ROW_UNDO_TEXT"):
        assert name in js, name

    # File load captures the file's own column names and saves them with the pending check.
    assert "const columns = fieldColumnNames(text);" in js
    assert "S.field.file = { name: f.name, warnings, check, columns };" in js
    assert "storePendingFieldCheck(f.name, check, { ...parsed, warnings }, null, columns);" in js
    assert "columns: rec.columns || { day: \"day\", value: \"value\" }" in js

    # Form wiring: open, Enter submit, Escape cancel, errors under fields, one add announcement.
    start = js.index('const addBtn = body.querySelector("#add-row-btn");')
    end = js.index("// ------------------------------------------------------------------ custom investigation", start)
    add = js[start:end]
    assert 'body.querySelector("#field-add-row-form")' in add
    assert 'body.querySelector("#field-add-row-notice")' in add
    assert "validateAddRow({" in add
    assert "setAddFieldError(addDay, addDayErr, fields.errors.day);" in add
    assert "setAddFieldError(addValue, addValueErr, fields.errors.value);" in add
    assert "if (!fields.ok)" in add and "return;" in add
    assert "obs.push(row);" in add and "obs.sort((a, b) => Number(a.t_start) - Number(b.t_start));" in add
    assert "dataCheckAfterAdd(prevCheck, obs)" in add
    assert "fieldDataWarnings(obs)" in add
    assert "clearFieldResultForDataChange();" in add
    assert "fieldRowUndo = { row, prevCheck, prevWarnings, prevForecastDay };" in add
    assert "startFieldRowUndoTimer(fieldRowUndo);" in add
    assert "storePendingFieldCheck(S.field.file.name, nextCheck," in add
    assert "renderCh2();" in add
    assert "announce(ROW_ADDED_ANNOUNCE);" in add
    assert "addForm?.addEventListener(\"submit\"" in add
    assert 'e.key === "Escape"' in add and "closeAddForm(true)" in add
    assert 'e.key === "Enter"' in add and "submitAddForm()" in add
    assert "addRowRefusal(S.field.file.check, S.field.obs.length)" in add
    assert "showAddRefusal(refusal); return;" in add
    assert js.count("announce(ROW_ADDED_ANNOUNCE)") == 1
    assert js.count("announce(ROW_UNDONE_ANNOUNCE)") == 1
    assert js.count("clearFieldResultForDataChange();") >= 2

    # Clear old result and chart, one plain line, no old last run.
    assert "S.field.res = null;" in js
    assert "S.field.dataChanged = true;" in js
    assert "clearLastRun(lastRunStorage());" in js
    assert "lastRunBar?.hide?.();" in js
    assert "methodsNote?.clear?.();" in js
    assert "sampleWaitCheck?.clear?.();" in js
    assert "resultChart?.clear?.();" in js
    assert 'g.innerHTML = `<p class="g-now field-data-changed" id="field-data-changed">${esc(ROW_CHANGED_LINE)}</p>`;' in js
    assert "S.field.dataChanged = false;" in js
    for field in ('"glance"', '"result-chart-host"'):
        assert field not in js[js.index("function renderFieldDataChangedState()"):js.index("function clearFieldResultForDataChange()")] or field == '"glance"'
    assert "abortActiveRunSilently()" in js[js.index("function clearFieldResultForDataChange()"):js.index("function undoFieldAddedRow()")]

    # Undo row sits right after the added row, uses the case delete undo look, and restores count/check.
    assert "function fieldUndoRowHtml()" in js
    assert 'case-delete-line case-delete-undo-line' in js
    assert 'id="field-add-undo"' in js and "data-row-undo" in js
    assert "fieldObsRowHtml(o, i) + (fieldRowUndo && fieldRowUndo.row === o ? fieldUndoRowHtml() : \"\")" in js
    assert "if (i === undoIndex) html += fieldUndoRowHtml();" in js
    undo_start = js.index("function undoFieldAddedRow()")
    undo = js[undo_start:js.index("function renderCh2()", undo_start) if js.find("function renderCh2()", undo_start) >= 0 else undo_start + 1200]
    assert "removeAddedRow(obs, entry.row);" in undo
    assert "S.field.file.check = entry.prevCheck;" in undo
    assert "S.field.file.warnings = entry.prevWarnings;" in undo
    assert "S.field.forecastDay = entry.prevForecastDay;" in undo
    assert "storePendingFieldCheck(S.field.file.name, S.field.file.check," in undo
    assert "renderCh2();" in undo
    assert "announce(ROW_UNDONE_ANNOUNCE);" in undo
    assert '$("#add-row-btn")?.focus({ preventScroll: true });' in undo
    assert "setTimeout(() => {" in js and "}, ROW_UNDO_MS);" in js
    assert "document.querySelectorAll(\".field-add-undo-row\").forEach((el) => el.remove());" in js
    assert "resetFieldRowUndo();" in js[js.index("if (fieldFileInput) fieldFileInput.onchange"):js.index("body.querySelector(\"#data-check-clear\")")]
    assert "resetFieldRowUndo();" in js[js.index("body.querySelector(\"#data-check-clear\")"):js.index("const fw = $(\"#field-wait\")")]
    assert "resetFieldRowUndo();" in js[js.index("S.field.file = null; S.field.flushLogOk"):js.index("S.field.file = null; S.field.flushLogOk") + 300]

    # CSS keeps the form inside narrow screens and hides it with the hidden attribute.
    assert ".field-add-row[hidden]" in css and "display: none !important" in css
    assert ".field-add-undo-row" in css
    assert "flex-wrap: wrap" in css and "min-width: 0" in css
    assert ".field-add-undo-row { display: none !important; }" in css
    assert "http://" not in mod and "https://" not in mod


def test_saved_case_exports_wait_checks_runs_and_reloads_with_hand_added_row():
    parsed = client.post("/api/field/parse_csv", json={"text": BASE_CSV})
    assert parsed.status_code == 200, parsed.text
    data = parsed.json()
    obs = copy.deepcopy(data["observations"]) + [dict(ADDED_ROW)]
    assert len(obs) == 7 and obs[-1]["t_start"] == 24 and obs[-1]["value"] == 7.2
    forecast_day = min(365, max(57, 24 + 6))
    body = dict(
        observations=obs, budget=3, objective="qoi_var", threshold=5,
        geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=forecast_day,
    )
    ran = client.post("/api/field/analyze", json=body)
    assert ran.status_code == 200, ran.text
    result = ran.json()
    assert len(result["observations"]) == 7 and result["diagnostics"]["n_obs"] == 7
    assert result["observations"][-1]["t_start"] == 24 and result["observations"][-1]["value"] == 7.2

    inputs = {k: body[k] for k in (
        "observations", "geometry", "budget", "objective", "threshold",
        "forecast_stagnation_hours", "forecast_day",
    )}
    options = {"flush_log_ok": False, "slow_path": False}
    saved = client.post("/api/case/save", json=dict(
        scenario="field", inputs=inputs, options=options, results=result,
    ))
    assert saved.status_code == 200, saved.text
    saved_json = saved.json()
    case = json.loads(saved_json["text"])
    assert len(case["inputs"]["observations"]) == 7
    assert case["inputs"]["observations"][-1]["t_start"] == 24
    assert case["inputs"]["observations"][-1]["value"] == 7.2
    assert "source" not in case["inputs"]["observations"][-1] or case["inputs"]["observations"][-1].get("source") == "user"
    assert str(saved_json["saved_case"]["sample_days_count"]) == "7"

    # Saved case opens with the row and the rerun uses all 7 rows.
    opened = client.post("/api/case/open", json={"text": saved_json["text"]})
    assert opened.status_code == 200, opened.text
    out = opened.json()
    assert out["scenario"] == "field"
    assert len(out["inputs"]["observations"]) == 7
    assert out["inputs"]["observations"][-1]["t_start"] == 24
    assert out["inputs"]["observations"][-1]["value"] == 7.2
    assert len(out["results"]["observations"]) == 7
    assert out["results"]["diagnostics"]["n_obs"] == 7
    assert out["results"]["observations"][-1]["value"] == 7.2

    # Wait check on the saved case uses the added row: own wait range matches the 7-row run.
    wait = client.post("/api/sample-wait-check", json={
        "scenario": "field", "inputs": out["inputs"], "options": out["options"],
    })
    assert wait.status_code == 200, wait.text
    wdata = wait.json()
    assert wdata["rows"][0]["is_own_wait"] is True
    assert wdata["rows"][0]["wait_hours"] == "72"
    assert wdata["rows"][0]["day_forecast_range"] == _fmt_range(out["results"])
    assert len(list(csv.reader(io.StringIO(wdata["csv"])))) == 6

    # Export includes the added row count in the saved cases CSV.
    exp = client.post("/api/cases/export", json={"cases": [{"name": "added-row.json", "text": saved_json["text"]}]})
    assert exp.status_code == 200, exp.text
    rows = list(csv.reader(io.StringIO(exp.text)))
    header = rows[0]
    assert header[-2:] == ["saved_at", "note"]
    idx = header.index("sample_days_count")
    assert rows[1][idx] == "7"
    assert rows[1][0] == "added-row.json"

    # Run all saved cases runs the same 7-row case and passes.
    run_all = client.post("/api/cases/run-all", json={
        "cases": [{"name": "added-row.json", "text": saved_json["text"]}], "total": 1,
    })
    assert run_all.status_code == 200, run_all.text
    rdata = run_all.json()
    assert rdata["rows"][0]["case_name"] == "added-row.json"
    assert rdata["rows"][0]["result"] == "PASS"
    assert rdata["rows"][0]["day_forecast_range"] == _fmt_range(out["results"])
    assert rdata["rows"][0]["sample_wait_hours"] == "72"
