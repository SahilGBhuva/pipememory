"""Field data file Data check: read-only preview, missing columns, clear, no run started."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
FIELD_JS = ROOT / "web" / "js" / "field_file.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

GOOD_CSV = "day,value\n0,1.5\n4,2.5\n8,3.5\n12,4.5\n16,5.5\n20,6.5\n24,7.5\n"
MISSING_VALUE_CSV = "day,reading\n0,1.5\n2,2.5\n"


def _node(script: str, payload=None) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          input=json.dumps(payload or {}), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_data_check_preview_rows_count_days_missing_column_clear_and_storage():
    good = client.post("/api/field/parse_csv", json={"text": GOOD_CSV})
    assert good.status_code == 200, good.text
    good_data = good.json()
    assert good_data["n_points"] == 7 and good_data["n_used"] == 7
    dc = good_data["data_check"]
    assert dc == {
        "ok": True, "rows_read": 7, "first_day": "0", "last_day": "24",
        "rows": [
            {"day": "0", "value": "1.5"}, {"day": "4", "value": "2.5"},
            {"day": "8", "value": "3.5"}, {"day": "12", "value": "4.5"},
            {"day": "16", "value": "5.5"},
        ],
    }

    # The existing run error message for a missing column is unchanged.
    bad = client.post("/api/field/parse_csv", json={"text": MISSING_VALUE_CSV})
    assert bad.status_code == 422
    assert bad.json()["detail"] == (
        "Line 1: the header must include value (optional: stagnation_hours, detection_limit)."
    )

    script = """
import fs from "node:fs";
const m = await import("./web/js/field_file.js");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const good = data.good;
const goodCheck = m.dataCheckFromParse("good.csv", good);
check(!!goodCheck && goodCheck.ok === true, "good file makes a passing check");
check(m.missingFieldColumns("day,reading\\n0,1\\n")[0] === "value", "missing value column found");
check(m.fieldHeaderLine("# note\\n\\nday,value\\n0,1\\n") === 3, "header line skips comments and blank lines");
check(m.missingFieldColumns("reading,value\\n0,1\\n")[0] === "day", "missing day column found");
check(m.missingFieldColumns("a,b\\n0,1\\n").join(",") === "day,value", "both columns found missing");
check(m.missingFieldColumns("sample_day,result\\n0,1\\n").length === 0, "aliases accepted");
check(m.missingColumnsLine(["value"]) === "Missing column: value.", "one missing column line");
check(m.missingColumnsLine(["day", "value"]) === "Missing columns: day, value.", "two missing columns line");

const html = m.fieldFileHtml({ name: "good.csv", check: goodCheck, warnings: [] });
check(html.includes('<h3 id="data-check-h">Data check</h3>'), "Data check heading");
check(html.includes("Field data file: <b>good.csv</b>"), "file name in the block");
check(html.includes(">Data looks ready.<"), "ready line");
check(html.includes("Rows read: <b>7</b>"), "row count");
check(html.includes("First day: <b>0</b>") && html.includes("Last day: <b>24</b>"), "first and last day");
check(html.includes("<caption>First 5 rows: day and value columns</caption>"), "caption names columns");
check((html.match(/<th scope="col">/g) || []).length === 2, "two column headings");
const tbody = html.slice(html.indexOf("<tbody>"), html.indexOf("</tbody>"));
check((tbody.match(/<tr>/g) || []).length === 5, "first 5 rows only");
check(tbody.includes("<td>0</td><td>1.5</td>") && tbody.includes("<td>16</td><td>5.5</td>"), "preview values");
check(!tbody.includes("<td>20</td>") && !tbody.includes("<td>24</td>"), "sixth and later rows left out");
check(html.includes('id="data-check-clear"') && html.includes('type="button">CLEAR FILE</button>'), "clear button");
check(!/<table[^>]*>[\\s\\S]*<button/.test(html.slice(html.indexOf("<table"), html.indexOf("</table>"))), "no button in table");
check(!html.includes("aria-live"), "no extra live region in the block");

const badCheck = m.dataCheckError("bad.csv", m.missingColumnsLine(["value"]));
const badHtml = m.fieldFileHtml({ name: "bad.csv", check: badCheck, warnings: [] });
check(badHtml.includes(">This file cannot be used.<"), "bad file status");
check(badHtml.includes('<p class="data-check-detail" id="data-check-detail">Missing column: value.</p>'), "missing column line");
check(!badHtml.includes("data-check-table"), "no table for a bad file");
check(badHtml.includes("CLEAR FILE"), "clear still present for a bad file");
check(m.dataCheckAnnouncement(goodCheck).includes("Data check") && m.dataCheckAnnouncement(goodCheck).includes("Data looks ready."), "good announcement");
check(m.dataCheckAnnouncement(badCheck).includes("This file cannot be used.") && m.dataCheckAnnouncement(badCheck).includes("Missing column: value."), "bad announcement");
check(m.fieldFileHtml(null) === "" && !m.fieldFileHtml(null).includes("data-check"), "clear removes the block");

