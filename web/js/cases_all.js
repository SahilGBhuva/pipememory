// All cases: one table of every saved case on this device, plus one CSV file.
// Local only, no dependency, no outside request.
export const ALL_CASES_TITLE = "All cases";
export const ALL_CASES_EMPTY = "No saved cases yet.";
export const ALL_CASES_EXPORT_TEXT = "EXPORT ALL CASES";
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

// All cases panel: one row per saved case, row click opens that case, and
// EXPORT ALL CASES saves one CSV with the same columns plus the full note.
export function wireAllCases({
  dialog, tbody, emptyNote, exportButton, openButton, closeButton,
  getCases, onOpen, announce, notify, saveCsv, today,
}) {
  if (!dialog || !tbody || !exportButton || !openButton) return null;
  let rows = [];

  function dialogOpen() {
    if (typeof dialog.open === "boolean") return dialog.open;
    return typeof dialog.hasAttribute === "function" && dialog.hasAttribute("open");
  }

  function returnFocus() {
    if (typeof openButton.focus === "function") openButton.focus();
  }

  function openDialog() {
    render();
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

  function render() {
    let current = [];
    try {
      current = typeof getCases === "function" ? getCases() : [];
    } catch {
      current = [];
    }
    rows = allCasesRows(current);
    clearRows();
    const doc = tbody.ownerDocument || dialog.ownerDocument;
    if (doc && typeof doc.createElement === "function" && typeof tbody.appendChild === "function") {
      for (const row of rows) {
        const tr = doc.createElement("tr");
        tr.className = "all-cases-row";
        setAttr(tr, "data-case-index", String(row.source_index));

        const nameCell = doc.createElement("td");
        nameCell.className = "all-cases-name";
        setAttr(nameCell, "title", row.case_name);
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
        nameCell.appendChild(nameButton);
        tr.appendChild(nameCell);

        for (const key of ALL_CASES_KEYS.slice(1)) {
          const cell = doc.createElement("td");
          cell.className = `all-cases-${key.replace(/_/g, "-")}`;
          if (key === "data_check") {
            if (row.data_check === ALL_CASES_DATA_PASS) cell.className += " all-cases-pass";
            else if (row.data_check === ALL_CASES_DATA_WARNING) cell.className += " all-cases-warning";
          }
          cell.textContent = row[key];
          tr.appendChild(cell);
        }
        tr.addEventListener("click", (event) => {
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
  }

  function currentCsvName() {
    let day;
    try {
      day = typeof today === "function" ? today() : new Date();
    } catch {
      day = new Date();
    }
    return allCasesCsvName(day);
  }

  openButton.addEventListener("click", (event) => {
    if (event && typeof event.preventDefault === "function") event.preventDefault();
    openDialog();
  });
  if (closeButton) closeButton.addEventListener("click", () => close());
  exportButton.addEventListener("click", () => {
    if (!rows.length) return null;
    const csv = allCasesCsv(rows);
    const filename = currentCsvName();
    if (typeof saveCsv === "function") saveCsv(csv, filename);
    if (typeof notify === "function") notify(`All cases downloaded: ${filename}`, false);
    return { csv, filename };
  });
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

  render();
  return {
    open: openDialog,
    close,
    refresh: render,
    rows: () => rows.map((row) => ({ ...row })),
    csv: () => allCasesCsv(rows),
    csvName: currentCsvName,
  };
}
