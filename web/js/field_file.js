// Field data file warnings and read-only Data check block. Local only, no dependency.
export const FIELD_FILE_URL = "/api/field/parse_csv";
export const FIELD_XLSX_URL = "/api/field/parse_xlsx";
export const FIELD_EXAMPLE_XLSX_URL = "/api/field/example.xlsx";
export const FIELD_FILE_TITLE = "Data warnings";
export const DATA_CHECK_TITLE = "Data check";
export const DATA_CHECK_READY = "Data looks ready.";
export const DATA_CHECK_BAD = "This file cannot be used.";
export const DATA_CHECK_CLEAR_TEXT = "CLEAR FILE";
export const DATA_CHECK_CLEAR_ANNOUNCE = "File cleared.";
export const DATA_CHECK_KEY = "pm-data-check";
export const DATA_CHECK_TOOL = "pipememory";
export const DATA_CHECK_VERSION = 1;
export const FIELD_FILE_MAX_ROWS = 20000;
export const FIELD_FILE_MAX_BYTES = 900000;
export const FIELD_FILE_LONG_LINE = "This file is long. The tool reads the first 20,000 rows.";
export const ADD_ROW_TEXT = "ADD A ROW";
export const ADD_ROW_FORM_NAME = "Add a sample row";
export const ROW_CHANGED_LINE = "The data changed. Run again.";
export const ROW_FULL_LINE = "This file is full at 20,000 rows.";
export const ROW_CUT_LINE = "A row cannot be added because this file was cut at 20,000 rows.";
export const ROW_UNDO_TEXT = "UNDO";
export const ROW_UNDO_MS = 10000;
export const ROW_ADDED_ANNOUNCE = "Row added.";
export const ROW_UNDONE_ANNOUNCE = "Row undone.";
export const VALUE_CHANGED_ANNOUNCE = "Value changed.";
export const VALUE_UNDONE_ANNOUNCE = "Value change undone.";
export const ROW_TIME_READONLY_LINE = "The time cannot be edited. To use a different time, add a row and undo the wrong one.";
export const FIELD_READONLY_LINE = "Long files are read-only. To fix a value, use a smaller file.";
export const FIELD_TABLE_EDITABLE_LIMIT = 200;

export const FIELD_DAY_ALIASES = ["day", "sample_day", "sample_day_days", "flush_day", "t_start_days", "t_start"];
export const FIELD_VALUE_ALIASES = ["value", "result", "measured_value", "benzene_ug_l", "value_ug_l", "value_ug_per_l"];

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const isObj = (v) => !!v && typeof v === "object" && !Array.isArray(v);

export function warningCountLine(count) {
  const n = Number.isInteger(count) && count > 0 ? count : 0;
  return `${n} data warning${n === 1 ? "" : "s"}`;
}

export function warningAnnouncement(name, warnings) {
  const list = Array.isArray(warnings) ? warnings : [];
  if (!list.length) return "";
  return `${FIELD_FILE_TITLE}: ${warningCountLine(list.length)} in ${String(name || "field data file")}.`;
}

function splitCsvLine(line) {
  const out = [];
  let cell = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (quoted && line[i + 1] === '"') { cell += '"'; i++; }
      else quoted = !quoted;
    } else if (ch === "," && !quoted) {
      out.push(cell); cell = "";
    } else cell += ch;
  }
  out.push(cell);
  return out;
}

function fieldFileSeparator(text) {
  const src = String(text ?? "").replace(/^\ufeff/, "");
  const lines = src.split(/\r?\n/);
  for (const ln of lines) {
    const t = ln.trim();
    if (t && !t.startsWith("#")) {
      if (t.includes("\t")) return "\t";
      if (t.includes(";") && !t.includes(",")) return ";";
      return ",";
    }
  }
  return ",";
}

function splitFieldLine(line, separator) {
  if (separator === "\t") return String(line ?? "").split("\t");
  if (separator === ";") return String(line ?? "").split(";");
  return splitCsvLine(line);
}

export function fieldHeaderLine(text) {
  const src = String(text ?? "").replace(/^\ufeff/, "");
  const lines = src.split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i].trim();
    if (ln && !ln.startsWith("#")) return i + 1;
  }
  return 0;
}

