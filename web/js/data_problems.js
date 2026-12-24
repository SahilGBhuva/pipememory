// Data problems: one row per Field CSV problem, in file order. Local only, no dependency.
export const DATA_PROBLEMS_TITLE = "Data problems";
export const DATA_PROBLEMS_LIMIT = 200;
export const DATA_PROBLEMS_FIX_TEXT = "FIX THIS ROW";
export const DATA_PROBLEMS_EXPORT_TEXT = "EXPORT PROBLEM ROWS";
export const DATA_PROBLEMS_LONG_LINE = "Long files are read-only. To fix a value, use a smaller file.";
export const DATA_PROBLEMS_COLUMNS = ["Row", "Time", "Value", "What is wrong"];
export const DATA_PROBLEMS_CSV_COLUMNS = ["row", "time", "value", "problem"];
export const DATA_PROBLEMS_CSV_PREFIX = "pipememory-problems-";
export const DATA_PROBLEMS_CAPTION = "Data problems: one row per problem, in file order";

export const PROBLEM_EMPTY_CELL = "Empty cell.";
export const PROBLEM_TIME_NOT_NUMBER = "Time is not a number.";
export const PROBLEM_VALUE_NOT_NUMBER = "Value is not a number.";
export const PROBLEM_NEGATIVE_VALUE = "Negative value.";
export const PROBLEM_TIME_ORDER = "Time is not later than the one above.";
export const PROBLEM_FILE_TOO_SHORT = "File is too short to use.";
export const PROBLEM_NO_DETECTION_LIMIT = "no detection limit. Using the field limit.";

export const FIELD_DAY_ALIASES = ["day", "sample_day", "sample_day_days", "flush_day", "t_start_days", "t_start"];
export const FIELD_VALUE_ALIASES = ["value", "result", "measured_value", "benzene_ug_l", "value_ug_l", "value_ug_per_l"];
const FIELD_HOURS_ALIASES = ["stagnation_hours", "hours", "stand_hours"];
const FIELD_DL_ALIASES = ["detection_limit", "dl", "reporting_limit"];
const FIELD_MAX_ROWS = 20000;
const FIELD_DL_DEFAULT = 0.5;
const FIELD_SOLUBILITY = 1790000;

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function splitCsvLine(line) {
  const src = String(line ?? "");
  if (src.includes("\t")) return src.split("\t");
  if (src.includes(";") && !src.includes(",")) return src.split(";");
  const out = [];
  let cell = "", quoted = false;
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (ch === '"') {
      if (quoted && src[i + 1] === '"') { cell += '"'; i++; }
      else quoted = !quoted;
    } else if (ch === "," && !quoted) {
      out.push(cell); cell = "";
    } else cell += ch;
  }
  out.push(cell);
  return out;
}

function normalizeHeader(value) {
  return String(value ?? "").trim().toLowerCase().replace(/ /g, "_").replace(/-/g, "_");
}

// Same decimal numbers the Field parser accepts: no hex, no blank, no NaN or Infinity.
function decimalNumber(raw) {
  const s = String(raw ?? "").trim();
  if (!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(s)) return null;
  const value = Number(s);
  return Number.isFinite(value) ? value : null;
}

function inspectRowValues(timeText, valueText) {
  const issues = [];
  let timeNum = null;
  if (timeText === "") issues.push(PROBLEM_EMPTY_CELL);
  else {
    timeNum = decimalNumber(timeText);
    if (timeNum === null) issues.push(PROBLEM_TIME_NOT_NUMBER);
  }
  let value = null, lt = null;
  const low = valueText.toLowerCase();
  if (low === "" || low === "nd" || low === "n.d." || low === "bdl") {
    value = null;
  } else if (valueText.startsWith("<")) {
    const num = decimalNumber(valueText.slice(1).trim());
    if (num === null || num <= 0) { issues.push(PROBLEM_VALUE_NOT_NUMBER); value = valueText; }
    else { value = null; lt = num; }
  } else {
    const num = decimalNumber(valueText);
    if (num === null) { issues.push(PROBLEM_VALUE_NOT_NUMBER); value = valueText; }
    else {
      value = num;
      if (num < 0) issues.push(PROBLEM_NEGATIVE_VALUE);
    }
  }
  return { issues, timeNum, value, lt };
}

