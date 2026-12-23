// All cases: one table of every saved case on this device, one CSV file, and one
// report pack with the ticked cases only. Local only, no dependency, no outside request.
export const ALL_CASES_TITLE = "All cases";
export const ALL_CASES_EMPTY = "No saved cases yet.";
export const ALL_CASES_EXPORT_TEXT = "EXPORT ALL CASES";
export const ALL_CASES_PACK_TEXT = "SAVE REPORT PACK";
export const ALL_CASES_PACK_PREFIX = "pipememory-report-pack-";
export const ALL_CASES_UNREADABLE = "This case could not be read.";
export const ALL_CASES_SELECT_ALL = "Select all cases";
export const ALL_CASES_MISSING = "-";
export const ALL_CASES_CSV_PREFIX = "pipememory-all-cases-";
export const ALL_CASES_COLUMNS = ["Case name", "Date saved", "Rows", "Detection limit", "Wait check", "Data check"];
export const ALL_CASES_KEYS = ["case_name", "date_saved", "rows", "detection_limit", "wait_check", "data_check"];
export const ALL_CASES_CSV_COLUMNS = [...ALL_CASES_COLUMNS, "Note"];
export const ALL_CASES_CSV_KEYS = [...ALL_CASES_KEYS, "note"];
export const ALL_CASES_MIN_POINTS = 6;
export const ALL_CASES_GAP_DAYS = 60;
export const ALL_CASES_WAIT_ENOUGH = "Enough samples are in hand.";
export const ALL_CASES_WAIT_SPARSE = "The data cannot say yet.";
export const ALL_CASES_WAIT_NEED_ONE = "1 more sample is needed.";
export const ALL_CASES_WAIT_NEED_MANY = (need) => `${need} more samples are needed.`;
export const ALL_CASES_DATA_PASS = "Pass";
export const ALL_CASES_DATA_WARNING = "Warning";