// Which of the two required Field columns are missing from the file header.
export function missingFieldColumns(text) {
  const src = String(text ?? "").replace(/^\ufeff/, "");
  const lines = src.split(/\r?\n/).map((ln) => ln.trim()).filter((ln) => ln && !ln.startsWith("#"));
  if (!lines.length) return [];
  const separator = fieldFileSeparator(src);
  const header = splitFieldLine(lines[0], separator).map((h) => h.trim().toLowerCase().replace(/ /g, "_").replace(/-/g, "_"));
  const have = new Set(header.filter(Boolean));
  const missing = [];
  if (!FIELD_DAY_ALIASES.some((a) => have.has(a))) missing.push("day");
  if (!FIELD_VALUE_ALIASES.some((a) => have.has(a))) missing.push("value");
  return missing;
}

export function missingColumnsLine(missing) {
  const list = (Array.isArray(missing) ? missing : []).filter(Boolean);
  if (!list.length) return "";
  return list.length === 1 ? `Missing column: ${list[0]}.` : `Missing columns: ${list.join(", ")}.`;
}

function cleanColumns(columns) {
  if (!isObj(columns)) return null;
  const day = String(columns.day ?? "").trim().replace(/[\r\n\t]/g, " ").slice(0, 80);
  const value = String(columns.value ?? "").trim().replace(/[\r\n\t]/g, " ").slice(0, 80);
  return day && value ? { day, value } : null;
}

// The actual header cells the file uses for its time and value columns (for labels).
export function fieldColumnNames(text) {
  const src = String(text ?? "").replace(/^\ufeff/, "");
  const lines = src.split(/\r?\n/).map((ln) => ln.trim()).filter((ln) => ln && !ln.startsWith("#"));
  if (!lines.length) return { day: "day", value: "value" };
  const cells = splitFieldLine(lines[0], fieldFileSeparator(src)).map((h) => h.trim());
  const norm = cells.map((h) => h.toLowerCase().replace(/ /g, "_").replace(/-/g, "_"));
  const di = norm.findIndex((h) => FIELD_DAY_ALIASES.includes(h));
  const vi = norm.findIndex((h) => FIELD_VALUE_ALIASES.includes(h));
  return { day: di >= 0 && cells[di] ? cells[di] : "day", value: vi >= 0 && cells[vi] ? cells[vi] : "value" };
}

// Same number wording the Field parser uses for days, gaps and values.
export function fieldDataNum(value) {
  const x = Number(value);
  if (!Number.isFinite(x)) return String(value ?? "");
  if (x === 0) return "0";
  if (Number.isInteger(x)) return String(x);
  let s = x.toPrecision(10);
  if (s.includes("e")) {
    let [m, e] = s.split("e");
    m = m.replace(/\.?0+$/, "");
    return `${m}e${e.startsWith("-") ? e : "+" + e.replace(/^\+/, "")}`;
  }
  return s.replace(/\.?0+$/, "");
}

// Plain data warnings for the Field rows (same checks and words as field_data_warnings).
export function fieldDataWarnings(rows) {
  const items = (Array.isArray(rows) ? rows : []).map((r) => {
    if (!isObj(r)) return null;
    const day = Number(r.day ?? r.t_start);
    if (!Number.isFinite(day)) return null;
    const raw = r.value;
    const value = raw == null || raw === "" ? null : Number(raw);
    return { day, value: value != null && Number.isFinite(value) ? value : null };
  }).filter(Boolean);
  const n = items.length;
  if (!n) return [];
  const out = [];
  if (n < 6) out.push(`Fewer than 6 measurement points: ${n} found.`);
  const days = [...new Set(items.map((r) => r.day))].sort((a, b) => a - b);
  for (let i = 1; i < days.length; i++) {
    const gap = days[i] - days[i - 1];
    if (gap > 60 + 1e-9) out.push(`Gap of ${fieldDataNum(gap)} days between day ${fieldDataNum(days[i - 1])} and day ${fieldDataNum(days[i])}.`);
  }
  const counts = new Map();
  for (const r of items) counts.set(r.day, (counts.get(r.day) || 0) + 1);
  for (const day of [...counts.keys()].sort((a, b) => a - b)) {
    const count = counts.get(day);
    if (count === 2) out.push(`Day ${fieldDataNum(day)} is listed twice.`);
    else if (count > 2) out.push(`Day ${fieldDataNum(day)} is listed ${count} times.`);
  }
  for (const r of items) {
    if (r.value == null) continue;
    if (r.value <= 0) {
      let line = `Value ${fieldDataNum(r.value)} µg/L on day ${fieldDataNum(r.day)} is zero or below zero`;
      if (r.value < 0) line += "; the run uses 0 µg/L";
      out.push(line + ".");
    }
  }
  const numeric = items.filter((r) => r.value != null).map((r) => r.value);
  if (n >= 2 && numeric.length === n && new Set(numeric).size === 1) {
    out.push(`Every value is the same: ${fieldDataNum(numeric[0])} µg/L on all ${n} points.`);
  }
  const first = items[0].day, last = items[n - 1].day;
  if (first > last + 1e-9) {
    out.push(`First sample day (day ${fieldDataNum(first)}) is after the last sample day (day ${fieldDataNum(last)}).`);
  }
  return out;
}