// Rebuild problems from raw file rows. Used for a new file and after a row edit or undo.
export function problemsFromFieldRows(rows) {
  const list = Array.isArray(rows) ? rows : [];
  const problems = [];
  let prevTime = null;
  list.forEach((row, index) => {
    if (!row || typeof row !== "object") return;
    const rowNo = Number.isInteger(Number(row.row)) && Number(row.row) > 0 ? Math.trunc(Number(row.row)) : index + 1;
    const timeText = String(row.time ?? "").trim();
    const valueText = String(row.value ?? "").trim();
    const rawDl = row.dl !== undefined ? row.dl : (row.detection_limit !== undefined ? row.detection_limit : row.dl_text);
    const hasDlColumn = rawDl !== undefined;
    const dlText = String(rawDl ?? "").trim();
    const info = inspectRowValues(timeText, valueText);
    if (info.timeNum !== null && prevTime !== null && info.timeNum <= prevTime + 1e-9) {
      info.issues.push(PROBLEM_TIME_ORDER);
    }
    if (hasDlColumn && (dlText === "" || decimalNumber(dlText) === 0)) {
      info.issues.push(`Row ${rowNo}: no detection limit. Using the field limit.`);
    }
    prevTime = info.timeNum;
    const tableIndex = Number.isInteger(row.tableIndex) ? row.tableIndex : null;
    for (const problem of info.issues) {
      problems.push({ row: rowNo, time: timeText, value: valueText, problem, tableIndex });
    }
  });
  return problems;
}

function tooShortResult() {
  return {
    problems: [{ row: 1, time: "", value: "", problem: PROBLEM_FILE_TOO_SHORT, tableIndex: null }],
    rows: [],
    drafts: [],
  };
}

// Scan the file text once. Valid files keep the backend parse; this only reports row problems
// and builds a draft row list so a small file can show its rows in the Field table.
export function scanFieldProblems(text) {
  const source = String(text ?? "").replace(/^\ufeff/, "");
  const lines = [];
  source.split(/\r?\n/).forEach((line, index) => {
    const trim = line.trim();
    if (trim && !trim.startsWith("#")) lines.push({ line, lineNo: index + 1 });
  });
  if (!lines.length) return tooShortResult();
  const header = splitCsvLine(lines[0].line).map(normalizeHeader);
  const dayMatches = header.filter((h) => FIELD_DAY_ALIASES.includes(h)).length;
  const valueMatches = header.filter((h) => FIELD_VALUE_ALIASES.includes(h)).length;
  if (!dayMatches || !valueMatches || dayMatches > 1 || valueMatches > 1) {
    return { problems: [], rows: [], drafts: [] };
  }
  const dataLines = lines.slice(1, 1 + FIELD_MAX_ROWS);
  if (!dataLines.length) return tooShortResult();
  const dayIdx = header.findIndex((h) => FIELD_DAY_ALIASES.includes(h));
  const valueIdx = header.findIndex((h) => FIELD_VALUE_ALIASES.includes(h));
  const hoursIdx = header.findIndex((h) => FIELD_HOURS_ALIASES.includes(h));
  const dlIdx = header.findIndex((h) => FIELD_DL_ALIASES.includes(h));
  const rows = [];
  const drafts = [];
  dataLines.forEach((entry, index) => {
    const cells = splitCsvLine(entry.line);
    const cell = (idx) => (idx >= 0 && idx < cells.length ? String(cells[idx] ?? "").trim() : "");
    const time = cell(dayIdx);
    const value = cell(valueIdx);
    const hoursText = cell(hoursIdx);
    const dlText = dlIdx >= 0 ? cell(dlIdx) : undefined;
    const info = inspectRowValues(time, value);
    let hours = decimalNumber(hoursText);
    if (hours === null || !(hours > 0 && hours <= 720)) hours = 72;
    let dl = decimalNumber(dlText);
    if (dl === null || !(dl > 0 && dl <= FIELD_SOLUBILITY)) dl = info.lt != null ? info.lt : FIELD_DL_DEFAULT;
    else if (info.lt != null) dl = info.lt;
    rows.push({ row: index + 1, time, value, dl: dlText, tableIndex: null });
    drafts.push({
      t_start: info.timeNum === null ? time : info.timeNum,
      tau: Math.round((hours / 24) * 1e6) / 1e6,
      value: info.value,
      dl,
      sampled: true,
      source: "user",
    });
  });
  return { problems: problemsFromFieldRows(rows), rows, drafts };
}

// Give each problem the Field table row index its FIX THIS ROW button should open.
export function assignProblemTableIndexes(problems, rows, observations, draftOrder = false) {
  const obs = Array.isArray(observations) ? observations : [];
  const baseRows = (Array.isArray(rows) ? rows : []).map((row, index) => {
    let tableIndex = null;
    if (draftOrder) {
      tableIndex = index < obs.length ? index : null;
    } else {
      const timeNum = decimalNumber(String(row?.time ?? "").trim());
      if (timeNum !== null) {
        const found = obs.findIndex((o) => Math.abs(Number(o?.t_start) - timeNum) <= 1e-9);
        if (found >= 0) tableIndex = found;
      }
    }
    return { ...row, tableIndex };
  });
  const byRow = new Map(baseRows.map((row) => [row.row, row]));
  const mapped = (Array.isArray(problems) ? problems : []).map((problem) => {
    const base = byRow.get(problem?.row);
    const idx = base && Number.isInteger(base.tableIndex) ? base.tableIndex : null;
    return { ...problem, tableIndex: idx };
  });
  return { problems: mapped, rows: baseRows };
}

