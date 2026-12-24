"""Edit a typed Field row value: validation, data check re-run, clear result, undo, long read-only, saved case."""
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


def test_edit_row_helpers_validation_undo_readonly_and_pending_storage():
    parsed = client.post("/api/field/parse_csv", json={"text": BASE_CSV})
    assert parsed.status_code == 200, parsed.text
    base = parsed.json()
    check = {"ok": True, **base["data_check"], "name": "lab.csv", "seconds": 0.123}
    zero_obs = copy.deepcopy(base["observations"])
    zero_obs[2]["value"] = 0
    payload = {
        "base": base, "check": check, "obs_count": len(base["observations"]),
        "backend_zero_warnings": S.field_data_warnings([
            {"day": o["t_start"], "value": o["value"]} for o in zero_obs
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
const cols = { day: "day", value: "value" };

// Exact wording and constants required by the UI.
check(m.ROW_TIME_READONLY_LINE === "The time cannot be edited. To use a different time, add a row and undo the wrong one.", "time read-only line");
check(m.FIELD_READONLY_LINE === "Long files are read-only. To fix a value, use a smaller file.", "long read-only line");
check(m.FIELD_TABLE_EDITABLE_LIMIT === 200, "editable row limit stays 200");
check(m.ROW_UNDO_TEXT === "UNDO" && m.ROW_UNDO_MS === 10000, "undo label and 10 seconds");
check(m.VALUE_CHANGED_ANNOUNCE === "Value changed." && m.VALUE_UNDONE_ANNOUNCE === "Value change undone.", "one save and one undo announcement");

// Good values pass with the same value rules as the data check.
const good = m.validateRowValue({ valueText: "9.4", rowNumber: 3, columns: cols });
check(good.ok === true && good.value === 9.4 && good.valueText === "9.4" && good.dlOverride === null && good.error === "", "good number passes");
const nd = m.validateRowValue({ valueText: "ND", rowNumber: 3 });
check(nd.ok === true && nd.value === null && nd.valueText === "ND", "ND passes");
const lt = m.validateRowValue({ valueText: "<0.8", rowNumber: 3 });
check(lt.ok === true && lt.value === null && lt.dlOverride === 0.8 && lt.valueText === "<0.8", "<DL passes");
check(m.validateRowValue({ valueText: "n.d.", rowNumber: 3 }).ok === true && m.validateRowValue({ valueText: "bdl", rowNumber: 3 }).ok === true, "ND aliases pass");

// Missing, not-a-number, negative and above-solubility values are refused with the old value wording.
const badCases = [
  ["", "Row 3: enter the lab result, or ND for a non-detect."],
  ["   ", "Row 3: enter the lab result, or ND for a non-detect."],
  ["abc", "Row 3: the result must be a number, ND or <DL."],
  ["<abc", "Row 3: the result must be a number, ND or <DL."],
  ["<0", "Row 3: the result must be a number, ND or <DL."],
  ["-2", "Row 3: measured value must be a non-negative number (blank or 'ND' for a non-detect)."],
  ["2000000", "Row 3: value 2000000 µg/L is above the solubility of benzene in water (at most 1.79e+06 µg/L). Check the units."],
];
for (const [text, expected] of badCases) {
  const got = m.validateRowValue({ valueText: text, rowNumber: 3, columns: cols });
  check(got.ok === false, "refused: " + JSON.stringify(text));
  check(got.error === expected && got.errors.value === expected, "wording for " + JSON.stringify(text) + ": " + got.error);
  check(obs.length === data.obs_count && obs[2].value === 3.1, "old value stays before a passing save");
}

// Apply a passing value change and undo it with the saved snapshot.
const edited = obs.map((o) => ({ ...o }));
const row = edited[2];
const snapshot = m.applyEditedValue(row, good);
check(row.value === 9.4 && row.dl === 0.5, "passing edit changes the value");
check(JSON.stringify(snapshot) === JSON.stringify({ oldValue: 3.1, oldDl: 0.5, oldSource: "user" }), "undo snapshot");
m.restoreEditedRow(row, snapshot);
check(row.value === 3.1 && row.dl === 0.5 && row.source === "user", "undo puts the old value back");
// <DL also restores the old value and detection limit on undo.
const row2 = { ...obs[2] };
const snap2 = m.applyEditedValue(row2, lt);
check(row2.value === null && row2.dl === 0.8, "<DL sets censored value and DL");
m.restoreEditedRow(row2, snap2);
check(row2.value === 3.1 && row2.dl === 0.5, "undo restores old value and DL after <DL");
// Undo restores a non-user source too.
const row3 = { ...obs[2], source: "simulated" };
const snap3 = m.applyEditedValue(row3, good);
m.restoreEditedRow(row3, snap3);
check(row3.source === "simulated", "undo restores source");

// Data check re-runs with the same row count and read time, and its preview shows the new value.
edited[2].value = 9.4;
const nextCheck = m.dataCheckAfterValueChange(checkData, edited, 2, good.valueText);
check(nextCheck.rows_read === 6 && nextCheck.first_day === "0" && nextCheck.last_day === "20", "count and days stay");
check(nextCheck.rows_read === checkData.rows_read && nextCheck.seconds === checkData.seconds, "row count and read time stay");
check(nextCheck.rows.length === 5 && nextCheck.rows[0].day === "0" && nextCheck.rows[0].value === "1.2", "other preview rows stay");
check(nextCheck.rows[2].day === "8" && nextCheck.rows[2].value === "9.4", "preview row re-ran with new value");
check(m.dataCheckAfterValueChange(null, edited, 2) === null, "no check made from nothing");
const cutCheck = { ...checkData, rows_read: 20000, cut: true, rows_in_file: 20001, seconds: 0.8 };
const bigObs = Array.from({ length: 20000 }, (_, i) => ({ t_start: i, tau: 3, value: 1, dl: 0.5, sampled: true, source: "user" }));
const cutNext = m.dataCheckAfterValueChange(cutCheck, bigObs, 1, "2.4");
check(cutNext.rows_read === 20000 && cutNext.seconds === 0.8 && cutNext.cut === true && cutNext.rows_in_file === 20001, "cut and read time stay");

// Warnings re-run in the backend's words.
const zeroObs = edited.map((o) => ({ ...o }));
zeroObs[2].value = 0;
const frontWarn = m.fieldDataWarnings(zeroObs);
check(frontWarn.includes("Value 0 µg/L on day 8 is zero or below zero."), "zero warning after edit");
check(JSON.stringify(frontWarn) === JSON.stringify(data.backend_zero_warnings), "warnings match backend");

// Long files show the read-only line once in the data check area; smaller files do not.
const longCheck = { ...checkData, rows_read: 201, last_day: "250", rows: checkData.rows };
const longHtml = m.fieldFileHtml({ name: "long.csv", check: longCheck, warnings: [] });
check(longHtml.split(m.FIELD_READONLY_LINE).length - 1 === 1, "read-only line once");
check(longHtml.includes('id="data-check-readonly"'), "read-only line id");
check(longHtml.indexOf('id="data-check-readonly"') < longHtml.indexOf('id="data-check-table"'), "read-only line in data check area");
check(longHtml.includes('id="data-check-time"'), "read line stays");
const cutLong = m.fieldFileHtml({ name: "lab-20001.csv", check: { ...longCheck, rows_read: 20000, first_day: "0", cut: true, rows_in_file: 20001 }, warnings: [] });
check(cutLong.split(m.FIELD_READONLY_LINE).length - 1 === 1 && cutLong.includes("This file is long. The tool reads the first 20,000 rows."), "cut long file has both lines");
for (const n of [1, 6, 200]) {
  const html = m.fieldFileHtml({ name: "small.csv", check: { ...checkData, rows_read: n }, warnings: [] });
  check(!html.includes(m.FIELD_READONLY_LINE) && !html.includes('id="data-check-readonly"'), "small file has no read-only line: " + n);
}

// Pending storage keeps the edited value, check and read time across a refresh.
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const storage = new MemoryStorage();
const rec = m.pendingDataCheckRecord({
  name: "lab.csv", check: nextCheck, warnings: [], observations: edited,
  forecast_day: base.forecast_day, columns: cols,
});
check(!!rec && m.writeDataCheck(storage, rec), "pending check stored after edit");
const back = m.readDataCheck(storage);
check(back.name === "lab.csv" && back.check.rows_read === 6 && back.check.seconds === 0.123, "pending check count and time reload");
check(back.check.rows[2].value === "9.4", "pending check preview reloads new value");
check(back.observations.length === 6 && back.observations[2].value === 9.4, "pending observation reloads new value");
check(JSON.stringify(back.columns) === JSON.stringify(cols), "pending column names reload");
m.clearDataCheck(storage);
check(m.readDataCheck(storage) === null, "clear removes pending edit");
console.log("OK");
"""
    out = _node(script, payload)
    assert out.strip() == "OK", out


def test_edit_row_wiring_keyboard_time_readonly_clear_result_and_undo_ui():
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    mod = FIELD_JS.read_text(encoding="utf-8")

    for name in ("validateRowValue", "dataCheckAfterValueChange", "applyEditedValue", "restoreEditedRow",
                 "VALUE_CHANGED_ANNOUNCE", "VALUE_UNDONE_ANNOUNCE", "ROW_TIME_READONLY_LINE"):
        assert name in js, name
    assert "ROW_TIME_READONLY_LINE" in mod and "FIELD_READONLY_LINE" in mod

    # Editable row cells: selectable value button and input, non-editable named time cell, no time input.
    field_row = js[js.index("function fieldObsRowHtml(o, i)"):js.index("function renderFieldRows(tbody, obs, token)")]
    assert 'data-k="t_start"' not in field_row and "<input type=\"number\" min=\"0\" max=\"365\"" not in field_row
    assert 'data-time-try="${i}"' in field_row and 'data-value-edit="${i}"' in field_row and 'data-value-input="${i}"' in field_row
    for line in ('aria-labelledby="fi-row-${i + 1} fi-h-start"',
                 'aria-labelledby="fi-row-${i + 1} fi-h-value"',
                 'fi-value-${i + 1}',
                 '<span class="sr-only" id="fi-row-${i + 1}">Row ${i + 1}</span>'):
        assert line in js, line
    assert "field-value-cell" in js and "field-value-note" in js and "fi-time-note-${i + 1}" in js
    assert "field-try" not in js

    # Click or Enter opens the input with the current value; Escape cancels; Tab/blur saves.
    start = js.index("function startFieldValueEdit(i)")
    end = js.index("function renderCh2()", start)
    edit = js[start:end]
    assert "fieldValueEdit = { row: o };" in edit
    assert "fieldValueEdit = null;" in edit and "fieldValueError = null;" in edit
    assert "inp.focus({ preventScroll: true }); inp.select();" in edit
    assert "function commitFieldValueEdit(row, input, opts = {})" in edit
    assert "validateRowValue({ valueText: input.value, rowNumber: idx + 1, columns: S.field.file?.columns || null })" in edit
    assert "fieldValueError = { row, text: res.error };" in edit
    assert "note.textContent = res.error; note.hidden = false;" in edit
    assert "input.setAttribute(\"aria-invalid\", \"true\");" in edit
    assert edit.index("if (!res.ok)") < edit.index("applyEditedValue(row, res);")
    assert "applyEditedValue(row, res);" in edit
    assert "dataCheckAfterValueChange(prevCheck, S.field.obs, idx, res.valueText)" in edit
    assert "S.field.file.check = nextCheck;" in edit and "S.field.file.warnings = nextWarnings;" in edit
    assert "storePendingFieldCheck(S.field.file.name, nextCheck," in edit
    assert "clearFieldResultForDataChange();" in edit
    assert 'fieldRowUndo = { kind: "edit", row, oldValue, oldDl, oldSource, prevCheck, prevWarnings, prevForecastDay };' in edit
    assert "startFieldRowUndoTimer(fieldRowUndo);" in edit
    assert "announce(VALUE_CHANGED_ANNOUNCE);" in edit
    assert js.count("announce(VALUE_CHANGED_ANNOUNCE)") == 1
    assert "function cancelFieldValueEdit(i)" in edit
    assert 'obsTable.addEventListener("keydown"' in js
    assert 'if (ev.key === "Enter")' in js and 'commitFieldValueEdit(row, inp, { via: "enter" })' in js
    assert 'else if (ev.key === "Escape")' in js and "cancelFieldValueEdit(i);" in js
    assert 'obsTable.addEventListener("focusout"' in js
    assert 'commitFieldValueEdit(row, inp, { via: "blur", nextFocus: fieldFocusTarget(ev.relatedTarget) })' in js
    assert "focusFieldAfterRender(opts.nextFocus);" in edit
    assert "valueBtn.dataset.valueEdit" in js and "startFieldValueEdit(+valueBtn.dataset.valueEdit)" in js
    assert "timeBtn.dataset.timeTry" in js and "showFieldTimeNote(+timeBtn.dataset.timeTry)" in js
    assert "announce(ROW_TIME_READONLY_LINE);" in js
    assert 'document.querySelectorAll("#obs-tbody .field-time-note").forEach((p) => { p.hidden = true; });' in js

    # Undo line sits after the changed row for 10 seconds with the case delete undo look; undo restores value.
    undo_start = js.index("function undoFieldEditedRow()")
    undo = js[undo_start:js.index("function startFieldValueEdit(i)", undo_start)]
    assert "restoreEditedRow(entry.row, entry);" in undo
    assert "S.field.file.check = entry.prevCheck;" in undo
    assert "S.field.file.warnings = entry.prevWarnings;" in undo
    assert "S.field.forecastDay = entry.prevForecastDay;" in undo
    assert "storePendingFieldCheck(S.field.file.name, S.field.file.check," in undo
    assert "clearFieldResultForDataChange();" in undo
    assert "renderCh2();" in undo
    assert "announce(VALUE_UNDONE_ANNOUNCE);" in undo
    assert js.count("announce(VALUE_UNDONE_ANNOUNCE)") == 1
    assert "if (entry.kind === \"edit\") undoFieldEditedRow();" in js
    assert "id=\"field-edit-undo\"" in js and "Row changed." in js
    assert "field-add-undo-row field-edit-undo-row" in js
    assert "case-delete-line case-delete-undo-line" in js
    assert "fieldObsRowHtml(o, i) + (fieldRowUndo && fieldRowUndo.row === o ? fieldUndoRowHtml() : \"\")" in js
    assert "setTimeout(() => {" in js and "}, ROW_UNDO_MS);" in js
    assert "fieldValueEdit = null;" in js[js.index("function resetFieldRowUndo()"):js.index("function fieldUndoRowHtml()")]

    # Long deferred rows stay read-only and have no edit controls; exact line is in the data check.
    plain = js[js.index("function fieldObsPlainRowHtml(o)"):js.index("function fieldObsRowHtml(o, i)")]
    assert "data-value-edit" not in plain and "data-time-try" not in plain and "<input" not in plain and "<button" not in plain
    assert "Number(c.rows_read) > FIELD_TABLE_EDITABLE_LIMIT" in mod
    assert 'id="data-check-readonly"' in mod and "FIELD_READONLY_LINE" in mod

    # CSS: text-like cells, inline note under the cell, read-only line, same undo look, print hides undo.
    for needle in (".field-cell-display", ".field-value-input", ".field-cell-note", ".field-cell-note[hidden]",
                   ".field-time-note", ".data-check-readonly", "overflow-wrap: anywhere"):
        assert needle in css, needle
    assert ".field-add-undo-row { display: none !important; }" in css
    assert "http://" not in mod and "https://" not in mod
    assert "http://" not in css and "https://" not in css


def test_saved_case_export_wait_check_run_all_and_reload_keep_edited_value():
    parsed = client.post("/api/field/parse_csv", json={"text": BASE_CSV})
    assert parsed.status_code == 200, parsed.text
    base_data = parsed.json()
    base_obs = copy.deepcopy(base_data["observations"])
    forecast_day = min(365, max(57, 20 + 6))
    body = dict(
        observations=base_obs, budget=3, objective="qoi_var", threshold=5,
        geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=forecast_day,
    )
    base_run = client.post("/api/field/analyze", json=body)
    assert base_run.status_code == 200, base_run.text
    base_result = base_run.json()

    edited_obs = copy.deepcopy(base_obs)
    assert edited_obs[2]["t_start"] == 8 and edited_obs[2]["value"] == 3.1
    edited_obs[2]["value"] = 9.4
    edited_body = dict(body, observations=edited_obs)
    ran = client.post("/api/field/analyze", json=edited_body)
    assert ran.status_code == 200, ran.text
    result = ran.json()
    assert len(result["observations"]) == 6 and result["diagnostics"]["n_obs"] == 6
    assert result["observations"][2]["t_start"] == 8 and result["observations"][2]["value"] == 9.4
    assert result["qoi"]["quantiles"] != base_result["qoi"]["quantiles"]

    inputs = {k: edited_body[k] for k in (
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
    assert len(case["inputs"]["observations"]) == 6
    assert case["inputs"]["observations"][2]["value"] == 9.4
    assert str(saved_json["saved_case"]["sample_days_count"]) == "6"

    # Saved case opens with the new value and the rerun uses it.
    opened = client.post("/api/case/open", json={"text": saved_json["text"]})
    assert opened.status_code == 200, opened.text
    out = opened.json()
    assert out["scenario"] == "field"
    assert len(out["inputs"]["observations"]) == 6
    assert out["inputs"]["observations"][2]["t_start"] == 8
    assert out["inputs"]["observations"][2]["value"] == 9.4
    assert out["results"]["observations"][2]["value"] == 9.4
    assert out["results"]["diagnostics"]["n_obs"] == 6
    assert out["results"]["qoi"]["quantiles"] != base_result["qoi"]["quantiles"]

    # Wait check on the saved case uses the new value: own wait range matches the edited run, not the old one.
    wait = client.post("/api/sample-wait-check", json={
        "scenario": "field", "inputs": out["inputs"], "options": out["options"],
    })
    assert wait.status_code == 200, wait.text
    wdata = wait.json()
    assert wdata["rows"][0]["is_own_wait"] is True
    assert wdata["rows"][0]["wait_hours"] == "72"
    assert wdata["rows"][0]["day_forecast_range"] == _fmt_range(out["results"])
    assert wdata["rows"][0]["day_forecast_range"] != _fmt_range(base_result)
    assert len(list(csv.reader(io.StringIO(wdata["csv"])))) == 6

    # Export includes the edited case row with its count and edited-run forecast values.
    exp = client.post("/api/cases/export", json={"cases": [{"name": "edited-row.json", "text": saved_json["text"]}]})
    assert exp.status_code == 200, exp.text
    rows = list(csv.reader(io.StringIO(exp.text)))
    header = rows[0]
    assert header[-2:] == ["saved_at", "note"]
    idx = header.index("sample_days_count")
    assert rows[1][idx] == "6"
    assert rows[1][0] == "edited-row.json"
    q = out["results"]["qoi"]["quantiles"]
    assert abs(float(rows[1][header.index("forecast_low")]) - q["q05"]) < 1e-3
    assert abs(float(rows[1][header.index("forecast_high")]) - q["q95"]) < 1e-3

    # Run all saved cases runs the edited case and passes with the same range.
    run_all = client.post("/api/cases/run-all", json={
        "cases": [{"name": "edited-row.json", "text": saved_json["text"]}], "total": 1,
    })
    assert run_all.status_code == 200, run_all.text
    rdata = run_all.json()
    assert rdata["rows"][0]["case_name"] == "edited-row.json"
    assert rdata["rows"][0]["result"] == "PASS"
    assert rdata["rows"][0]["day_forecast_range"] == _fmt_range(out["results"])