// Exact existing data-check wording for a row that cannot be added now.
export function addRowRefusal(check, observationCount = 0) {
  if (isObj(check) && check.cut === true) return ROW_CUT_LINE;
  const rowsInCheck = Number(check && check.rows_read);
  const count = Math.max(Number.isFinite(Number(observationCount)) ? Math.trunc(Number(observationCount)) : 0,
    Number.isFinite(rowsInCheck) ? Math.trunc(rowsInCheck) : 0);
  return count >= FIELD_FILE_MAX_ROWS ? ROW_FULL_LINE : "";
}

// Value-only validation: same rules and wording the data check uses for one row.
export function validateRowValue({ valueText = "", rowNumber = 1, columns = null } = {}) {
  const rn = Number(rowNumber);
  const n = Number.isInteger(rn) && rn > 0 ? rn : 1;
  const cols = cleanColumns(columns) || { day: "day", value: "value" };
  const raw = String(valueText ?? "").trim();
  let value = null, dlOverride = null;
  const fail = (message) => ({ ok: false, error: message, errors: { value: message }, value: null, dlOverride: null, valueText: raw, columns: cols });
  if (raw === "") return fail(`Row ${n}: enter the lab result, or ND for a non-detect.`);
  if (/^(nd|n\.d\.|bdl)$/i.test(raw)) {
    value = null;
  } else if (raw.startsWith("<")) {
    const lt = Number(raw.slice(1).trim());
    if (!Number.isFinite(lt) || lt <= 0) return fail(`Row ${n}: the result must be a number, ND or <DL.`);
    value = null; dlOverride = lt;
  } else {
    const num = Number(raw);
    if (!Number.isFinite(num)) return fail(`Row ${n}: the result must be a number, ND or <DL.`);
    if (num < 0) return fail(`Row ${n}: measured value must be a non-negative number (blank or 'ND' for a non-detect).`);
    if (num > 1790000) return fail(`Row ${n}: value ${fieldDataNum(num)} µg/L is above the solubility of benzene in water (at most 1.79e+06 µg/L). Check the units.`);
    value = num;
  }
  const shown = value == null ? (raw.startsWith("<") ? raw : "ND") : fieldDataNum(value);
  return { ok: true, error: "", errors: { value: "" }, value, dlOverride, valueText: shown, columns: cols };
}

// One-row form validation: same rules and wording the data check uses.
export function validateAddRow({ dayText = "", valueText = "", observations = [], columns = null } = {}) {
  const obs = Array.isArray(observations) ? observations.filter(isObj) : [];
  const cols = cleanColumns(columns) || { day: "day", value: "value" };
  const n = obs.length + 1;
  const errors = { day: "", value: "" };
  const dayRaw = String(dayText ?? "").trim();
  let day = NaN;
  if (dayRaw === "") errors.day = `Row ${n}: enter the flush day (0–365).`;
  else if (!Number.isFinite(Number(dayRaw))) errors.day = `Row ${n}: the flush day must be between 0 and 365 days.`;
  else {
    day = Number(dayRaw);
    if (day < 0 || day > 365) errors.day = `Row ${n}: the flush day must be between 0 and 365 days.`;
    else {
      let last = null;
      obs.forEach((o, i) => {
        const t = Number(o.t_start);
        if (Number.isFinite(t) && (!last || t > last.t)) last = { t, row: i + 1 };
      });
      if (last && day < last.t - 1e-9) {
        errors.day = `Row ${n} starts on day ${fieldDataNum(day)}, before row ${last.row} on day ${fieldDataNum(last.t)}. ` +
          "Enter rows in time order, earliest flush first.";
      } else if (obs.some((o) => Number.isFinite(Number(o.t_start)) && Math.abs(Number(o.t_start) - day) <= 1e-9)) {
        errors.day = `Day ${fieldDataNum(day)} is listed twice.`;
      }
    }
  }
  const val = validateRowValue({ valueText, rowNumber: n, columns: cols });
  errors.value = val.errors.value;
  if (errors.day || errors.value) return { ok: false, errors, columns: cols };
  const lastObs = obs[obs.length - 1] || {};
  const tau = Number.isFinite(Number(lastObs.tau)) && Number(lastObs.tau) > 0 ? Number(lastObs.tau) : 3;
  const dl = val.dlOverride ?? (Number.isFinite(Number(lastObs.dl)) && Number(lastObs.dl) > 0 ? Number(lastObs.dl) : 0.5);
  const row = { t_start: day, tau, value: val.value, dl, sampled: true, source: "user" };
  return { ok: true, errors, row, dayText: fieldDataNum(day), valueText: val.valueText, columns: cols };
}

