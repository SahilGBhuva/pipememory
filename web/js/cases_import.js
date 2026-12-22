// Import saved cases from the CSV that Export all cases writes. Local only, no dependency.
export const IMPORT_URL = "/api/cases/import";
export const SAVED_CASES_KEY = "pm-saved-cases";
export const SAVED_CASES_MAX = 500;
export const SAVED_NOTE_MAX = 120;
export const SAVED_SEARCH_EMPTY = "No case matches that.";
export const IMPORT_NO_ROWS = "The file has no data rows.";

export function importCasesLine(imported, skipped) {
  return `${imported} case${imported === 1 ? "" : "s"} imported, ${skipped} skipped`;
}

export function caseKey(item) {
  return `${String(item?.case_name ?? "").trim()}\u0000${String(item?.saved_at ?? "").trim()}`;
}

export function existingCases(cases) {
  return (Array.isArray(cases) ? cases : []).map((c) => ({
    case_name: String(c?.case_name ?? "").trim(),
    saved_at: String(c?.saved_at ?? "").trim(),
  }));
}

export function mergeImportedCases(saved, imported) {
  const out = Array.isArray(saved) ? saved.slice() : [];
  const keys = new Set(out.map(caseKey));
  for (const c of Array.isArray(imported) ? imported : []) {
    if (!c || typeof c !== "object" || Array.isArray(c)) continue;
    const key = caseKey(c);
    if (keys.has(key)) continue;
    keys.add(key);
    out.push(c);
  }
  return out.slice(0, SAVED_CASES_MAX);
}

export function readSavedCases(storage) {
  if (!storage || typeof storage.getItem !== "function") return [];
  let raw = null;
  try { raw = storage.getItem(SAVED_CASES_KEY); } catch { return []; }
  if (!raw) return [];
  let data = null;
  try { data = JSON.parse(raw); } catch { return []; }
  if (!Array.isArray(data)) return [];
  return data.filter((c) => c && typeof c === "object" && !Array.isArray(c)).slice(0, SAVED_CASES_MAX);
}

export function writeSavedCases(storage, cases) {
  if (!storage || typeof storage.setItem !== "function") return false;
  try {
    storage.setItem(SAVED_CASES_KEY, JSON.stringify((Array.isArray(cases) ? cases : []).slice(0, SAVED_CASES_MAX)));
    return true;
  } catch {
    return false;
  }
}

export function savedCaseNote(c) {
  return String(c?.note ?? "").replace(/[\r\n]+/g, " ").trim().slice(0, SAVED_NOTE_MAX);
}

export function cleanSavedNote(raw) {
  return String(raw ?? "").replace(/[\r\n]+/g, " ").trim().slice(0, SAVED_NOTE_MAX);
}

export function filterSavedCases(cases, query) {
  const list = Array.isArray(cases) ? cases : [];
  const q = String(query ?? "").trim().toLowerCase();
  if (!q) return list.slice();
  return list.filter((c) => (
    String(c?.case_name ?? "").toLowerCase().includes(q)
    || savedCaseNote(c).toLowerCase().includes(q)
  ));
}

export function savedCasesCountLine(shown, total) {
  return `Showing ${Number(shown) || 0} of ${Number(total) || 0} cases`;
}

export function filledColumnsLine(filled) {
  const items = (Array.isArray(filled) ? filled : [])
    .map((f) => ({ column: String(f?.column ?? "").trim(), value: String(f?.default ?? "") }))
    .filter((f) => f.column);
  if (!items.length) return "";
  const parts = items.map((f) => `${f.column} = ${f.value === "" ? "(empty)" : f.value}`);
  return `Filled in missing columns: ${parts.join(", ")}.`;
}

export function skipLine(skip) {
  const row = skip && skip.row != null ? `Row ${skip.row}` : "Row ?";
  const name = String(skip?.case_name ?? "").trim();
  const reason = String(skip?.reason ?? "").trim() || "skipped";
  return name ? `${row} (${name}): ${reason}` : `${row}: ${reason}`;
}