// A pending check survives a refresh and never stores the raw file text.
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const storage = new MemoryStorage();
const rec = m.pendingDataCheckRecord({
  name: "good.csv", check: goodCheck, warnings: [], observations: good.observations,
  forecast_day: good.forecast_day,
});
check(!!rec && m.writeDataCheck(storage, rec), "pending check stored");
const raw = storage.getItem(m.DATA_CHECK_KEY);
check(raw.includes("good.csv") && raw.includes("Rows read") === false && raw.includes("\\"rows_read\\":7"), "stored preview data");
check(!raw.includes("day,value") && !raw.includes("raw_file") && !raw.includes("file_text"), "raw upload text not stored");
const back = m.readDataCheck(storage);
check(!!back && back.name === "good.csv" && back.check.rows_read === 7, "pending check read back");
check(back.check.first_day === "0" && back.check.last_day === "24", "days read back");
check(back.observations.length === 7 && back.observations[1].value === 2.5, "parsed rows kept for Recompute");
check(m.clearDataCheck(storage) && m.readDataCheck(storage) === null, "clear removes stored check");
const damaged = new MemoryStorage();
damaged.setItem(m.DATA_CHECK_KEY, "{not json");
check(m.readDataCheck(damaged) === null, "damaged pending check is ignored");
const throwing = { getItem() { throw new Error("denied"); }, setItem() { throw new Error("denied"); }, removeItem() { throw new Error("denied"); } };
check(m.readDataCheck(throwing) === null && m.writeDataCheck(throwing, rec) === null && m.clearDataCheck(throwing) === false, "blocked storage is silent");
console.log("data check checks passed");
"""
    out = _node(script, {"good": good_data})
    assert "data check checks passed" in out


def test_data_check_ui_wiring_is_read_only_local_and_one_announcement():
    mod = FIELD_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in field_file.js"
    assert 'DATA_CHECK_TITLE = "Data check"' in mod
    assert 'DATA_CHECK_READY = "Data looks ready."' in mod
    assert 'DATA_CHECK_BAD = "This file cannot be used."' in mod
    assert 'DATA_CHECK_CLEAR_TEXT = "CLEAR FILE"' in mod
    assert 'DATA_CHECK_KEY = "pm-data-check"' in mod
    assert 'from "./field_file.js"' in js
    assert "fieldFileHtml(S.field.file)" in js

    handler_start = js.index("if (fieldFileInput) fieldFileInput.onchange = async")
    handler_end = js.index("body.querySelector(\"#data-check-clear\")", handler_start)
    handler = js[handler_start:handler_end]
    assert "f.text()" in handler and handler.count("f.text()") == 1, "file is read once"
    assert "FIELD_FILE_URL" in handler and "/api/field/analyze" not in handler
    assert "refresh(" not in handler and "runCustom(" not in handler, "file check must not start a run"
    assert "renderCh2()" in handler
    assert "announce(line ? `${checkLine} ${line}` : checkLine)" in handler
    assert "S.field.budget =" not in handler and "S.field.objective =" not in handler
    assert "S.field.res =" not in handler, "result untouched by the check"
    clear_start = handler_end
    clear_block = js[clear_start:js.index("const fw = $(\"#field-wait\")", clear_start)]
    assert "S.field.file = null" in clear_block
    assert "clearDataCheck(lastRunStorage())" in clear_block
    assert "announce(DATA_CHECK_CLEAR_ANNOUNCE)" in clear_block
    assert "refresh(" not in clear_block, "clear must not start a run"
    assert js.count("warningAnnouncement(f.name") == 1
    assert js.count("startLine: line") == 1
    assert "function restorePendingDataCheck()" in js
    restore_start = js.index("function restorePendingDataCheck()")
    restore_block = js[restore_start:js.index("// On page load", restore_start)]
    assert "readDataCheck(lastRunStorage())" in restore_block
    assert "refresh(" not in restore_block and "runCustom(" not in restore_block
    assert restore_block.count("announce(") == 1, "one announcement when the block is restored"
    boot_start = js.index("const restoredCheck = restorePendingDataCheck();")
    boot_block = js[boot_start:js.index("window.dispatchEvent", boot_start)]
    assert "const restoredLast = await restoreLastRun();" in boot_block
    assert "if (!restoredLast) await refresh();" in boot_block
    assert "if (!restoredCheck)" in boot_block
    assert "clearDataCheck(lastRunStorage())" in js, "a finished run clears the pending check"
    assert ".data-check" in css and ".data-check-table" in css and ".data-check-clear" in css
    print_css = css[css.index("@media print"):]
    assert "#field-file-host" in print_css
    assert "box-sizing: border-box" in css