// Re-run the Data check preview/count after a hand-added row, keeping the measured read time.
export function dataCheckAfterAdd(check, observations = []) {
  if (!isObj(check) || check.ok !== true) return null;
  const obs = (Array.isArray(observations) ? observations : []).filter(isObj);
  if (!obs.length) return null;
  const oldRows = Array.isArray(check.rows) ? check.rows.filter(isObj) : [];
  const oldN = Number(check.rows_read);
  const rows = [];
  for (let i = 0; i < Math.min(5, obs.length); i++) {
    const o = obs[i];
    if (Number.isFinite(oldN) && i < oldN && oldRows[i]) {
      rows.push({ day: String(oldRows[i].day ?? "").trim(), value: String(oldRows[i].value ?? "").trim() });
    } else {
      rows.push({ day: fieldDataNum(o.t_start), value: o.value == null ? "ND" : fieldDataNum(o.value) });
    }
  }
  const out = { ok: true, rows_read: obs.length,
    first_day: fieldDataNum(obs[0].t_start), last_day: fieldDataNum(obs[obs.length - 1].t_start), rows };
  const sheet = String(check.sheet ?? "").trim().replace(/[\r\n\t]/g, " ").slice(0, 80);
  if (sheet) out.sheet = sheet;
  const sec = Number(check.seconds);
  if (check.seconds != null && Number.isFinite(sec) && sec >= 0) out.seconds = sec;
  if (check.cut === true) out.cut = true;
  return out;
}

// Re-run the Data check preview/count after a value edit, keeping the same row count and read time.
export function dataCheckAfterValueChange(check, observations = [], index = -1, valueText = null) {
  if (!isObj(check) || check.ok !== true) return null;
  const obs = (Array.isArray(observations) ? observations : []).filter(isObj);
  if (!obs.length) return null;
  const oldRows = Array.isArray(check.rows) ? check.rows.filter(isObj) : [];
  const idx = Number.isInteger(Number(index)) ? Math.trunc(Number(index)) : -1;
  const rows = [];
  for (let i = 0; i < Math.min(5, obs.length); i++) {
    const o = obs[i];
    const keepDay = oldRows[i] && String(oldRows[i].day ?? "").trim();
    if (i === idx) {
      rows.push({
        day: keepDay || fieldDataNum(o.t_start),
        value: valueText != null ? String(valueText) : (o.value == null ? "ND" : fieldDataNum(o.value)),
      });
    } else if (oldRows[i]) {
      rows.push({ day: String(oldRows[i].day ?? "").trim(), value: String(oldRows[i].value ?? "").trim() });
    } else {
      rows.push({ day: fieldDataNum(o.t_start), value: o.value == null ? "ND" : fieldDataNum(o.value) });
    }
  }
  const out = { ok: true, rows_read: obs.length,
    first_day: fieldDataNum(obs[0].t_start), last_day: fieldDataNum(obs[obs.length - 1].t_start), rows };
  const sheet = String(check.sheet ?? "").trim().replace(/[\r\n\t]/g, " ").slice(0, 80);
  if (sheet) out.sheet = sheet;
  const sec = Number(check.seconds);
  if (check.seconds != null && Number.isFinite(sec) && sec >= 0) out.seconds = sec;
  if (check.cut === true) out.cut = true;
  const total = Number(check.rows_in_file);
  if (check.rows_in_file != null && Number.isInteger(total) && total > out.rows_read) out.rows_in_file = total;
  return out;
}

