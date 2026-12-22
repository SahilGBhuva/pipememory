// Field data file warnings and read-only Data check block. Local only, no dependency.
export const FIELD_FILE_URL = "/api/field/parse_csv";
export const FIELD_FILE_TITLE = "Data warnings";
export const DATA_CHECK_TITLE = "Data check";
export const DATA_CHECK_READY = "Data looks ready.";
export const DATA_CHECK_BAD = "This file cannot be used.";
export const DATA_CHECK_CLEAR_TEXT = "CLEAR FILE";
export const DATA_CHECK_CLEAR_ANNOUNCE = "File cleared.";
export const DATA_CHECK_KEY = "pm-data-check";
export const DATA_CHECK_TOOL = "pipememory";
export const DATA_CHECK_VERSION = 1;
export const FIELD_FILE_MAX_ROWS = 5000;
export const FIELD_FILE_MAX_BYTES = 900000;
export const FIELD_FILE_LONG_LINE = "This file is long. The tool reads the first 5,000 rows.";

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
  const header = splitCsvLine(lines[0]).map((h) => h.trim().toLowerCase().replace(/ /g, "_").replace(/-/g, "_"));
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
    const sec = Number(check.seconds);
    if (check.seconds != null && Number.isFinite(sec) && sec >= 0) out.seconds = sec;
    if (check.cut === true) out.cut = true;
    const total = Number(check.rows_in_file);
    if (check.rows_in_file != null && Number.isInteger(total) && total > n) out.rows_in_file = total;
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
  return `${DATA_CHECK_TITLE}: ${n} row${n === 1 ? "" : "s"} read from ${name}. ${DATA_CHECK_READY}`;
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

export function dataCheckHtml(check, fileName = "") {
  const c = cleanCheck(check, fileName);
  if (!c) return "";
  const name = `<p class="field-file-name" id="field-file-name">Field data file: <b>${esc(c.name)}</b></p>`;
  const head = `<div class="data-check-head"><h3 id="data-check-h">${DATA_CHECK_TITLE}</h3>` +
    `<button class="btn data-check-clear" id="data-check-clear" type="button">${DATA_CHECK_CLEAR_TEXT}</button></div>`;
  if (c.ok === false) {
    return `<section class="data-check data-check-invalid" id="data-check" aria-labelledby="data-check-h">` +
      `${head}${name}<p class="data-check-status data-check-bad" id="data-check-status">${DATA_CHECK_BAD}</p>` +
      `<p class="data-check-detail" id="data-check-detail">${esc(c.detail)}</p></section>`;
  }
  const rows = c.rows.slice(0, 5).map((r) =>
    `<tr><td>${esc(r.day)}</td><td>${esc(r.value)}</td></tr>`).join("");
  const timeText = dataCheckTimeText(c);
  const timeLine = timeText ? `<p class="data-check-time" id="data-check-time">${esc(timeText)}</p>` : "";
  const cutLine = c.cut ? `<p class="data-check-cut" id="data-check-cut">${esc(FIELD_FILE_LONG_LINE)}</p>` : "";
  return `<section class="data-check" id="data-check" aria-labelledby="data-check-h">` +
    `${head}${name}` +
    `<p class="data-check-status data-check-ready" id="data-check-status">${DATA_CHECK_READY}</p>` +
    `<p class="data-check-summary" id="data-check-summary">Rows read: <b>${esc(c.rows_read)}</b> · ` +
    `First day: <b>${esc(c.first_day)}</b> · Last day: <b>${esc(c.last_day)}</b></p>` +
    `${timeLine}${cutLine}` +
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
    const check = dataCheckHtml(file.check, file.name);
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
export function pendingDataCheckRecord({ name, check, warnings = [], observations = null, forecast_day = null, error = null } = {}) {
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
  return {
    tool: DATA_CHECK_TOOL,
    version: DATA_CHECK_VERSION,
    name: c.name,
    check: c,
    warnings: cleanWarnings,
    observations: obs,
    forecast_day: cleanDay,
    error: typeof error === "string" && error.trim() ? error.trim().slice(0, 300) : null,
  };
}

export function writeDataCheck(storage, record) {
  if (!storage || typeof storage.setItem !== "function") return null;
  const clean = pendingDataCheckRecord(record && {
    name: record.name, check: record.check, warnings: record.warnings,
    observations: record.observations, forecast_day: record.forecast_day, error: record.error,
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
