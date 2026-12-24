// Import saved cases from the CSV that Export all cases writes. Local only, no dependency.
export const IMPORT_URL = "/api/cases/import";
export const SAVED_CASES_KEY = "pm-saved-cases";
export const SAVED_CASES_MAX = 500;
export const SAVED_NOTE_MAX = 120;
export const SAVED_SEARCH_EMPTY = "No case matches that.";
export const IMPORT_NO_ROWS = "The file has no data rows.";
export const DELETE_ACTION_TEXT = "DELETE";
export const DELETE_CONFIRM_LINE = "Delete this case?";
export const DELETE_YES_TEXT = "YES, DELETE";
export const DELETE_CANCEL_TEXT = "CANCEL";
export const DELETE_UNDO_TEXT = "UNDO";
export const CASE_DELETED_LINE = "Case deleted.";
export const CASE_DELETED_FAIL = "The case could not be deleted.";
export const CASE_RENAME_FAIL = "The case could not be renamed.";
export const CASE_NAME_MAX = 240;
export const CASE_RESTORED_ANNOUNCE = "Case restored.";
export const CASE_UNDO_MS = 10000;
export const CASE_FILE_SAVE_URL = "/api/case-file/save";
export const CASE_FILE_OPEN_URL = "/api/case-file/open";
export const CASE_FILE_SAVE_TEXT = "SAVE CASE FILE";
export const CASE_FILE_OPEN_TEXT = "OPEN CASE FILE";
export const CASE_FILE_NOT_CASE = "This is not a PipeMemory case file.";
export const CASE_FILE_SAVE_FAIL = "The case file could not be saved. Try again.";
export const CASE_FILE_OPEN_FAIL = "The case file could not be opened. Try again.";
export const CASE_FILE_ADD_FAIL = "The case could not be added to the saved list. Try again.";
export const SAVED_CASES_STORE_FAIL = "Browser storage failed. The case is still in memory and can be saved as a case file. Try again.";
export const CASE_FILE_NO_TEXT = "This saved case has no rows or settings.";
export const CASE_FILE_READ_FAIL = "The case file could not be read. Try again.";

export function caseFileSavedLine(filename) {
  return `Case file saved: ${filename}.`;
}

export function caseFileOpenedLine(caseName) {
  return `Case file opened: ${caseName}.`;
}