// Apply a passing value edit and return the previous snapshot for UNDO.
export function applyEditedValue(row, validation) {
  if (!isObj(row) || !validation || validation.ok !== true) return null;
  const snapshot = { oldValue: row.value ?? null, oldDl: row.dl, oldSource: row.source };
  row.value = validation.value;
  if (validation.dlOverride != null) row.dl = validation.dlOverride;
  row.source = "user";
  return snapshot;
}

// Put the old value, detection limit and source back on UNDO.
export function restoreEditedRow(row, snapshot) {
  if (!isObj(row) || !isObj(snapshot)) return row;
  row.value = snapshot.oldValue == null ? null : Number(snapshot.oldValue);
  if (snapshot.oldDl != null) row.dl = Number(snapshot.oldDl);
  if (Object.prototype.hasOwnProperty.call(snapshot, "oldSource")) row.source = snapshot.oldSource;
  return row;
}

export function removeAddedRow(observations, row) {
  const obs = Array.isArray(observations) ? observations : [];
  if (!row) return obs;
  let idx = obs.indexOf(row);
  if (idx < 0) {
    idx = obs.findIndex((o) => o && Math.abs(Number(o.t_start) - Number(row.t_start)) <= 1e-9 && o.source === "user");
  }
  if (idx >= 0) obs.splice(idx, 1);
  return obs;
}

