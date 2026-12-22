// Field data file warnings: plain lines under the loaded file name. Local only, no dependency.
export const FIELD_FILE_URL = "/api/field/parse_csv";
export const FIELD_FILE_TITLE = "Data warnings";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export function warningCountLine(count) {
  const n = Number.isInteger(count) && count > 0 ? count : 0;
  return `${n} data warning${n === 1 ? "" : "s"}`;
}

export function warningAnnouncement(name, warnings) {
  const list = Array.isArray(warnings) ? warnings : [];
  if (!list.length) return "";
  return `${FIELD_FILE_TITLE}: ${warningCountLine(list.length)} in ${String(name || "field data file")}.`;
}

// Plain list, no table and no focusable elements: the list must not take focus.
export function fieldFileHtml(file) {
  if (!file || !file.name) return "";
  const name = `<p class="field-file-name" id="field-file-name">Field data file: <b>${esc(file.name)}</b></p>`;
  if (file.error) {
    return `${name}<div class="callout warn field-file-error" id="field-file-error" role="alert">${esc(file.error)}</div>`;
  }
  const warnings = Array.isArray(file.warnings) ? file.warnings : [];
  if (!warnings.length) {
    return `${name}<p class="small field-file-clean" id="field-file-clean">No data warnings.</p>`;
  }
  const items = warnings.map((line) => `<li>${esc(line)}</li>`).join("");
  return `${name}<section class="callout warn data-warnings" id="data-warnings" aria-labelledby="data-warnings-h">` +
    `<h3 id="data-warnings-h">${esc(FIELD_FILE_TITLE)}</h3>` +
    `<p class="small data-warnings-count" id="data-warnings-count">${esc(warningCountLine(warnings.length))}</p>` +
    `<ul class="data-warnings-list" id="data-warnings-list">${items}</ul></section>`;
}