export function caseFileRenamedLine(caseName) {
  return `Case file opened as ${caseName}: a case with that name is already saved.`;
}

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
  closeButton, openButton, savedButton, fileInput, storage, announce, notify, requestImport,
  fileMessage, openCaseFileButton, caseFileInput, requestCaseFileSave, requestCaseFileOpen, saveFile,
}) {
  if (!dialog || !summary || !openButton || !fileInput) return null;
  let saved = readSavedCases(storage);
  let lastOpener = openButton;
  let seq = 0;
  let query = "";
  let editingIndex = -1;
  let pendingDeleteIndex = -1;
  let confirmNode = null;
  let deleteError = "";
  let undo = null;
  let undoTimer = null;
  let undoSeq = 0;
  let fileLine = "";
  let fileSeq = 0;
  const docRoot = savedList?.ownerDocument || dialog.ownerDocument || null;

  function removeNode(node) {
    if (!node) return;
    if (typeof node.remove === "function") { node.remove(); return; }
    if (node.parent && typeof node.parent.removeChild === "function") node.parent.removeChild(node);
  }

  function clearConfirmNode() {
    if (confirmNode) removeNode(confirmNode);
    confirmNode = null;
    pendingDeleteIndex = -1;
  }

  function eachNode(node, fn) {
    const kids = node && node.children ? Array.from(node.children) : [];
    for (const kid of kids) { fn(kid); eachNode(kid, fn); }
  }

  function findCardButton(index, cls) {
    if (!savedList) return null;
    const cards = Array.from(savedList.children || []);
    for (const card of cards) {
      const attr = typeof card.getAttribute === "function" ? card.getAttribute("data-case-index") : null;
      if (String(attr ?? "") !== String(index)) continue;
      let hit = null;
      eachNode(card, (node) => {
        if (!hit && String(node.className || "").split(/\s+/).includes(cls) && typeof node.focus === "function") hit = node;
      });
      if (hit) return hit;
    }
    return null;
  }

  function focusSavedList() {
    if (!savedList || typeof savedList.focus !== "function") return;
    if (typeof savedList.setAttribute === "function" && typeof savedList.getAttribute === "function"
      && savedList.getAttribute("tabindex") == null) savedList.setAttribute("tabindex", "-1");
    savedList.focus();
  }

  function focusCardDelete(index) {
    const btn = findCardButton(index, "import-case-delete");
    if (btn && typeof btn.focus === "function") btn.focus();
  }

  function cancelConfirm({ restoreFocus = false } = {}) {
    const index = pendingDeleteIndex;
    const hadConfirm = !!confirmNode;
    clearConfirmNode();
    if (restoreFocus && hadConfirm) focusCardDelete(index);
  }

  function clearUndoTimer() {
    if (undoTimer != null && typeof clearTimeout === "function") clearTimeout(undoTimer);
    undoTimer = null;
  }

  function startUndo(record, index) {
    clearUndoTimer();
    undoSeq += 1;
    const mine = undoSeq;
    undo = { record, index };
    if (typeof setTimeout === "function") {
      undoTimer = setTimeout(() => {
        if (mine !== undoSeq) return;
        undo = null;
        undoTimer = null;
        renderSaved();
      }, CASE_UNDO_MS);
      if (undoTimer && typeof undoTimer.unref === "function") undoTimer.unref();
    }
  }

  function requestDelete(index) {
    if (!Number.isInteger(index) || index < 0 || index >= saved.length) return false;
    if (pendingDeleteIndex === index && confirmNode) return false;
    deleteError = "";
    pendingDeleteIndex = index;
    renderSaved();
    if (typeof announce === "function") announce(DELETE_CONFIRM_LINE);
    return true;
  }

  function confirmDelete() {
    const index = pendingDeleteIndex;
    if (!Number.isInteger(index) || index < 0 || index >= saved.length) return false;
    const record = saved[index];
    const next = saved.slice();
    next.splice(index, 1);
    if (!writeSavedCases(storage, next)) {
      clearConfirmNode();
      deleteError = CASE_DELETED_FAIL;
      renderSaved();
      focusSavedList();
      if (typeof announce === "function") announce(deleteError);
      if (typeof notify === "function") notify(deleteError, true);
      return false;
    }
    saved = next;
    clearConfirmNode();
    deleteError = "";
    if (editingIndex === index) editingIndex = -1;
    else if (editingIndex > index) editingIndex -= 1;
    startUndo(record, index);
    renderSaved();
    focusSavedList();
    if (typeof announce === "function") announce(CASE_DELETED_LINE);
    return true;
  }

  function undoDelete() {
    if (!undo) return false;
    const { record, index } = undo;
    const next = saved.slice();
    const at = Math.max(0, Math.min(Number.isInteger(index) ? index : next.length, next.length));
    next.splice(at, 0, record);
    if (!writeSavedCases(storage, next)) {
      deleteError = "The case could not be restored. Try again.";
      renderSaved();
      if (typeof announce === "function") announce(deleteError);
      if (typeof notify === "function") notify(deleteError, true);
      return false;
    }
    saved = next;
    undo = null;
    undoSeq += 1;
    clearUndoTimer();
    deleteError = "";
    if (editingIndex >= 0 && at <= editingIndex) editingIndex += 1;
    clearConfirmNode();
    renderSaved();
    focusSavedList();
    if (typeof announce === "function") announce(CASE_RESTORED_ANNOUNCE);
    return true;
  }

  function dialogOpen() {
    if (typeof dialog.open === "boolean") return dialog.open;
    return typeof dialog.hasAttribute === "function" && dialog.hasAttribute("open");
  }

  function returnFocus() {
    if (lastOpener && typeof lastOpener.focus === "function") lastOpener.focus();
  }

  function openDialog(opener = openButton) {
    lastOpener = opener || openButton;
    if (!dialogOpen()) {
      if (typeof dialog.showModal === "function") dialog.showModal();
      else if (typeof dialog.setAttribute === "function") dialog.setAttribute("open", "");
    }
    if (typeof dialog.focus === "function") dialog.focus();
  }

  function close() {
    seq++;
    fileSeq++;
    editingIndex = -1;
    if (confirmNode) removeNode(confirmNode);
    pendingDeleteIndex = -1;
    confirmNode = null;
    deleteError = "";
    hideFileMessage();
    renderSaved();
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
    return writeSavedCases(storage, saved);
  }

  function hideFileMessage() {
    fileLine = "";
    if (!fileMessage) return;
    fileMessage.textContent = "";
    fileMessage.hidden = true;
    if (fileMessage.classList && typeof fileMessage.classList.remove === "function") {
      fileMessage.classList.remove("case-file-err");
    }
  }

  function showFileMessage(rawLine, isError = false) {
    const line = String(rawLine ?? "").replace(/[\r\n]+/g, " ").trim();
    if (!line) return;
    fileLine = line;
    if (fileMessage) {
      fileMessage.textContent = line;
      fileMessage.hidden = false;
      if (fileMessage.classList && typeof fileMessage.classList.toggle === "function") {
        fileMessage.classList.toggle("case-file-err", !!isError);
      }
    }
    if (typeof announce === "function") announce(line);
    if (typeof notify === "function") notify(line, !!isError);
  }

  function errorLine(err, fallback) {
    const raw = err && err.message != null ? String(err.message) : "";
    const one = raw.replace(/[\r\n]+/g, " ").trim();
    return one || fallback;
  }

  function existingCaseNames() {
    return saved.map((c) => String(c?.case_name ?? "").trim()).filter(Boolean);
  }

  function focusSavedNote(index) {
    let target = null;
    if (savedList && typeof savedList.querySelector === "function") {
      target = savedList.querySelector(`.import-case[data-case-index="${index}"] .import-case-note`)
        || savedList.querySelector(`.import-case[data-case-index="${index}"] .import-case-edit`);
    }
    if (!target) target = savedList;
    if (target && typeof target.focus === "function") target.focus();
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
      const stored = persistSaved();
      editingIndex = -1;
      renderSaved();
      focusSavedNote(origIndex);
      if (!stored) showFileMessage(SAVED_CASES_STORE_FAIL, true);
      else announceList();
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
    if (emptyNote) emptyNote.hidden = saved.length > 0 || searching || !!undo || !!deleteError;
    if (searchCount) searchCount.textContent = savedCasesCountLine(shown.length, saved.length);
    if (noMatch) {
      noMatch.textContent = SAVED_SEARCH_EMPTY;
      noMatch.hidden = !(searching && shown.length === 0);
    }
    if (!savedList) return;
    clearNode(savedList);
    confirmNode = null;
    const doc = savedList.ownerDocument || dialog.ownerDocument;
    if (!doc || typeof doc.createElement !== "function" || typeof savedList.appendChild !== "function") return;
    if (undo) {
      const line = doc.createElement("li");
      line.className = "case-delete-line case-delete-undo-line";
      line.appendChild(makeItem(doc, "span", "case-delete-msg", CASE_DELETED_LINE));
      const undoBtn = doc.createElement("button");
      undoBtn.type = "button";
      undoBtn.className = "btn case-delete-undo";
      undoBtn.textContent = DELETE_UNDO_TEXT;
      setAttr(undoBtn, "aria-label", DELETE_UNDO_TEXT);
      undoBtn.addEventListener("click", (e) => {
        if (e && typeof e.preventDefault === "function") e.preventDefault();
        if (e && typeof e.stopPropagation === "function") e.stopPropagation();
        undoDelete();
      });
      line.appendChild(undoBtn);
      savedList.appendChild(line);
    }
    if (deleteError) {
      const errLine = doc.createElement("li");
      errLine.className = "case-delete-line case-delete-error";
      errLine.textContent = deleteError;
      savedList.appendChild(errLine);
    }
    for (const c of shown) {
      const origIndex = saved.indexOf(c);
      const li = doc.createElement("li");
      li.className = "import-case";
      setAttr(li, "data-case-index", String(origIndex));
      const lines = savedCaseLines(c);
      li.appendChild(makeItem(doc, "strong", "import-case-name", lines[0]));
      const caseNote = savedCaseNote(c);
      if (caseNote) {
        const noteEl = makeItem(doc, "span", "import-case-note", caseNote);
        setAttr(noteEl, "tabindex", "-1");
        li.appendChild(noteEl);
      }
      for (let i = 1; i < lines.length; i++) {
        li.appendChild(makeItem(doc, "span", "import-case-line", lines[i]));
      }
      if (origIndex === editingIndex) {
        const editor = renderEditor(doc, c, origIndex);
        li.appendChild(editor.form);
      }
      const actions = doc.createElement("div");
      actions.className = "import-case-actions";
      const saveFileBtn = doc.createElement("button");
      saveFileBtn.type = "button";
      saveFileBtn.className = "btn import-case-savefile";
      saveFileBtn.textContent = CASE_FILE_SAVE_TEXT;
      setAttr(saveFileBtn, "aria-label", CASE_FILE_SAVE_TEXT);
      saveFileBtn.addEventListener("click", (e) => {
        if (e && typeof e.preventDefault === "function") e.preventDefault();
        if (e && typeof e.stopPropagation === "function") e.stopPropagation();
        saveCaseFileAt(origIndex);
      });
      actions.appendChild(saveFileBtn);
      if (origIndex !== editingIndex) {
        const editBtn = doc.createElement("button");
        editBtn.type = "button";
        editBtn.className = "btn import-case-edit";
        editBtn.textContent = "EDIT NOTE";
        setAttr(editBtn, "aria-label", "EDIT NOTE");
        editBtn.addEventListener("click", (e) => {
          if (e && typeof e.preventDefault === "function") e.preventDefault();
          if (e && typeof e.stopPropagation === "function") e.stopPropagation();
          editingIndex = origIndex;
          pendingDeleteIndex = -1;
          deleteError = "";
          renderSaved();
          if (savedList.querySelector) {
            const input = savedList.querySelector("#case-note-edit-input");
            if (input && typeof input.focus === "function") input.focus();
          }
        });
        actions.appendChild(editBtn);
      }
      const delBtn = doc.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn import-case-delete";
      delBtn.textContent = DELETE_ACTION_TEXT;
      const caseName = String(c?.case_name ?? "").trim() || "Unnamed case";
      setAttr(delBtn, "aria-label", `Delete case ${caseName}`);
      delBtn.addEventListener("click", (e) => {
        if (e && typeof e.preventDefault === "function") e.preventDefault();
        if (e && typeof e.stopPropagation === "function") e.stopPropagation();
        requestDelete(origIndex);
      });
      actions.appendChild(delBtn);
      li.appendChild(actions);
      if (origIndex === pendingDeleteIndex) {
        const row = doc.createElement("div");
        row.className = "case-delete-confirm";
        setAttr(row, "role", "group");
        setAttr(row, "aria-labelledby", "case-delete-question");
        setAttr(row, "tabindex", "-1");
        const q = makeItem(doc, "span", "case-delete-question", DELETE_CONFIRM_LINE);
        setAttr(q, "id", "case-delete-question");
        const yes = doc.createElement("button");
        yes.type = "button";
        yes.className = "btn primary import-case-delete-yes";
        yes.textContent = DELETE_YES_TEXT;
        setAttr(yes, "aria-label", DELETE_YES_TEXT);
        yes.addEventListener("click", (e) => {
          if (e && typeof e.preventDefault === "function") e.preventDefault();
          if (e && typeof e.stopPropagation === "function") e.stopPropagation();
          confirmDelete();
        });
        const no = doc.createElement("button");
        no.type = "button";
        no.className = "btn import-case-delete-cancel";
        no.textContent = DELETE_CANCEL_TEXT;
        setAttr(no, "aria-label", DELETE_CANCEL_TEXT);
        no.addEventListener("click", (e) => {
          if (e && typeof e.preventDefault === "function") e.preventDefault();
          if (e && typeof e.stopPropagation === "function") e.stopPropagation();
          cancelConfirm({ restoreFocus: true });
        });
        row.appendChild(q);
        row.appendChild(yes);
        row.appendChild(no);
        li.appendChild(row);
        confirmNode = row;
      }
      savedList.appendChild(li);
    }
    if (pendingDeleteIndex >= 0 && confirmNode && typeof confirmNode.focus === "function") confirmNode.focus();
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
    const stored = persistSaved();
    pendingDeleteIndex = -1;
    confirmNode = null;
    deleteError = "";
    renderSaved();
    if (!stored) {
      showFileMessage(SAVED_CASES_STORE_FAIL, true);
      return false;
    }
    return clean;
  }

  function editSavedNote(index, raw) {
    if (!Number.isInteger(index) || index < 0 || index >= saved.length) return null;
    const value = cleanSavedNote(raw);
    saved = saved.map((c, i) => (i === index ? { ...c, note: value } : c));
    const stored = persistSaved();
    pendingDeleteIndex = -1;
    confirmNode = null;
    deleteError = "";
    renderSaved();
    if (dialogOpen()) focusSavedNote(index);
    if (!stored) {
      showFileMessage(SAVED_CASES_STORE_FAIL, true);
      return false;
    }
    return saved[index];
  }

  function renameSavedCase(index, raw) {
    if (!Number.isInteger(index) || index < 0 || index >= saved.length) {
      return { ok: false, error: CASE_RENAME_FAIL };
    }
    const name = String(raw ?? "").replace(/[\x00-\x1f]/g, "").trim();
    if (!name) return { ok: false, error: "A case needs a name." };
    if (name.length > CASE_NAME_MAX) {
      return { ok: false, error: `A case name can have at most ${CASE_NAME_MAX} characters.` };
    }
    const used = saved.some((c, i) => i !== index
      && String(c?.case_name ?? "").replace(/[\x00-\x1f]/g, "").trim() === name);
    if (used) return { ok: false, error: "That name is already used." };
    const record = saved[index];
    const oldName = String(record?.case_name ?? "");
    const next = saved.slice();
    next[index] = { ...record, case_name: name };
    if (!writeSavedCases(storage, next)) {
      return { ok: false, error: CASE_RENAME_FAIL };
    }
    saved = next;
    pendingDeleteIndex = -1;
    confirmNode = null;
    deleteError = "";
    renderSaved();
    return { ok: true, record: saved[index], old_name: oldName };
  }

  async function saveCaseFileAt(index) {
    if (!Number.isInteger(index) || index < 0 || index >= saved.length) return null;
    const rec = saved[index];
    const text = typeof rec?.case_text === "string" ? rec.case_text : "";
    if (!text.trim()) {
      showFileMessage(CASE_FILE_NO_TEXT, true);
      return null;
    }
    if (typeof requestCaseFileSave !== "function") {
      showFileMessage(CASE_FILE_SAVE_FAIL, true);
      return null;
    }
    const my = ++fileSeq;
    let result = null;
    try {
      result = await requestCaseFileSave({
        case_name: String(rec.case_name ?? "").trim(),
        note: savedCaseNote(rec),
        saved_at: String(rec.saved_at ?? "").trim(),
        text,
      });
      if (!result || typeof result.text !== "string" || typeof result.filename !== "string") {
        throw new Error(CASE_FILE_SAVE_FAIL);
      }
    } catch (e) {
      if (my !== fileSeq) return null;
      showFileMessage(errorLine(e, CASE_FILE_SAVE_FAIL), true);
      return null;
    }
    if (my !== fileSeq) return null;
    if (typeof saveFile === "function") saveFile(result.text, result.filename);
    const line = String(result.line ?? "").trim() || caseFileSavedLine(result.filename);
    showFileMessage(line, false);
    return result;
  }

  async function openCaseFileText(rawText, fileName = "") {
    if (typeof requestCaseFileOpen !== "function") {
      showFileMessage(CASE_FILE_OPEN_FAIL, true);
      return null;
    }
    const my = ++fileSeq;
    let result = null;
    try {
      result = await requestCaseFileOpen({
        text: String(rawText ?? ""),
        file_name: String(fileName ?? ""),
        existing_names: existingCaseNames(),
      });
      const rec = result && result.record;
      if (!rec || typeof rec !== "object" || Array.isArray(rec)
        || typeof rec.case_text !== "string" || !rec.case_text.trim()) {
        throw new Error(CASE_FILE_OPEN_FAIL);
      }
    } catch (e) {
      if (my !== fileSeq) return null;
      showFileMessage(errorLine(e, CASE_FILE_OPEN_FAIL), true);
      return null;
    }
    if (my !== fileSeq) return null;
    const rec = result.record;
    const clean = {
      ...rec,
      case_name: String(rec.case_name ?? result.case_name ?? "").trim(),
      saved_at: String(rec.saved_at ?? "").trim(),
      note: cleanSavedNote(rec.note),
      case_text: rec.case_text,
    };
    if (!clean.case_name) {
      showFileMessage(CASE_FILE_OPEN_FAIL, true);
      return null;
    }
    const next = saved.concat(clean).slice(-SAVED_CASES_MAX);
    if (!writeSavedCases(storage, next)) {
      showFileMessage(CASE_FILE_ADD_FAIL, true);
      return null;
    }
    saved = next;
    pendingDeleteIndex = -1;
    confirmNode = null;
    deleteError = "";
    editingIndex = -1;
    query = "";
    if (searchInput) searchInput.value = "";
    renderSaved();
    const line = String(result.line ?? "").trim()
      || (result.renamed ? caseFileRenamedLine(clean.case_name) : caseFileOpenedLine(clean.case_name));
    showFileMessage(line, false);
    return { record: clean, renamed: !!result.renamed, line };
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
    pendingDeleteIndex = -1;
    confirmNode = null;
    deleteError = "";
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
      const detail = String(e && e.message ? e.message : "unknown error").trim().replace(/[.\s]+$/, "");
      showResult(null, `Import failed: ${detail}. Try again.`);
      return null;
    }
    if (my !== seq) return null;
    saved = mergeImportedCases(saved, result.cases);
    const stored = persistSaved();
    if (!stored) {
      showResult(result, SAVED_CASES_STORE_FAIL);
      return { saved: saved.slice(), result };
    }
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

  if (savedButton) {
    savedButton.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      openDialog(savedButton);
    });
  }

  fileInput.addEventListener("change", async () => {
    const files = fileInput.files || [];
    const file = files[0];
    if (!file) return;
    let text = "";
    try {
      text = await file.text();
    } catch {
      showResult(null, "Import failed: the file could not be read. Try again.");
      return;
    }
    try { fileInput.value = ""; } catch {}
    await runImport(text);
  });

  if (openCaseFileButton && caseFileInput) {
    openCaseFileButton.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      try { caseFileInput.value = ""; } catch {}
      if (typeof caseFileInput.click === "function") caseFileInput.click();
    });
    caseFileInput.addEventListener("change", async () => {
      const files = caseFileInput.files || [];
      const file = files[0];
      if (!file) return;
      let text = "";
      try {
        text = await file.text();
      } catch {
        showFileMessage(CASE_FILE_READ_FAIL, true);
        return;
      }
      try { caseFileInput.value = ""; } catch {}
      await openCaseFileText(text, String(file.name ?? ""));
    });
  }
  if (closeButton) closeButton.addEventListener("click", () => close());
  dialog.addEventListener("close", returnFocus);
  dialog.addEventListener("cancel", (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    if (pendingDeleteIndex >= 0) { cancelConfirm({ restoreFocus: true }); return; }
    close();
  });
  dialog.addEventListener("keydown", (e) => {
    if (e && e.key === "Escape") {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      if (pendingDeleteIndex >= 0) { cancelConfirm({ restoreFocus: true }); return; }
      close();
    }
  });
  dialog.addEventListener("click", (e) => {
    if (pendingDeleteIndex >= 0 && confirmNode) {
      const target = e && e.target;
      const inside = target && typeof confirmNode.contains === "function"
        && (target === confirmNode || confirmNode.contains(target));
      if (!inside) cancelConfirm({ restoreFocus: false });
    }
    if (e && e.target === dialog) close();
  });
  if (savedList && typeof savedList.addEventListener === "function") {
    savedList.addEventListener("focusout", (e) => {
      if (pendingDeleteIndex < 0 || !confirmNode) return;
      const row = confirmNode;
      const next = e && e.relatedTarget;
      if (next && typeof row.contains === "function" && (next === row || row.contains(next))) return;
      if (typeof setTimeout !== "function") { cancelConfirm({ restoreFocus: false }); return; }
      setTimeout(() => {
        if (pendingDeleteIndex < 0 || confirmNode !== row) return;
        const active = docRoot && docRoot.activeElement;
        if (active && typeof row.contains === "function" && (active === row || row.contains(active))) return;
        cancelConfirm({ restoreFocus: false });
      }, 0);
    });
  }

  renderSaved();
  return {
    open: openDialog, close, importText: runImport,
    saved: () => saved.slice(),
    query: () => query,
    filtered: () => filterSavedCases(saved, query).slice(),
    currentListLine,
    addSavedCase,
    editNote: editSavedNote,
    renameCase: renameSavedCase,
    saveCaseFileAt,
    openCaseFileText,
    fileMessage: () => fileLine,
    runEntries,
    setQuery,
    requestDelete,
    confirmDelete,
    cancelDelete: () => cancelConfirm({ restoreFocus: true }),
    undoDelete,
    undoAvailable: () => !!undo,
    deleteError: () => deleteError,
    currentSummary: () => summary.textContent,
  };
}