export function formatRowCount(n) {
  const v = Math.trunc(Number(n));
  if (!Number.isFinite(v)) return "0";
  return String(v).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

export function formatSeconds(value) {
  const s = Number(value);
  if (!Number.isFinite(s) || s < 0) return "";
  if (s >= 0.1) return s.toFixed(1);
  if (s >= 0.01) return s.toFixed(2);
  return s.toFixed(3);
}

function cleanCheck(check, name) {
  if (!isObj(check)) return null;
  const fileName = String(name ?? check.name ?? "").trim().slice(0, 200);
  if (!fileName) return null;
  if (check.ok === true) {
    const n = Number(check.rows_read);
    if (!Number.isInteger(n) || n < 1 || n > FIELD_FILE_MAX_ROWS) return null;
    const first = String(check.first_day ?? "").trim();
    const last = String(check.last_day ?? "").trim();
    if (!first || !last) return null;
    const rows = Array.isArray(check.rows) ? check.rows.filter(isObj).slice(0, 5).map((r) => ({
      day: String(r.day ?? "").trim(),
      value: String(r.value ?? "").trim(),
    })) : [];
    if (!rows.length) return null;
    const out = { ok: true, name: fileName, rows_read: n, first_day: first, last_day: last, rows };
    const sheet = String(check.sheet ?? "").trim().replace(/[\r\n\t]/g, " ").slice(0, 80);
    if (sheet) out.sheet = sheet;
    const sec = Number(check.seconds);
    if (check.seconds != null && Number.isFinite(sec) && sec >= 0) out.seconds = sec;
    if (check.cut === true) out.cut = true;
    const total = Number(check.rows_in_file);
    if (check.rows_in_file != null && Number.isInteger(total) && total > n) out.rows_in_file = total;
    if (check.has_own_limits === true) out.has_own_limits = true;
    const ownMin = Number(check.own_limit_min);
    if (check.own_limit_min != null && Number.isFinite(ownMin)) out.own_limit_min = ownMin;
    const ownMax = Number(check.own_limit_max);
    if (check.own_limit_max != null && Number.isFinite(ownMax)) out.own_limit_max = ownMax;
    return out;
  }
  if (check.ok === false) {
    const detail = String(check.detail ?? "").trim().slice(0, 200);
    if (!detail) return null;
    return { ok: false, name: fileName, detail };
  }
  return null;
}

export function dataCheckFromParse(name, parsed, elapsed = null) {
  const fromServer = parsed && isObj(parsed.data_check) ? cleanCheck(parsed.data_check, name) : null;
  if (fromServer && fromServer.ok === true) {
    const merged = { ...fromServer };
    const rawSeconds = parsed && parsed.read_seconds != null ? parsed.read_seconds : elapsed;
    const sec = Number(rawSeconds);
    if (rawSeconds != null && Number.isFinite(sec) && sec >= 0) merged.seconds = sec;
    if (parsed && parsed.truncated === true) {
      merged.cut = true;
      const total = Number(parsed.rows_in_file);
      if (Number.isFinite(total) && Math.trunc(total) > fromServer.rows_read) merged.rows_in_file = Math.trunc(total);
    }
    return cleanCheck(merged, name);
  }
  const obs = parsed && Array.isArray(parsed.observations) ? parsed.observations : [];
  if (!obs.length) return null;
  const rows = obs.slice(0, 5).map((o) => ({
    day: String(o.t_start ?? ""), value: o.value == null ? "ND" : String(o.value),
  }));
  const fallback = {
    ok: true, rows_read: Number(parsed.n_points) || obs.length,
    first_day: String(obs[0].t_start), last_day: String(obs[obs.length - 1].t_start), rows,
  };
  if (parsed && typeof parsed.sheet === "string" && parsed.sheet.trim()) fallback.sheet = parsed.sheet.trim().slice(0, 80);
  if (parsed && parsed.truncated === true) {
    fallback.cut = true;
    const total = Number(parsed.rows_in_file);
    if (Number.isFinite(total) && Math.trunc(total) > fallback.rows_read) fallback.rows_in_file = Math.trunc(total);
  }
  const rawSeconds = parsed && parsed.read_seconds != null ? parsed.read_seconds : elapsed;
  const sec = Number(rawSeconds);
  if (rawSeconds != null && Number.isFinite(sec) && sec >= 0) fallback.seconds = sec;
  return cleanCheck(fallback, name);
}

export function dataCheckError(name, detail) {
  return cleanCheck({ ok: false, detail }, name);
}

export function dataCheckAnnouncement(check) {
  if (!isObj(check)) return "";
  const name = String(check.name || "field data file");
  if (check.ok === false) {
    const detail = String(check.detail || "").trim();
    return `${DATA_CHECK_TITLE}: ${name}. ${DATA_CHECK_BAD}${detail ? " " + detail : ""}`;
  }
  const n = Number(check.rows_read) || 0;
  const sheet = String(check.sheet ?? "").trim();
  return `${DATA_CHECK_TITLE}: ${n} row${n === 1 ? "" : "s"} read from ${name}${sheet ? ` on sheet ${sheet}` : ""}. ${DATA_CHECK_READY}`;
}

export function dataCheckCutAnnouncement(check) {
  return isObj(check) && check.ok === true && check.cut === true ? FIELD_FILE_LONG_LINE : "";
}

export function dataCheckTimeText(check) {
  if (!isObj(check) || check.ok !== true || check.seconds == null) return "";
  const sec = Number(check.seconds);
  if (!Number.isFinite(sec) || sec < 0) return "";
  return `Read ${formatRowCount(check.rows_read)} rows in ${formatSeconds(sec)} s.`;
}

export function addRowFormHtml(columns = null) {
  const cols = cleanColumns(columns) || { day: "day", value: "value" };
  return `<div class="field-add-row-host" id="field-add-row-host">` +
    `<p class="field-add-row-notice" id="field-add-row-notice" hidden></p>` +
    `<form class="field-add-row" id="field-add-row-form" aria-labelledby="field-add-row-h" hidden novalidate>` +
    `<h4 class="field-add-row-h" id="field-add-row-h">${esc(ADD_ROW_FORM_NAME)}</h4>` +
    `<div class="field-add-field"><label for="field-add-day">${esc(cols.day)}</label>` +
    `<input id="field-add-day" name="day" type="text" inputmode="decimal" autocomplete="off" aria-describedby="field-add-day-error">` +
    `<p class="field-add-row-error" id="field-add-day-error" hidden></p></div>` +
    `<div class="field-add-field"><label for="field-add-value">${esc(cols.value)}</label>` +
    `<input id="field-add-value" name="value" type="text" inputmode="decimal" autocomplete="off" aria-describedby="field-add-value-error">` +
    `<p class="field-add-row-error" id="field-add-value-error" hidden></p></div>` +
    `<div class="field-add-actions"><button class="btn primary" id="field-add-submit" type="submit">ADD ROW</button>` +
    `<button class="btn" id="field-add-cancel" type="button">CANCEL</button></div></form></div>`;
}

export function dataCheckHtml(check, fileName = "", opts = {}) {
  const c = cleanCheck(check, fileName);
  if (!c) return "";
  const cols = cleanColumns(opts && opts.columns) || { day: "day", value: "value" };
  const name = `<p class="field-file-name" id="field-file-name">Field data file: <b>${esc(c.name)}</b></p>`;
  const head = `<div class="data-check-head"><h3 id="data-check-h">${DATA_CHECK_TITLE}</h3>` +
    `<div class="data-check-actions"><button class="btn data-check-add" id="add-row-btn" type="button">${ADD_ROW_TEXT}</button>` +
    `<button class="btn data-check-clear" id="data-check-clear" type="button">${DATA_CHECK_CLEAR_TEXT}</button></div></div>`;
  if (c.ok === false) {
    const badHead = `<div class="data-check-head"><h3 id="data-check-h">${DATA_CHECK_TITLE}</h3>` +
      `<div class="data-check-actions"><button class="btn data-check-clear" id="data-check-clear" type="button">${DATA_CHECK_CLEAR_TEXT}</button></div></div>`;
    return `<section class="data-check data-check-invalid" id="data-check" aria-labelledby="data-check-h">` +
      `${badHead}${name}<p class="data-check-status data-check-bad" id="data-check-status">${DATA_CHECK_BAD}</p>` +
      `<p class="data-check-detail" id="data-check-detail">${esc(c.detail)}</p></section>`;
  }
  const rows = c.rows.slice(0, 5).map((r) =>
    `<tr><td>${esc(r.day)}</td><td>${esc(r.value)}</td></tr>`).join("");
  const sheetLine = c.sheet ? `<p class="data-check-sheet" id="data-check-sheet">Sheet read: <b>${esc(c.sheet)}</b></p>` : "";
  const timeText = dataCheckTimeText(c);
  const timeLine = timeText ? `<p class="data-check-time" id="data-check-time">${esc(timeText)}</p>` : "";
  const cutLine = c.cut ? `<p class="data-check-cut" id="data-check-cut">${esc(FIELD_FILE_LONG_LINE)}</p>` : "";
  const readOnlyLine = Number(c.rows_read) > FIELD_TABLE_EDITABLE_LIMIT ? `<p class="data-check-readonly" id="data-check-readonly">${esc(FIELD_READONLY_LINE)}</p>` : "";
  const previewLine = Number(c.rows_read) > 5 ? `<p class="data-check-preview" id="data-check-preview">Showing the first 5 of ${esc(c.rows_read)} rows.</p>` : "";
  return `<section class="data-check" id="data-check" aria-labelledby="data-check-h">` +
    `${head}${name}${sheetLine}${addRowFormHtml(cols)}` +
    `<p class="data-check-status data-check-ready" id="data-check-status">${DATA_CHECK_READY}</p>` +
    `<p class="data-check-summary" id="data-check-summary">Rows read: <b>${esc(c.rows_read)}</b> · ` +
    `First day: <b>${esc(c.first_day)}</b> · Last day: <b>${esc(c.last_day)}</b></p>` +
    `${timeLine}${cutLine}${readOnlyLine}${previewLine}` +
    `<table class="data data-check-table" id="data-check-table">` +
    `<caption>First 5 rows: day and value columns</caption>` +
    `<thead><tr><th scope="col">day</th><th scope="col">value (µg/L)</th></tr></thead>` +
    `<tbody>${rows}</tbody></table></section>`;
}

function legacyFileBody(file) {
  if (file.error) {
    return `<div class="callout warn field-file-error" id="field-file-error" role="alert" aria-label="Data file error">${esc(file.error)}</div>`;
  }
  const warnings = Array.isArray(file.warnings) ? file.warnings : [];
  if (!warnings.length) {
    return `<p class="small field-file-clean" id="field-file-clean">No data warnings.</p>`;
  }
  const items = warnings.map((line) => `<li>${esc(line)}</li>`).join("");
  return `<section class="callout warn data-warnings" id="data-warnings" aria-labelledby="data-warnings-h">` +
    `<h3 id="data-warnings-h">${esc(FIELD_FILE_TITLE)}</h3>` +
    `<p class="small data-warnings-count" id="data-warnings-count">${esc(warningCountLine(warnings.length))}</p>` +
    `<ul class="data-warnings-list" id="data-warnings-list">${items}</ul></section>`;
}

// Plain warnings list, no table and no focusable elements (old files without a check stay identical).
// A chosen file with a Data check adds the read-only block, summary table and CLEAR FILE button.
export function fieldFileHtml(file) {
  if (!file || !file.name) return "";
  const legacyName = `<p class="field-file-name" id="field-file-name">Field data file: <b>${esc(file.name)}</b></p>`;
  if (file.check) {
    const check = dataCheckHtml(file.check, file.name, { columns: file.columns });
    if (check) return check + legacyFileBody(file);
  }
  return legacyName + legacyFileBody(file);
}

function cleanObservation(o) {
  if (!isObj(o)) return null;
  const t = Number(o.t_start), tau = Number(o.tau), dl = Number(o.dl);
  if (!Number.isFinite(t) || !Number.isFinite(tau) || !Number.isFinite(dl)) return null;
  const value = o.value == null ? null : Number(o.value);
  if (value != null && !Number.isFinite(value)) return null;
  return { t_start: t, tau, value, dl, sampled: o.sampled !== false, source: "user" };
}

// Pending schema for a chosen Field data file. It keeps only the preview and parsed
// rows needed after a refresh; the raw uploaded file text is never stored.
export function pendingDataCheckRecord({ name, check, warnings = [], observations = null, forecast_day = null, error = null, columns = null, limit_unit = null,
  has_own_limits = null, own_limit_min = null, own_limit_max = null } = {}) {
  const c = cleanCheck(check, name);
  if (!c) return null;
  const cleanWarnings = Array.isArray(warnings)
    ? warnings.filter((w) => typeof w === "string" && w.trim()).slice(0, 50).map((w) => w.trim()) : [];
  let obs = null;
  if (c.ok === true && Array.isArray(observations) && observations.length) {
    obs = [];
    for (const o of observations.slice(0, FIELD_FILE_MAX_ROWS)) {
      const clean = cleanObservation(o);
      if (!clean) return null;
      obs.push(clean);
    }
  }
  const day = forecast_day == null || forecast_day === "" ? null : Number(forecast_day);
  const cleanDay = day != null && Number.isFinite(day) ? day : null;
  const rec = {
    tool: DATA_CHECK_TOOL,
    version: DATA_CHECK_VERSION,
    name: c.name,
    check: c,
    warnings: cleanWarnings,
    observations: obs,
    forecast_day: cleanDay,
    columns: cleanColumns(columns) || { day: "day", value: "value" },
    limit_unit: limit_unit === "mg/L" ? "mg/L" : "ug/L",
    error: typeof error === "string" && error.trim() ? error.trim().slice(0, 300) : null,
  };
  const ownHas = has_own_limits === true || (check && check.has_own_limits === true);
  // accept top-level own limits passed via has_own_limits param only; check top-level not available here
  if (ownHas) {
    rec.has_own_limits = true;
    const mn = own_limit_min != null ? own_limit_min : null;
    const mx = own_limit_max != null ? own_limit_max : null;
    if (mn != null) rec.own_limit_min = Number(mn);
    if (mx != null) rec.own_limit_max = Number(mx);
  }
  return rec;
}

export function writeDataCheck(storage, record) {
  if (!storage || typeof storage.setItem !== "function") return null;
  const clean = pendingDataCheckRecord(record && {
    name: record.name, check: record.check, warnings: record.warnings,
    observations: record.observations, forecast_day: record.forecast_day, error: record.error,
    columns: record.columns, limit_unit: record.limit_unit,
  });
  if (!clean) return null;
  try {
    storage.setItem(DATA_CHECK_KEY, JSON.stringify(clean));
  } catch {
    return null;
  }
  return clean;
}

export function readDataCheck(storage) {
  if (!storage || typeof storage.getItem !== "function") return null;
  let raw;
  try { raw = storage.getItem(DATA_CHECK_KEY); } catch { return null; }
  if (!raw) return null;
  let data;
  try { data = JSON.parse(raw); } catch { return null; }
  if (!isObj(data) || data.tool !== DATA_CHECK_TOOL || data.version !== DATA_CHECK_VERSION) return null;
  const clean = pendingDataCheckRecord(data);
  if (!clean) return null;
  if (clean.check.ok === true && !clean.observations) return null;
  return clean;
}

export function clearDataCheck(storage) {
  if (!storage || typeof storage.removeItem !== "function") return false;
  try {
    storage.removeItem(DATA_CHECK_KEY);
    return true;
  } catch {
    return false;
  }
}