export function problemCountLine(count) {
  const n = Math.max(0, Math.trunc(Number(count) || 0));
  return n === 1 ? "1 row needs a fix." : `${n} rows need a fix.`;
}

export function problemCapLine(total) {
  const n = Math.max(0, Math.trunc(Number(total) || 0));
  return n > DATA_PROBLEMS_LIMIT ? `Showing the first ${DATA_PROBLEMS_LIMIT} of ${n} problem rows.` : "";
}

export function dataProblemsDatePart(day = new Date()) {
  if (typeof day === "string" && /^\d{4}-\d{2}-\d{2}/.test(day.trim())) return day.trim().slice(0, 10);
  const date = day instanceof Date ? day : new Date(day);
  return Number.isNaN(date.getTime()) ? new Date().toISOString().slice(0, 10) : date.toISOString().slice(0, 10);
}

export function problemsCsvName(day = new Date()) {
  return `${DATA_PROBLEMS_CSV_PREFIX}${dataProblemsDatePart(day)}.csv`;
}

export function problemCsvField(value) {
  const text = value === null || value === undefined ? "" : String(value);
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

// The CSV has the same four columns as the list and writes every problem row.
export function problemsCsv(rows) {
  const list = Array.isArray(rows) ? rows.filter((row) => row && typeof row === "object") : [];
  const lines = [DATA_PROBLEMS_CSV_COLUMNS.map(problemCsvField).join(",")];
  for (const row of list) {
    lines.push([
      problemCsvField(row.row), problemCsvField(row.time), problemCsvField(row.value), problemCsvField(row.problem),
    ].join(","));
  }
  return lines.join("\n") + "\n";
}

export function problemRowCount(problems) {
  const seen = new Set();
  for (const row of Array.isArray(problems) ? problems : []) {
    if (row && Number.isFinite(Number(row.row))) seen.add(Number(row.row));
  }
  return seen.size;
}

export function dataProblemsHtml(problems, opts = {}) {
  const list = (Array.isArray(problems) ? problems : []).filter((row) => row && typeof row === "object" && String(row.problem ?? "").trim());
  if (!list.length) return "";
  const total = list.length;
  const count = problemRowCount(list);
  const long = Number(opts && opts.rowsCount) > DATA_PROBLEMS_LIMIT || (opts && opts.long === true);
  const shown = list.slice(0, DATA_PROBLEMS_LIMIT);
  const hasFix = !long && shown.some((row) => Number.isInteger(row.tableIndex) && row.tableIndex >= 0);
  const body = shown.map((row) => {
    const time = String(row.time ?? "").trim();
    const value = String(row.value ?? "").trim();
    const cells = `<td class="data-problems-row-num">${esc(row.row)}</td>` +
      `<td class="data-problems-time">${esc(time === "" ? "–" : time)}</td>` +
      `<td class="data-problems-value">${esc(value === "" ? "–" : value)}</td>` +
      `<td class="data-problems-what">${esc(row.problem)}</td>`;
    if (!hasFix) return `<tr class="data-problem-row">${cells}</tr>`;
    const action = Number.isInteger(row.tableIndex) && row.tableIndex >= 0
      ? `<td class="data-problems-action"><button class="btn data-problems-fix" type="button" data-problem-fix="${row.tableIndex}" aria-label="${DATA_PROBLEMS_FIX_TEXT} for row ${esc(row.row)}">${DATA_PROBLEMS_FIX_TEXT}</button></td>`
      : `<td class="data-problems-action"></td>`;
    return `<tr class="data-problem-row">${cells}${action}</tr>`;
  }).join("");
  const longLine = long ? `<p class="data-problems-long" id="data-problems-long">${esc(DATA_PROBLEMS_LONG_LINE)}</p>` : "";
  const capLine = total > DATA_PROBLEMS_LIMIT ? `<p class="small data-problems-more" id="data-problems-more">${esc(problemCapLine(total))}</p>` : "";
  const actionHead = hasFix ? `<th scope="col"><span class="sr-only">Fix this row</span></th>` : "";
  const headCells = DATA_PROBLEMS_COLUMNS.map((label) => `<th scope="col">${esc(label)}</th>`).join("");
  return `<section class="data-problems" id="data-problems" aria-labelledby="data-problems-h">` +
    `<div class="data-problems-head"><h3 id="data-problems-h">${esc(DATA_PROBLEMS_TITLE)}</h3>` +
    `<button class="btn data-problems-export" id="data-problems-export" type="button">${esc(DATA_PROBLEMS_EXPORT_TEXT)}</button></div>` +
    `<p class="data-problems-count" id="data-problems-count">${esc(problemCountLine(count))}</p>${longLine}` +
    `<table class="data-problems-table${hasFix ? " has-fix" : ""}" id="data-problems-table">` +
    `<caption>${esc(DATA_PROBLEMS_CAPTION)}</caption>` +
    `<thead><tr>${headCells}${actionHead}</tr></thead>` +
    `<tbody>${body}</tbody></table>${capLine}</section>`;
}