// Plain lines for one saved case card. They show all exported values, with "not recorded" for blanks.
export function savedCaseLines(c) {
  const g = (k) => String(c?.[k] ?? "").trim();
  const or = (value, fallback = "not recorded") => (value === "" ? fallback : value);
  const unit = g("unit");
  return [
    or(g("case_name"), "Unnamed case"),
    `Saved: ${or(g("saved_at"))} · Status: ${or(g("status"))}`,
    `${or(g("pipe_material"))} · inner radius ${or(g("inner_radius_cm"))} cm · wall ${or(g("wall_thickness_cm"))} cm · detection limit ${or(g("detection_limit"))} ${unit}`.trim(),
    `Forecast day ${or(g("forecast_day"))} · sample wait ${or(g("sample_wait_hours"))} h · budget ${or(g("budget"))} · sample days ${or(g("sample_days_count"))}`,
    `Fit q05–q95 ${or(g("fit_q05"))}–${or(g("fit_q95"))} ${unit} · fit q50 ${or(g("fit_q50"))}`.trim(),
    `Fit q25 ${or(g("fit_q25"))} · fit q75 ${or(g("fit_q75"))} · forecast low–high ${or(g("forecast_low"))}–${or(g("forecast_high"))}`,
  ];
}

// Import cases panel: read a CSV, keep the good rows in the saved-case list on this device,
// search and note saved cases, and show one summary line plus skipped row reasons.
export function wireImportCases({
  dialog, summary, note, filled, skipped, skippedWrap, savedList, savedCount, emptyNote,
  searchInput, searchCount, clearButton, noMatch,
  closeButton, openButton, fileInput, storage, announce, notify, requestImport,
}) {
  if (!dialog || !summary || !openButton || !fileInput) return null;
  let saved = readSavedCases(storage);
  let seq = 0;
  let query = "";
  let editingIndex = -1;

  function dialogOpen() {
    if (typeof dialog.open === "boolean") return dialog.open;
    return typeof dialog.hasAttribute === "function" && dialog.hasAttribute("open");
  }

  function returnFocus() {
    if (typeof openButton.focus === "function") openButton.focus();
  }

  function openDialog() {
    if (!dialogOpen()) {
      if (typeof dialog.showModal === "function") dialog.showModal();
      else if (typeof dialog.setAttribute === "function") dialog.setAttribute("open", "");
    }
    if (typeof dialog.focus === "function") dialog.focus();
  }

  function close() {
    seq++;
    editingIndex = -1;
    if (typeof dialog.close === "function") {
      if (dialogOpen()) dialog.close();
    } else if (typeof dialog.removeAttribute === "function") {
      dialog.removeAttribute("open");
    }
    returnFocus();
  }

  function clearNode(node) {
    if (!node) return;
    if (typeof node.replaceChildren === "function") node.replaceChildren();
    else node.textContent = "";
  }

  function makeItem(doc, tag, className, text) {
    const el = doc.createElement(tag);
    el.className = className;
    el.textContent = text;
    return el;
  }

  function setAttr(el, name, value) {
    if (typeof el.setAttribute === "function") el.setAttribute(name, value);
    else el[name] = value;
  }

  function searchActive() {
    return query.trim() !== "";
  }

  function currentListLine() {
    const shown = filterSavedCases(saved, query).length;
    if (searchActive() && shown === 0) return SAVED_SEARCH_EMPTY;
    return savedCasesCountLine(shown, saved.length);
  }

  function announceList() {
    if (typeof announce === "function") announce(currentListLine());
  }

  function persistSaved() {
    writeSavedCases(storage, saved);
  }

  function renderEditor(doc, c, origIndex) {
    const form = doc.createElement("form");
    form.className = "case-note-edit";
    form.setAttribute?.("novalidate", "");
    const label = doc.createElement("label");
    label.textContent = "Note (optional)";
    label.setAttribute?.("for", "case-note-edit-input");
    const input = doc.createElement("input");
    input.type = "text";
    setAttr(input, "id", "case-note-edit-input");
    input.name = "note";
    setAttr(input, "maxlength", String(SAVED_NOTE_MAX));
    setAttr(input, "autocomplete", "off");
    input.value = savedCaseNote(c);
    const saveBtn = doc.createElement("button");
    saveBtn.type = "button";
    saveBtn.className = "btn primary import-case-note-save";
    saveBtn.textContent = "Save note";
    saveBtn.setAttribute?.("id", "case-note-edit-save");
    const cancelBtn = doc.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "btn import-case-note-cancel";
    cancelBtn.textContent = "Cancel";
    cancelBtn.setAttribute?.("id", "case-note-edit-cancel");

    function finishSave() {
      const value = cleanSavedNote(input.value);
      const current = saved[origIndex];
      if (!current) return;
      saved = saved.map((item, i) => (i === origIndex ? { ...item, note: value } : item));
      persistSaved();
      editingIndex = -1;
      renderSaved();
      announceList();
    }

    function finishCancel() {
      editingIndex = -1;
      renderSaved();
    }

    input.addEventListener("keydown", (e) => {
      if (e && e.key === "Enter") {
        if (typeof e.preventDefault === "function") e.preventDefault();
        finishSave();
      } else if (e && e.key === "Escape") {
        if (typeof e.preventDefault === "function") e.preventDefault();
        if (typeof e.stopPropagation === "function") e.stopPropagation();
        finishCancel();
      }
    });
    form.addEventListener("submit", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      finishSave();
    });
    saveBtn.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      finishSave();
    });
    cancelBtn.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      finishCancel();
    });

    form.appendChild(label);
    form.appendChild(input);
    form.appendChild(saveBtn);
    form.appendChild(cancelBtn);
    return { form, input };
  }

  function renderSaved() {
    if (savedCount) savedCount.textContent = String(saved.length);
    const shown = filterSavedCases(saved, query);
    const searching = searchActive();
    if (emptyNote) emptyNote.hidden = saved.length > 0 || searching;
    if (searchCount) searchCount.textContent = savedCasesCountLine(shown.length, saved.length);
    if (noMatch) {
      noMatch.textContent = SAVED_SEARCH_EMPTY;
      noMatch.hidden = !(searching && shown.length === 0);
    }
    if (!savedList) return;
    clearNode(savedList);
    const doc = savedList.ownerDocument || dialog.ownerDocument;
    if (!doc || typeof doc.createElement !== "function" || typeof savedList.appendChild !== "function") return;
    for (const c of shown) {
      const origIndex = saved.indexOf(c);
      const li = doc.createElement("li");
      li.className = "import-case";
      const lines = savedCaseLines(c);
      li.appendChild(makeItem(doc, "strong", "import-case-name", lines[0]));
      const caseNote = savedCaseNote(c);
      if (caseNote) {
        li.appendChild(makeItem(doc, "span", "import-case-note", caseNote));
      }
      for (let i = 1; i < lines.length; i++) {
        li.appendChild(makeItem(doc, "span", "import-case-line", lines[i]));
      }
      if (origIndex === editingIndex) {
        const editor = renderEditor(doc, c, origIndex);
        li.appendChild(editor.form);
      } else {
        const editBtn = doc.createElement("button");
        editBtn.type = "button";
        editBtn.className = "btn import-case-edit";
        editBtn.textContent = "EDIT NOTE";
        editBtn.setAttribute("aria-label", "EDIT NOTE");
        editBtn.addEventListener("click", (e) => {
          if (e && typeof e.preventDefault === "function") e.preventDefault();
          editingIndex = origIndex;
          renderSaved();
          if (savedList.querySelector) {
            const input = savedList.querySelector("#case-note-edit-input");
            if (input && typeof input.focus === "function") input.focus();
          }
        });
        li.appendChild(editBtn);
      }
      savedList.appendChild(li);
    }
  }

  function addSavedCase(record) {
    if (!record || typeof record !== "object" || Array.isArray(record)) return null;
    const clean = {
      ...record,
      case_name: String(record.case_name ?? "").trim(),
      saved_at: String(record.saved_at ?? "").trim(),
      note: cleanSavedNote(record.note),
    };
    if (typeof record.case_text === "string") clean.case_text = record.case_text;
    else delete clean.case_text;
    const key = caseKey(clean);
    const at = saved.findIndex((c) => caseKey(c) === key);
    if (at >= 0 && saved[at].note === clean.note && saved[at].case_text === clean.case_text) {
      saved = saved.map((c, i) => (i === at ? clean : c));
    } else {
      saved = saved.concat(clean).slice(-SAVED_CASES_MAX);
    }
    persistSaved();
    renderSaved();
    return clean;
  }

  function editSavedNote(index, raw) {
    if (!Number.isInteger(index) || index < 0 || index >= saved.length) return null;
    const value = cleanSavedNote(raw);
    saved = saved.map((c, i) => (i === index ? { ...c, note: value } : c));
    persistSaved();
    renderSaved();
    return saved[index];
  }

  function runEntries() {
    if (!searchActive()) return null;
    return filterSavedCases(saved, query).map((c) => ({
      name: String(c?.case_name ?? ""),
      text: String(c?.case_text ?? ""),
    }));
  }

  function setQuery(next, { announceChange = true } = {}) {
    query = String(next ?? "");
    editingIndex = -1;
    if (searchInput) searchInput.value = query;
    renderSaved();
    if (announceChange) announceList();
  }

  function showResult(result, errMsg) {
    openDialog();
    const line = errMsg || (result && result.summary) || importCasesLine(0, 0);
    summary.textContent = line;
    summary.className = `check-summary${errMsg ? " fail" : ""}`;
    if (note) {
      const noRows = !errMsg && result && result.cases.length === 0 && result.skipped.length === 0;
      note.textContent = noRows ? IMPORT_NO_ROWS : "";
      note.hidden = !noRows;
    }
    if (filled) {
      const text = errMsg ? "" : filledColumnsLine(result && result.filled);
      filled.textContent = text;
      filled.hidden = !text;
    }
    if (skippedWrap) skippedWrap.hidden = !!errMsg || !result || result.skipped.length === 0;
    if (skipped) {
      clearNode(skipped);
      const doc = skipped.ownerDocument || dialog.ownerDocument;
      if (!errMsg && result && doc && typeof doc.createElement === "function" && typeof skipped.appendChild === "function") {
        for (const item of result.skipped) {
          skipped.appendChild(makeItem(doc, "li", "import-skip", skipLine(item)));
        }
      }
    }
    renderSaved();
    if (typeof announce === "function") announce(line);
    if (typeof notify === "function") notify(line, !!errMsg || (!!result && result.skipped.length > 0));
  }

  async function runImport(text) {
    const my = ++seq;
    let result = null;
    try {
      result = await requestImport(text, existingCases(saved));
      if (!result || !Array.isArray(result.cases) || !Array.isArray(result.skipped)) {
        throw new Error("The app gave an unexpected answer.");
      }
    } catch (e) {
      if (my !== seq) return null;
      showResult(null, "Import failed: " + (e && e.message ? e.message : "unknown error"));
      return null;
    }
    if (my !== seq) return null;
    saved = mergeImportedCases(saved, result.cases);
    writeSavedCases(storage, saved);
    showResult(result, "");
    return { saved: saved.slice(), result };
  }

  if (searchInput) {
    const onSearch = () => setQuery(String(searchInput.value ?? ""), { announceChange: true });
    searchInput.addEventListener("input", onSearch);
    searchInput.addEventListener("search", onSearch);
  }
  if (clearButton) {
    clearButton.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      setQuery("", { announceChange: true });
    });
  }

  openButton.addEventListener("click", (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    try { fileInput.value = ""; } catch {}
    if (typeof fileInput.click === "function") fileInput.click();
  });

  fileInput.addEventListener("change", async () => {
    const files = fileInput.files || [];
    const file = files[0];
    if (!file) return;
    let text = "";
    try {
      text = await file.text();
    } catch {
      showResult(null, "Import failed: the file could not be read.");
      return;
    }
    try { fileInput.value = ""; } catch {}
    await runImport(text);
  });

  if (closeButton) closeButton.addEventListener("click", () => close());
  dialog.addEventListener("close", returnFocus);
  dialog.addEventListener("cancel", (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    close();
  });
  dialog.addEventListener("keydown", (e) => {
    if (e && e.key === "Escape") {
      if (typeof e.preventDefault === "function") e.preventDefault();
      close();
    }
  });
  dialog.addEventListener("click", (e) => {
    if (e && e.target === dialog) close();
  });

  renderSaved();
  return {
    open: openDialog, close, importText: runImport,
    saved: () => saved.slice(),
    query: () => query,
    filtered: () => filterSavedCases(saved, query).slice(),
    currentListLine,
    addSavedCase,
    editNote: editSavedNote,
    runEntries,
    setQuery,
    currentSummary: () => summary.textContent,
  };
}
