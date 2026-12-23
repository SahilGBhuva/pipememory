"""Data problems panel: every row problem, cap, focus target, long files, CSV and empty state."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_JS = ROOT / "web" / "js" / "data_problems.js"
FIELD_JS = ROOT / "web" / "js" / "field_file.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"

PROBLEM_CSV = """# field export
day,value
0,1.5
4,2.5
,3.0
8,abc
bad,4.5
12,-2
8,5.0
"""


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_problem_scan_types_count_cap_html_csv_and_table_indexes():
    script = f"""
const m = await import({json.dumps(DATA_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const same = (a, b, msg) => check(JSON.stringify(a) === JSON.stringify(b), msg + ": " + JSON.stringify(a) + " != " + JSON.stringify(b));

// Exact plain words and panel strings.
same(m.DATA_PROBLEMS_TITLE, "Data problems", "title");
same(m.DATA_PROBLEMS_FIX_TEXT, "FIX THIS ROW", "fix text");
same(m.DATA_PROBLEMS_EXPORT_TEXT, "EXPORT PROBLEM ROWS", "export text");
same(m.DATA_PROBLEMS_LONG_LINE, "Long files are read-only. To fix a value, use a smaller file.", "long line");
same(m.DATA_PROBLEMS_COLUMNS, ["Row", "Time", "Value", "What is wrong"], "columns");
same(m.DATA_PROBLEMS_CSV_COLUMNS, ["row", "time", "value", "problem"], "csv columns");
same(m.PROBLEM_EMPTY_CELL, "Empty cell.", "empty words");
same(m.PROBLEM_TIME_NOT_NUMBER, "Time is not a number.", "time words");
same(m.PROBLEM_VALUE_NOT_NUMBER, "Value is not a number.", "value words");
same(m.PROBLEM_NEGATIVE_VALUE, "Negative value.", "negative words");
same(m.PROBLEM_TIME_ORDER, "Time is not later than the one above.", "order words");
same(m.PROBLEM_FILE_TOO_SHORT, "File is too short to use.", "short words");
same(m.problemCountLine(1), "1 row needs a fix.", "one row count");
same(m.problemCountLine(5), "5 rows need a fix.", "many rows count");
same(m.problemCapLine(200), "", "no cap line at 200");
same(m.problemCapLine(250), "Showing the first 200 of 250 problem rows.", "cap line");

// Every requested problem type in file order, with its row number, time and value.
const scan = m.scanFieldProblems({json.dumps(PROBLEM_CSV)});
same(scan.problems.map((p) => [p.row, p.time, p.value, p.problem]), [
  [3, "", "3.0", "Empty cell."],
  [4, "8", "abc", "Value is not a number."],
  [5, "bad", "4.5", "Time is not a number."],
  [6, "12", "-2", "Negative value."],
  [7, "8", "5.0", "Time is not later than the one above."],
], "all problem types in file order");
same(m.problemRowCount(scan.problems), 5, "five rows need a fix");
check(scan.drafts.length === 7, "one draft row per file row");
check(scan.drafts[2].t_start === "" && scan.drafts[3].value === "abc" && scan.drafts[4].t_start === "bad"
  && scan.drafts[5].value === -2, "draft rows keep raw bad cells for the table");
same(scan.drafts[0], {{ t_start: 0, tau: 3, value: 1.5, dl: 0.5, sampled: true, source: "user" }}, "good draft row");

// A row with two problems lists both, but counts as one row that needs a fix.
const both = m.scanFieldProblems("day,value\\n0,1\\nbad,abc\\n");
same(both.problems.map((p) => p.problem), ["Time is not a number.", "Value is not a number."], "two problems on one row");
same(m.problemRowCount(both.problems), 1, "one row for two problems");
check(m.dataProblemsHtml(both.problems).includes(">1 row needs a fix.<"), "singular count for one bad row");

// A file too short to use (header only or empty) gets one clear file problem; no row exists to fix.
for (const shortText of ["day,value\\n", "", "# only a comment\\n"]) {{
  const short = m.scanFieldProblems(shortText);
  same(short.problems.map((p) => [p.row, p.problem]), [[1, "File is too short to use."]], "short file problem");
  same(short.drafts, [], "no drafts for a short file");
  const shortHtml = m.dataProblemsHtml(short.problems, {{ rowsCount: 0 }});
  check(shortHtml.includes("File is too short to use."), "short file shown");
  check(!shortHtml.includes("FIX THIS ROW"), "no fix button without a table row");
}}
check(m.scanFieldProblems("day,reading\\n0,1\\n").problems.length === 0, "missing column handled by data check");

// Clean files and the empty state stay closed and show nothing.
const cleanScan = m.scanFieldProblems("day,value\\n0,1.5\\n4,2.5\\n8,3.5\\n");
same(cleanScan.problems, [], "clean file has no problems");
same(m.dataProblemsHtml([]), "", "empty state shows nothing");
same(m.dataProblemsHtml(null), "", "null state shows nothing");
same(m.dataProblemsHtml(undefined), "", "undefined state shows nothing");

// Small file: every listed row has FIX THIS ROW pointing at its Field table row.
const mapped = m.assignProblemTableIndexes(scan.problems, scan.rows, scan.drafts, true);
same(mapped.problems.map((p) => p.tableIndex), [2, 3, 4, 5, 6], "draft rows map to table order");
const html = m.dataProblemsHtml(mapped.problems, {{ rowsCount: 7 }});
check(html.includes('id="data-problems"') && html.includes('<h3 id="data-problems-h">Data problems</h3>'), "panel heading");
check(html.includes('id="data-problems-count">5 rows need a fix.<'), "count line above the table");
check(html.indexOf('id="data-problems-count"') < html.indexOf('id="data-problems-table"'), "count above table");
check(html.includes('id="data-problems-export"') && html.includes(">EXPORT PROBLEM ROWS</button>"), "export button");
check(html.includes("<caption>Data problems: one row per problem, in file order</caption>"), "caption");
for (const head of ["Row", "Time", "Value", "What is wrong"]) check(html.includes(">" + head + "</th>"), "column " + head);
check((html.match(/class="data-problem-row"/g) || []).length === 5, "one table row per problem");
check((html.match(/data-problem-fix=/g) || []).length === 5, "one fix button per listed row");
check((html.match(/>FIX THIS ROW<\\/button>/g) || []).length === 5, "fix button words");
check(html.includes('data-problem-fix="2"') && html.includes('data-problem-fix="6"'), "fix target indexes");
check(!html.includes("Showing the first 200"), "no cap line for a small file");
check(html.includes('class="data-problems-table has-fix"'), "fix table class");
check(!html.includes("aria-live"), "no extra live region in the panel");

// Table index mapping for a normal parsed file sorts by time and keeps the first duplicate day.
const obs = [{{ t_start: 0 }}, {{ t_start: 4 }}, {{ t_start: 8 }}, {{ t_start: 12 }}];
const sortedMap = m.assignProblemTableIndexes(scan.problems, scan.rows, obs, false);
same(sortedMap.problems.map((p) => p.tableIndex), [null, 2, null, 3, 2], "parsed file maps by day");
const headers = m.scanFieldProblems("day,value\\n10,2\\n0,1\\n");
const sorted = m.assignProblemTableIndexes(headers.problems, headers.rows, [{{ t_start: 0 }}, {{ t_start: 10 }}], false);
same(sorted.problems.map((p) => [p.row, p.problem, p.tableIndex]), [[2, "Time is not later than the one above.", 0]], "out-of-order parsed row maps to sorted table row");

// Fixing a value in the raw row list rebuilds the problems and clears that row.
const editedRows = scan.rows.map((r) => (r.row === 4 ? {{ ...r, value: "2.0" }} : r));
const edited = m.problemsFromFieldRows(editedRows);
check(!edited.some((p) => p.row === 4 && p.problem === "Value is not a number."), "value fix clears the value problem");
check(edited.some((p) => p.row === 5 && p.problem === "Time is not a number."), "other problems stay");
const undo = m.problemsFromFieldRows(scan.rows);
same(undo.map((p) => [p.row, p.problem]), scan.problems.map((p) => [p.row, p.problem]), "undo rebuilds the same problems");

// Long files: the read-only line replaces every button; there is no fix button anywhere.
const longHtml = m.dataProblemsHtml(mapped.problems, {{ rowsCount: 201 }});
check(longHtml.includes(">Long files are read-only. To fix a value, use a smaller file.</p>"), "long file line");
check(!longHtml.includes("FIX THIS ROW") && !longHtml.includes("data-problem-fix"), "long file has no fix button");
check(!longHtml.includes("data-problems-table has-fix"), "long file table has no action column");
check(longHtml.includes(">EXPORT PROBLEM ROWS</button>"), "long file can still export problem rows");
check((longHtml.match(/class="data-problem-row"/g) || []).length === 5, "long file lists rows");

// 250 problem rows: show 200, count all 250, then the cap line; CSV writes every row.
const manyRows = ["day,value"];
for (let i = 0; i < 250; i++) manyRows.push(String(i * 2) + ",-1");
const many = m.scanFieldProblems(manyRows.join("\\n") + "\\n");
check(many.problems.length === 250 && many.problems[0].row === 1 && many.problems[249].row === 250, "250 problems found");
const manyMapped = m.assignProblemTableIndexes(many.problems, many.rows, many.drafts, true).problems;
const capHtml = m.dataProblemsHtml(manyMapped, {{ rowsCount: 100 }});
check((capHtml.match(/class="data-problem-row"/g) || []).length === 200, "only 200 problem rows shown");
check(capHtml.includes('id="data-problems-count">250 rows need a fix.<'), "all 250 counted");
check(capHtml.includes('id="data-problems-more">Showing the first 200 of 250 problem rows.<'), "cap line exact");
check(capHtml.indexOf("</table>") < capHtml.indexOf("Showing the first 200 of 250 problem rows."), "cap line after the table");
check(capHtml.includes("FIX THIS ROW"), "short file with 250 problem rows keeps fix buttons");
const capLongHtml = m.dataProblemsHtml(manyMapped, {{ rowsCount: 250 }});
check(capLongHtml.includes("Long files are read-only. To fix a value, use a smaller file."), "long capped file line");
check(!capLongHtml.includes("FIX THIS ROW"), "long capped file has no button");
check(capLongHtml.includes("Showing the first 200 of 250 problem rows."), "long capped file cap line");

// CSV: same four columns, plain commas and quotes, name and rows match the list.
same(m.problemsCsvName(new Date("2026-12-23T12:00:00Z")), "pipememory-problems-2026-12-23.csv", "csv name");
same(m.problemCsvField("plain"), "plain", "plain csv field");
same(m.problemCsvField('a,b'), '\\"a,b\\"', "comma quoted");
same(m.problemCsvField('say \\"hi\\"'), '\\"say \\"\\"hi\\"\\"\\"', "quotes doubled");
same(m.problemCsvField("line1\\nline2"), '\\"line1\\nline2\\"', "newline quoted");
const csv = m.problemsCsv(scan.problems);
const csvLines = csv.trimEnd().split("\\n");
same(csvLines[0], "row,time,value,problem", "csv header");
same(csvLines.slice(1), [
  "3,,3.0,Empty cell.",
  "4,8,abc,Value is not a number.",
  "5,bad,4.5,Time is not a number.",
  "6,12,-2,Negative value.",
  "7,8,5.0,Time is not later than the one above.",
], "csv rows match the list");
check(csv.endsWith("\\n"), "csv ends with a newline");
const csvMany = m.problemsCsv(many.problems).trimEnd().split("\\n");
check(csvMany.length === 251, "csv has every problem row, not only 200");
const tricky = m.problemsCsv([{{ row: 2, time: "4", value: 'a,\\"b\\"', problem: "Value is not a number." }}]);
check(tricky.includes('2,4,\\"a,\\"\\"b\\"\\"\\",Value is not a number.'), "tricky value quoted in csv");
const escHtml = m.dataProblemsHtml([{{ row: 2, time: "<t>", value: 'a&"b"', problem: "Value is not a number.", tableIndex: 1 }}], {{ rowsCount: 3 }});
check(escHtml.includes("&lt;t&gt;") && escHtml.includes("a&amp;&quot;b&quot;") && !escHtml.includes("<t>"), "html escaped");
console.log("data problem checks passed");
"""
    out = _node(script)
    assert "data problem checks passed" in out


def test_data_problems_ui_wiring_css_changelog_and_unchanged_data_check():
    mod = DATA_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    field = FIELD_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in data_problems.js"
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon", "/api/"):
        assert banned not in mod, banned

    # Existing data check lines and words stay exactly as they are.
    for old in ('DATA_CHECK_TITLE = "Data check"', 'DATA_CHECK_READY = "Data looks ready."',
                'DATA_CHECK_BAD = "This file cannot be used."', 'DATA_CHECK_CLEAR_TEXT = "CLEAR FILE"',
                'FIELD_READONLY_LINE = "Long files are read-only. To fix a value, use a smaller file."',
                'FIELD_FILE_LONG_LINE = "This file is long. The tool reads the first 20,000 rows."'):
        assert old in field, old

    # App: scan the file once, rebuild problems per file, and show the panel under the Field table.
    assert 'import { dataProblemsHtml, scanFieldProblems, assignProblemTableIndexes, problemsFromFieldRows, problemsCsv, problemsCsvName } from "./data_problems.js";' in js
    assert js.count("scanFieldProblems(text)") == 1
    tab_end = js.index('id="obs-tbody"></tbody></table></div>')
    host_at = js.index('<div id="data-problems-host">', tab_end)
    assert host_at < js.index('<label class="confirm">', tab_end), "panel sits under the Field table"
    assert 'dataProblemsHtml(S.field.file?.problems || [], { rowsCount: Math.max(Array.isArray(S.field.file?.problemRows) ? S.field.file.problemRows.length : 0, Number(S.field.file?.check?.rows_read) || 0) })' in js
    assert "S.field.file.problems = mapped.problems;" in js
    assert "S.field.file.problemRows = mapped.rows;" in js
    assert "const failCheck = (oldMsg, detail, scanResult = null) => {" in js
    assert "return failCheck(oldMsg, missingColumnsLine(miss), scan);" in js
    assert "return failCheck(oldMsg, \"The file could not be read.\", scan);" in js
    assert "return failCheck(\"Field data file not loaded: \" + detail, detail, scan);" in js
    fail_start = js.index("const failCheck = (oldMsg, detail, scanResult = null) => {")
    fail_block = js[fail_start:js.index("if (f.size > FIELD_FILE_MAX_BYTES)", fail_start)]
    assert "S.field.obs = scanResult.drafts.map((o) => ({ ...o }));" in fail_block
    assert "assignProblemTableIndexes(problemScan, scanResult.rows, S.field.obs, true)" in fail_block
    assert "S.field.file.problems = problemScan.map((p) => ({ ...p, tableIndex: null }));" in fail_block
    assert "clearFieldResultForDataChange();" not in fail_block, "loading a bad file keeps the old result like before"
    assert "renderCh2();" in fail_block

    # FIX THIS ROW opens the existing value edit; EXPORT PROBLEM ROWS downloads the same four columns.
    host_start = js.index('const problemsHost = body.querySelector("#data-problems-host");')
    host_block = js[host_start:js.index("clearTimeout(fieldRowsTimer);", host_start)]
    assert 'ev.target.closest("#data-problems-export")' in host_block
    assert "const csv = problemsCsv(file.problems);" in host_block
    assert "const name = problemsCsvName(new Date());" in host_block
    assert 'download(new Blob([csv], { type: "text/csv;charset=utf-8" }), name);' in host_block
    assert 'ev.target.closest("[data-problem-fix]")' in host_block
    assert "const idx = Number(fixBtn.dataset.problemFix);" in host_block
    assert "startFieldValueEdit(idx);" in host_block
    assert "S.field.obs[" not in host_block and "S.field.obs =" not in host_block, "panel never changes a value"

    # Row edit and undo keep the problem list in step; no run is blocked or added.
    assert "S.field.file.problemRows = S.field.file.problemRows.map((r) => (r && r.tableIndex === idx ? { ...r, value: res.valueText } : r));" in js
    assert "S.field.file.problems = problemsFromFieldRows(S.field.file.problemRows);" in js
    assert "fieldRowUndo.problemRows = prevProblemRows;" in js
    assert "S.field.file.problemRows = entry.problemRows;" in js
    assert 'if (S.field.file) {\n      S.field.file.problems = problemScan' not in js
    rerun = js[js.index('$("#rerun").onclick'):js.index('$("#flushlog").onchange')]
    assert "refresh(null, line ? { startLine: line } : {})" in rerun
    assert "problem" not in rerun.lower() and "disabled" not in rerun, "data problems do not block Recompute"

    # CSS: panel styles, wrapping, keyboard focus, high contrast, phone width and print hiding.
    part = css[css.index("/* Data problems"):css.index("/* Methods note")]
    for needle in (".data-problems {", ".data-problems-head", ".data-problems-count", ".data-problems-long",
                   ".data-problems-export", ".data-problems-more", ".data-problems-table", ".data-problems-fix",
                   "table-layout: fixed", "overflow-wrap: anywhere", "white-space: normal",
                   "min-width: 0", "max-width: 100%", "box-sizing: border-box", "@media (max-width: 760px)",
                   "var(--display-text-scale, 1)", "html.display-large-text .data-problems",
                   "html.display-high-contrast .data-problems", "#data-problems-host { display: none !important; }"):
        assert needle in part, needle
    assert "position: fixed" not in part and "position: absolute" not in part
    print_css = css[css.index("@media print"):]
    assert "#field-file-host" in print_css and "#data-problems-host" in print_css

    # Changelog: newest text describes Data problems and keeps all older first-bullet words.
    first = next(line for line in CHANGELOG.read_text(encoding="utf-8").splitlines() if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("Data problems", "Field table", "Empty cell.", "Time is not a number.", "Value is not a number.",
                   "Negative value.", "Time is not later than the one above.", "File is too short to use.",
                   "FIX THIS ROW", "EXPORT PROBLEM ROWS", "pipememory-problems-<date>.csv",
                   "Showing the first 200 of N problem rows.", "1 row needs a fix.", "N rows need a fix.",
                   "Long files are read-only. To fix a value, use a smaller file.", "390 px", "no sideways scroll",
                   "no new dependency", "no outside request", "existing features remain unchanged",
                   "Words used here", "Your first run", "All cases", "PIPEMEMORY_DEBUG_TIMING"):
        assert needle in first, needle
    for forbidden in ("SAVE REPORT FILE", "LARGER TEXT", "HIGH CONTRAST"):
        assert forbidden not in first, forbidden
    assert "pipememory-report-" not in first.replace("pipememory-report-pack-<date>.html", "")