function textValue(value) {
  if (value === null || value === undefined) return "";
  const text = typeof value === "number" && !Number.isFinite(value) ? "" : String(value);
  return text.trim() === "" ? "" : text.trim();
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function parseCaseText(record) {
  const raw = typeof record?.case_text === "string" ? record.case_text.trim() : "";
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

function caseScenario(parsed) {
  return String(parsed?.scenario ?? "").trim().toLowerCase();
}

function caseRows(parsed) {
  if (!parsed || !parsed.inputs || typeof parsed.inputs !== "object") return null;
  if (caseScenario(parsed) === "epa") {
    return Array.isArray(parsed.inputs.observed_days) ? parsed.inputs.observed_days.length : null;
  }
  return Array.isArray(parsed.inputs.observations) ? parsed.inputs.observations.length : null;
}

function caseLimit(parsed) {
  if (!parsed || !parsed.results || typeof parsed.results !== "object") return "";
  const results = parsed.results;
  const diagnostics = results.diagnostics && typeof results.diagnostics === "object" ? results.diagnostics : {};
  let limit = textValue(diagnostics.dl);
  if (limit === "") {
    const observations = Array.isArray(parsed.inputs?.observations) ? parsed.inputs.observations : [];
    for (let i = observations.length - 1; i >= 0; i--) {
      const row = observations[i];
      if (row && typeof row === "object" && row.sampled !== false) {
        const value = textValue(row.dl);
        if (value !== "") { limit = value; break; }
      }
    }
  }
  const unit = textValue(results.units);
  if (limit === "" || unit === "") return "";
  return `${limit} ${unit}`;
}

function caseWaitAnswer(parsed) {
  if (!parsed) return ALL_CASES_MISSING;
  const scenario = caseScenario(parsed);
  if (scenario !== "field" && scenario !== "custom") return ALL_CASES_MISSING;
  const observations = parsed.inputs && typeof parsed.inputs === "object" ? parsed.inputs.observations : null;
  if (!Array.isArray(observations)) return ALL_CASES_MISSING;
  let sampled = 0;
  const starts = [];
  for (const row of observations) {
    if (!row || typeof row !== "object") continue;
    if (row.sampled !== false) sampled += 1;
    if (row.t_start === null || row.t_start === undefined || row.t_start === "") continue;
    const start = Number(row.t_start);
    if (Number.isFinite(start)) starts.push(start);
  }
  starts.sort((a, b) => a - b);
  for (let i = 1; i < starts.length; i++) {
    if (starts[i] - starts[i - 1] > ALL_CASES_GAP_DAYS + 1e-9) return ALL_CASES_WAIT_SPARSE;
  }
  if (sampled < ALL_CASES_MIN_POINTS) {
    const need = ALL_CASES_MIN_POINTS - sampled;
    return need === 1 ? ALL_CASES_WAIT_NEED_ONE : ALL_CASES_WAIT_NEED_MANY(need);
  }
  return ALL_CASES_WAIT_ENOUGH;
}

function caseDataCheck(parsed) {
  if (!parsed || !parsed.results || typeof parsed.results !== "object") return "";
  const diagnostics = parsed.results.diagnostics && typeof parsed.results.diagnostics === "object"
    ? parsed.results.diagnostics : {};
  if (diagnostics.mismatch || diagnostics.flow_blocked || diagnostics.options_not_used) return "warning";
  return "pass";
}

export function allCasesDate(savedAt) {
  const raw = textValue(savedAt);
  if (raw === "") return ALL_CASES_MISSING;
  const found = /^(\d{4}-\d{2}-\d{2})/.exec(raw);
  return found ? found[1] : raw;
}

export function allCasesDatePart(value) {
  if (value instanceof Date && !Number.isNaN(value.getTime())) return value.toISOString().slice(0, 10);
  const raw = textValue(value);
  if (raw === "") return "";
  const found = /^(\d{4}-\d{2}-\d{2})/.exec(raw);
  if (found) return found[1];
  const date = new Date(raw);
  return Number.isNaN(date.getTime()) ? "" : date.toISOString().slice(0, 10);
}

export function allCasesCsvName(day = new Date()) {
  const stamp = allCasesDatePart(day) || new Date().toISOString().slice(0, 10);
  return `${ALL_CASES_CSV_PREFIX}${stamp}.csv`;
}

export function allCasesPackName(day = new Date()) {
  const stamp = allCasesDatePart(day) || new Date().toISOString().slice(0, 10);
  return `${ALL_CASES_PACK_PREFIX}${stamp}.html`;
}

// The pack uses the same saved report HTML that SAVE REPORT FILE makes for one
// opened case. Take its body and its inline style; a report with no body is unreadable.
export function reportPackParts(html) {
  const text = typeof html === "string" ? html : "";
  if (!text.trim()) return null;
  const body = /<body[^>]*>([\s\S]*?)<\/body>/i.exec(text);
  if (!body || !body[1].trim()) return null;
  const style = /<style[^>]*>([\s\S]*?)<\/style>/i.exec(text);
  const cleanBody = body[1].replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, "").trim();
  if (!cleanBody) return null;
  return { css: style ? style[1] : "", body: cleanBody };
}

const PACK_CSS = `
html, body { margin: 0; padding: 0; }
body.pack { background: #e8ebe9; color: #111; font-family: "Helvetica Neue", Arial, "Liberation Sans", sans-serif; font-size: 10pt; line-height: 1.35; }
.pack-cover, .pack-case { width: 210mm; min-height: 297mm; margin: 12px auto; padding: 12mm 14mm; background: #fff; box-shadow: 0 0 0 1px #888; box-sizing: border-box; }
.pack-cover { break-after: page; page-break-after: always; }
.pack-case { break-before: page; page-break-before: always; }
.pack-cover-head { border-bottom: 1.2pt solid #111; padding-bottom: 8pt; margin-bottom: 10pt; }
.pack-cover-kicker { font-size: 8pt; letter-spacing: .08em; text-transform: uppercase; margin: 0 0 2pt; color: #444; }
.pack-cover h1 { font-family: Georgia, "Times New Roman", serif; font-weight: 500; font-size: 24pt; line-height: 1.15; margin: 0 0 8pt; color: #111; }
.pack-meta { display: flex; flex-wrap: wrap; gap: 6pt 24pt; margin: 0; font-size: 10.5pt; color: #111; }
.pack-meta b { font-weight: 700; }
.pack-cover-table { width: 100%; table-layout: fixed; border-collapse: collapse; margin: 4pt 0 0; font-size: 8.6pt; line-height: 1.3; }
.pack-cover-table caption { caption-side: top; text-align: left; font-size: 9pt; color: #444; padding: 0 0 5pt; }
.pack-cover-table th, .pack-cover-table td { border-bottom: .6pt solid #888; padding: 5pt 4pt; text-align: left; vertical-align: top; white-space: normal; overflow-wrap: anywhere; word-break: break-word; }
.pack-cover-table th { border-bottom: 1pt solid #111; font-weight: 700; color: #222; }
.pack-cover-table th:nth-child(1), .pack-cover-table td:nth-child(1) { width: 26%; }
.pack-cover-table th:nth-child(2), .pack-cover-table td:nth-child(2) { width: 12%; }
.pack-cover-table th:nth-child(3), .pack-cover-table td:nth-child(3) { width: 8%; }
.pack-cover-table th:nth-child(4), .pack-cover-table td:nth-child(4) { width: 14%; }
.pack-cover-table th:nth-child(5), .pack-cover-table td:nth-child(5) { width: 24%; }
.pack-cover-table th:nth-child(6), .pack-cover-table td:nth-child(6) { width: 16%; }
.pack-case-name { font-family: Georgia, "Times New Roman", serif; font-size: 16pt; font-weight: 600; line-height: 1.2; margin: 0 0 8pt; padding: 0 0 5pt; border-bottom: 1.2pt solid #111; color: #111; overflow-wrap: anywhere; word-break: break-word; }
.pack-case .sheet { width: auto; min-height: 0; margin: 0; padding: 0; box-shadow: none; background: #fff; }
.pack-case-unreadable { font-size: 11pt; margin: 10pt 0 0; padding: 8pt 10pt; border-left: 3pt solid #b00020; background: #fff4f4; color: #111; }
@media screen and (max-width: 820px) {
  body.pack { font-size: 10pt; line-height: 1.35; }
  .pack-cover, .pack-case { width: auto; min-height: 0; margin: 0 0 12px; padding: 14px 12px 18px; box-shadow: none; }
  .pack-cover h1 { font-size: 21pt; }
  .pack-meta { display: block; }
  .pack-meta span { display: block; margin-bottom: 3pt; }
  .pack-cover-table { font-size: 7.6pt; }
  .pack-cover-table th, .pack-cover-table td { padding: 4px 2px; }
  .pack-cover-table th { font-size: 7pt; }
  .pack-cover-table th:nth-child(1), .pack-cover-table td:nth-child(1) { width: 24%; }
  .pack-cover-table th:nth-child(2), .pack-cover-table td:nth-child(2) { width: 11%; }
  .pack-cover-table th:nth-child(3), .pack-cover-table td:nth-child(3) { width: 10%; }
  .pack-cover-table th:nth-child(4), .pack-cover-table td:nth-child(4) { width: 16%; }
  .pack-cover-table th:nth-child(5), .pack-cover-table td:nth-child(5) { width: 23%; }
  .pack-cover-table th:nth-child(6), .pack-cover-table td:nth-child(6) { width: 16%; }
  .pack-case-name { font-size: 15pt; }
  .pack-case .sheet { padding: 0; }
}
@media print {
  html, body { background: #fff; }
  body.pack { background: #fff; font-size: 8.5pt; }
  .pack-cover, .pack-case { width: auto; min-height: 0; margin: 0; padding: 0; box-shadow: none; }
  .pack-cover { break-after: page; page-break-after: always; }
  .pack-case { break-before: page; page-break-before: always; }
  .pack-case-name { break-after: avoid; page-break-after: avoid; }
  .pack-cover-table { font-size: 8pt; }
}
`;

function coverCell(value) {
  const text = value === null || value === undefined ? "" : String(value).trim();
  return escapeHtml(text === "" ? ALL_CASES_MISSING : text);
}

// One cover page plus one page per ticked case in table order. A missing or bad
// report becomes its own error page and never stops the other pages.
export function reportPackHtml({ date = "", rows = [], pages = [], reportCss = "" } = {}) {
  const list = Array.isArray(rows) ? rows : [];
  const dateText = allCasesDatePart(date) || escapeHtml(String(date ?? "").trim()) || allCasesDatePart(new Date());
  const coverRows = list.map((row) => (
    "<tr>" + ALL_CASES_KEYS.map((key) => `<td>${coverCell(row?.[key])}</td>`).join("") + "</tr>"
  )).join("\n");
  const cover = `<section class="pack-cover" id="pack-cover">
  <header class="pack-cover-head">
    <p class="pack-cover-kicker">PIPEMEMORY</p>
    <h1>Report pack</h1>
    <p class="pack-meta"><span><b>Date:</b> ${escapeHtml(dateText)}</span><span><b>Number of cases:</b> ${list.length}</span></p>
  </header>
  <table class="pack-cover-table">
    <caption>Saved cases in this pack: one row per case</caption>
    <thead><tr>${ALL_CASES_COLUMNS.map((label) => `<th scope="col">${escapeHtml(label)}</th>`).join("")}</tr></thead>
    <tbody>
${coverRows}
    </tbody>
  </table>
</section>`;
  const pageList = Array.isArray(pages) ? pages : [];
  const casePages = list.map((row, index) => {
    const page = pageList[index] || {};
    const name = escapeHtml(row?.case_name ?? ALL_CASES_MISSING);
    const body = page && !page.error && typeof page.body === "string" ? page.body.trim() : "";
    if (!body) {
      return `<section class="pack-case pack-case-error" id="pack-case-${index + 1}">
  <h2 class="pack-case-name">${name}</h2>
  <p class="pack-case-unreadable">${ALL_CASES_UNREADABLE}</p>
</section>`;
    }
    return `<section class="pack-case" id="pack-case-${index + 1}">
  <h2 class="pack-case-name">${name}</h2>
${body}
</section>`;
  }).join("\n");
  const styles = (typeof reportCss === "string" && reportCss.trim() ? reportCss + "\n" : "") + PACK_CSS;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PIPEMEMORY report pack - ${escapeHtml(dateText)}</title>
<style>${styles}</style>
</head>
<body class="pack">
${cover}
${casePages}
</body>
</html>
`;
}

export function allCasesCsvField(value) {
  const text = value === null || value === undefined ? "" : String(value);
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

// One row of display text for a saved case. A missing part gives "-"; a part that
// the saved case file holds can fill it, but no value is invented or converted.
export function allCasesRow(record, sourceIndex = -1) {
  const saved = record && typeof record === "object" ? record : {};
  const parsed = parseCaseText(saved);
  const name = textValue(saved.case_name) || textValue(parsed?.case_name) || ALL_CASES_MISSING;

  const savedDate = textValue(saved.saved_at) || textValue(parsed?.saved_at);

  let rows = textValue(saved.sample_days_count);
  if (rows === "") {
    const count = caseRows(parsed);
    rows = count === null ? ALL_CASES_MISSING : String(count);
  }

  const savedLimit = textValue(saved.detection_limit);
  const savedUnit = textValue(saved.unit);
  let limit = "";
  if (savedLimit !== "" && savedUnit !== "") limit = `${savedLimit} ${savedUnit}`;
  else if (savedLimit === "" && savedUnit === "") limit = caseLimit(parsed);
  if (limit === "") limit = ALL_CASES_MISSING;

  const status = textValue(saved.status).toLowerCase();
  let dataCheck = ALL_CASES_MISSING;
  if (status === "pass") dataCheck = ALL_CASES_DATA_PASS;
  else if (status === "warning") dataCheck = ALL_CASES_DATA_WARNING;
  else if (status === "") {
    const fromCase = caseDataCheck(parsed);
    if (fromCase === "pass") dataCheck = ALL_CASES_DATA_PASS;
    else if (fromCase === "warning") dataCheck = ALL_CASES_DATA_WARNING;
  }

  const note = saved.note === null || saved.note === undefined ? "" : String(saved.note);
  return {
    case_name: name,
    date_saved: allCasesDate(savedDate),
    rows,
    detection_limit: limit,
    wait_check: caseWaitAnswer(parsed),
    data_check: dataCheck,
    note,
    source_index: sourceIndex,
    record: saved,
  };
}

// Newest saved date first. Cases with no saved date go last, in their stored order.
export function allCasesRows(cases) {
  const list = Array.isArray(cases) ? cases : [];
  const items = list.map((record, index) => ({ record, index }));
  items.sort((a, b) => {
    const dateA = textValue(a.record?.saved_at);
    const dateB = textValue(b.record?.saved_at);
    if (dateA === "" && dateB === "") return a.index - b.index;
    if (dateA === "") return 1;
    if (dateB === "") return -1;
    if (dateA !== dateB) return dateA < dateB ? 1 : -1;
    return b.index - a.index;
  });
  return items.map((item) => allCasesRow(item.record, item.index));
}

export function allCasesCsv(rows) {
  const list = Array.isArray(rows) ? rows : [];
  const lines = [ALL_CASES_CSV_COLUMNS.map(allCasesCsvField).join(",")];
  for (const row of list) {
    lines.push(ALL_CASES_CSV_KEYS.map((key) => allCasesCsvField(row?.[key] ?? "")).join(","));
  }
  return lines.join("\n") + "\n";
}

// All cases panel: one row per saved case, row click opens that case, tick boxes
// choose cases for one report pack, and EXPORT ALL CASES saves one CSV with the
// same columns plus the full note.
export function wireAllCases({
  dialog, tbody, emptyNote, exportButton, openButton, closeButton,
  selectAll, packButton, getCases, onOpen, buildCaseReport, saveHtml, saveFile,
  announce, notify, saveCsv, today,
}) {
  if (!dialog || !tbody || !exportButton || !openButton) return null;
  let rows = [];
  let controls = [];
  const selectedKeys = new Set();
  let packBusy = false;

  function dialogOpen() {
    if (typeof dialog.open === "boolean") return dialog.open;
    return typeof dialog.hasAttribute === "function" && dialog.hasAttribute("open");
  }

  function returnFocus() {
    if (typeof openButton.focus === "function") openButton.focus();
  }

  function openDialog() {
    render(true);
    if (!dialogOpen()) {
      if (typeof dialog.showModal === "function") dialog.showModal();
      else if (typeof dialog.setAttribute === "function") dialog.setAttribute("open", "");
    }
    if (typeof dialog.focus === "function") dialog.focus();
  }

  function close() {
    if (typeof dialog.close === "function") {
      if (dialogOpen()) dialog.close();
    } else if (typeof dialog.removeAttribute === "function") {
      dialog.removeAttribute("open");
    }
    returnFocus();
  }

  function setExportEnabled(on) {
    exportButton.disabled = !on;
  }

  function clearRows() {
    if (typeof tbody.replaceChildren === "function") tbody.replaceChildren();
    else tbody.textContent = "";
  }

  function setAttr(el, name, value) {
    if (typeof el.setAttribute === "function") el.setAttribute(name, value);
    else el[name] = value;
  }

  function rowKey(row) {
    return `${row?.source_index ?? -1}\u0000${row?.case_name ?? ""}\u0000${row?.date_saved ?? ""}`;
  }

  function selectedRows() {
    return rows.filter((row) => selectedKeys.has(rowKey(row)));
  }

  function isPickTarget(event) {
    const target = event && event.target;
    if (!target) return false;
    const tag = String(target.tagName || target.tag || "").toLowerCase();
    if (tag === "input") return true;
    if (typeof target.closest === "function") {
      try {
        return !!target.closest("input.all-cases-check") || !!target.closest(".all-cases-open");
      } catch {}
    }
    return false;
  }

  function updatePackState() {
    const picked = selectedRows();
    if (packButton) {
      const label = picked.length ? `${ALL_CASES_PACK_TEXT} (${picked.length})` : ALL_CASES_PACK_TEXT;
      packButton.disabled = packBusy || picked.length === 0;
      packButton.textContent = label;
      setAttr(packButton, "aria-label", label);
    }
    if (selectAll) {
      selectAll.disabled = rows.length === 0;
      selectAll.checked = rows.length > 0 && picked.length === rows.length;
      selectAll.indeterminate = picked.length > 0 && picked.length < rows.length;
    }
    for (const item of controls) item.pick.checked = selectedKeys.has(item.key);
  }

  function openRecord(row) {
    const record = row?.record;
    const index = row?.source_index;
    close();
    let result;
    try {
      if (typeof onOpen === "function") result = onOpen(record, index);
    } catch (error) {
      const line = "Case failed to open: " + (error && error.message ? error.message : "unknown error");
      if (typeof announce === "function") announce(line);
      if (typeof notify === "function") notify(line, true);
      return null;
    }
    if (result && typeof result.catch === "function") result.catch(() => {});
    return result;
  }

  function render(resetSelection = false) {
    if (resetSelection) selectedKeys.clear();
    let current = [];
    try {
      current = typeof getCases === "function" ? getCases() : [];
    } catch {
      current = [];
    }
    rows = allCasesRows(current);
    const valid = new Set(rows.map(rowKey));
    for (const key of [...selectedKeys]) {
      if (!valid.has(key)) selectedKeys.delete(key);
    }
    clearRows();
    controls = [];
    const doc = tbody.ownerDocument || dialog.ownerDocument;
    if (doc && typeof doc.createElement === "function" && typeof tbody.appendChild === "function") {
      for (const row of rows) {
        const key = rowKey(row);
        const tr = doc.createElement("tr");
        tr.className = "all-cases-row";
        setAttr(tr, "data-case-index", String(row.source_index));

        const nameCell = doc.createElement("td");
        nameCell.className = "all-cases-name";
        setAttr(nameCell, "title", row.case_name);

        const pickWrap = doc.createElement("div");
        pickWrap.className = "all-cases-pick";
        const pick = doc.createElement("input");
        pick.type = "checkbox";
        setAttr(pick, "type", "checkbox");
        pick.className = "all-cases-check";
        pick.checked = selectedKeys.has(key);
        setAttr(pick, "aria-label", `Select case ${row.case_name}`);
        setAttr(pick, "title", `Select case ${row.case_name}`);
        pick.addEventListener("click", (event) => {
          if (event && typeof event.stopPropagation === "function") event.stopPropagation();
        });
        pick.addEventListener("change", () => {
          if (pick.checked) selectedKeys.add(key);
          else selectedKeys.delete(key);
          updatePackState();
        });
        pickWrap.appendChild(pick);

        const nameButton = doc.createElement("button");
        nameButton.type = "button";
        nameButton.className = "all-cases-open";
        nameButton.textContent = row.case_name;
        setAttr(nameButton, "title", row.case_name);
        setAttr(nameButton, "aria-label", `Open case ${row.case_name}`);
        nameButton.addEventListener("click", (event) => {
          if (event && typeof event.preventDefault === "function") event.preventDefault();
          if (event && typeof event.stopPropagation === "function") event.stopPropagation();
          openRecord(row);
        });
        pickWrap.appendChild(nameButton);
        nameCell.appendChild(pickWrap);
        tr.appendChild(nameCell);
        controls.push({ row, key, pick });

        for (const keyName of ALL_CASES_KEYS.slice(1)) {
          const cell = doc.createElement("td");
          cell.className = `all-cases-${keyName.replace(/_/g, "-")}`;
          if (keyName === "data_check") {
            if (row.data_check === ALL_CASES_DATA_PASS) cell.className += " all-cases-pass";
            else if (row.data_check === ALL_CASES_DATA_WARNING) cell.className += " all-cases-warning";
          }
          cell.textContent = row[keyName];
          tr.appendChild(cell);
        }
        tr.addEventListener("click", (event) => {
          if (isPickTarget(event)) return;
          if (event && typeof event.preventDefault === "function") event.preventDefault();
          openRecord(row);
        });
        tbody.appendChild(tr);
      }
    }
    if (emptyNote) {
      emptyNote.textContent = ALL_CASES_EMPTY;
      emptyNote.hidden = rows.length > 0;
    }
    setExportEnabled(rows.length > 0);
    updatePackState();
  }

  function currentDay() {
    try {
      return typeof today === "function" ? today() : new Date();
    } catch {
      return new Date();
    }
  }

  function currentCsvName() {
    return allCasesCsvName(currentDay());
  }

  function currentPackName() {
    return allCasesPackName(currentDay());
  }

  async function savePack() {
    if (packBusy) return null;
    const picked = selectedRows();
    if (!picked.length) return null;
    packBusy = true;
    updatePackState();
    const day = currentDay();
    const filename = allCasesPackName(day);
    const dateText = allCasesDatePart(day) || new Date().toISOString().slice(0, 10);
    const pages = [];
    let reportCss = "";
    try {
      for (const row of picked) {
        let page = { row, error: true, body: "" };
        try {
          const report = typeof buildCaseReport === "function"
            ? await buildCaseReport(row.record, row) : "";
          const parts = reportPackParts(report);
          if (parts && parts.body) {
            page = { row, error: false, body: parts.body };
            if (!reportCss && parts.css) reportCss = parts.css;
          }
        } catch {
          page = { row, error: true, body: "" };
        }
        pages.push(page);
      }
      const html = reportPackHtml({ date: dateText, rows: picked, pages, reportCss });
      if (typeof saveHtml === "function") saveHtml(html, filename);
      else if (typeof saveFile === "function") saveFile(html, filename);
      if (typeof notify === "function") notify(`Report pack saved: ${filename}`, false);
      if (typeof announce === "function") announce(`Report pack saved as ${filename}.`);
      return { html, filename };
    } catch (error) {
      const line = "Report pack failed: " + (error && error.message ? error.message : "unknown error");
      if (typeof notify === "function") notify(line, true);
      else if (typeof announce === "function") announce(line);
      return null;
    } finally {
      packBusy = false;
      updatePackState();
    }
  }

  openButton.addEventListener("click", (event) => {
    if (event && typeof event.preventDefault === "function") event.preventDefault();
    openDialog();
  });
  if (closeButton) closeButton.addEventListener("click", () => close());
  if (selectAll) {
    selectAll.addEventListener("click", (event) => {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
    });
    selectAll.addEventListener("change", () => {
      if (selectAll.checked) {
        for (const row of rows) selectedKeys.add(rowKey(row));
      } else {
        selectedKeys.clear();
      }
      updatePackState();
    });
  }
  exportButton.addEventListener("click", () => {
    if (!rows.length) return null;
    const csv = allCasesCsv(rows);
    const filename = currentCsvName();
    if (typeof saveCsv === "function") saveCsv(csv, filename);
    if (typeof notify === "function") notify(`All cases downloaded: ${filename}`, false);
    return { csv, filename };
  });
  if (packButton) {
    packButton.addEventListener("click", (event) => {
      if (event && typeof event.preventDefault === "function") event.preventDefault();
      return savePack();
    });
  }
  dialog.addEventListener("close", returnFocus);
  dialog.addEventListener("cancel", (event) => {
    if (event && typeof event.preventDefault === "function") event.preventDefault();
    close();
  });
  dialog.addEventListener("keydown", (event) => {
    if (event && event.key === "Escape") {
      if (typeof event.preventDefault === "function") event.preventDefault();
      close();
    }
  });
  dialog.addEventListener("click", (event) => {
    if (event && event.target === dialog) close();
  });

  render(true);
  return {
    open: openDialog,
    close,
    refresh: () => render(false),
    rows: () => rows.map((row) => ({ ...row })),
    selected: () => selectedRows().map((row) => ({ ...row })),
    csv: () => allCasesCsv(rows),
    csvName: currentCsvName,
    packName: currentPackName,
    pack: savePack,
  };
}
