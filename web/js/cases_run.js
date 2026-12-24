// Run all saved cases: choose saved .json case files, rerun each with the normal
// calculation, and show one table row per case. Local only, no dependency.
export const RUN_ALL_URL = "/api/cases/run-all";
export const RUN_ALL_LIMIT = 20;
export const RUN_ALL_CSV_NAME = "pipememory_run_all_cases.csv";
export const RUN_ALL_KEYS = ["case_name", "day_forecast_range", "test_plan_count", "sample_wait_hours", "result"];

export function pickRunCases(files, limit = RUN_ALL_LIMIT) {
  const list = Array.from(files || []);
  const cap = Number.isInteger(limit) && limit > 0 ? limit : RUN_ALL_LIMIT;
  return { batch: list.slice(0, cap), total: list.length };
}

export function runningLine(count) {
  const n = Number(count) || 0;
  return `Running ${n} case${n === 1 ? "" : "s"}...`;
}

// Run all saved cases panel: pick files, run the first 20 through the normal calculation,
// show the summary and table, download the same rows as CSV, and announce the end once.
export function wireRunAllCases({
  dialog, summary, tbody, openButton, closeButton, fileInput, downloadButton,
  getFilteredCases, announce, notify, requestRun, saveCsv,
}) {
  if (!dialog || !summary || !tbody || !openButton || !fileInput) return null;
  let seq = 0;
  let lastCsv = "";
  let lastRows = [];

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
    if (typeof dialog.close === "function") {
      if (dialogOpen()) dialog.close();
    } else if (typeof dialog.removeAttribute === "function") {
      dialog.removeAttribute("open");
    }
    returnFocus();
  }

  function setDownloadEnabled(on) {
    if (downloadButton) downloadButton.disabled = !on;
  }

  function clearRows() {
    if (typeof tbody.replaceChildren === "function") tbody.replaceChildren();
    else tbody.textContent = "";
  }

  function renderRows(rows) {
    clearRows();
    const doc = tbody.ownerDocument || dialog.ownerDocument;
    if (!doc || typeof doc.createElement !== "function" || typeof tbody.appendChild !== "function") return;
    for (const row of rows) {
      const tr = doc.createElement("tr");
      const ok = String(row?.result ?? "") === "PASS";
      tr.className = `run-row ${ok ? "pass" : "skip"}`;
      for (const key of RUN_ALL_KEYS) {
        const td = doc.createElement("td");
        td.textContent = String(row?.[key] ?? "");
        if (key === "result") td.className = `run-result ${ok ? "pass" : "skip"}`;
        else if (key === "case_name") td.className = "run-case-name";
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  function showRun(result, errMsg) {
    openDialog();
    if (errMsg) {
      lastCsv = "";
      lastRows = [];
      clearRows();
      setDownloadEnabled(false);
      summary.textContent = errMsg;
      summary.className = "check-summary fail";
      if (typeof announce === "function") announce(errMsg);
      if (typeof notify === "function") notify(errMsg, true);
      return null;
    }
    lastCsv = typeof result.csv === "string" ? result.csv : "";
    lastRows = result.rows.map((row) => ({ ...row }));
    renderRows(lastRows);
    const line = String(result.summary ?? "").trim() || "Run finished.";
    summary.textContent = line;
    summary.className = `check-summary ${Number(result.skipped) > 0 ? "fail" : "pass"}`;
    setDownloadEnabled(lastRows.length > 0 && !!lastCsv);
    if (typeof announce === "function") announce(line);
    if (typeof notify === "function") notify(line, Number(result.skipped) > 0);
    return result;
  }

  async function executeRun(my, entries, total, filtered) {
    clearRows();
    lastCsv = "";
    lastRows = [];
    setDownloadEnabled(false);
    openDialog();
    summary.textContent = runningLine(entries.length);
    summary.className = "check-summary";
    let result = null;
    try {
      result = await requestRun(entries, total, filtered);
      if (!result || !Array.isArray(result.rows)) throw new Error("The app gave an unexpected answer.");
    } catch (e) {
      if (my !== seq) return null;
      const detail = String(e && e.message ? e.message : "unknown error").trim().replace(/[.\s]+$/, "");
      return showRun(null, `Run failed: ${detail}. Try again.`);
    }
    if (my !== seq) return null;
    return showRun(result, "");
  }

  async function runFiles(fileList) {
    const my = ++seq;
    const { batch, total } = pickRunCases(fileList);
    if (!batch.length) return null;
    clearRows();
    lastCsv = "";
    lastRows = [];
    setDownloadEnabled(false);
    openDialog();
    summary.textContent = runningLine(batch.length);
    summary.className = "check-summary";
    const entries = [];
    for (const file of batch) {
      let text = "";
      try { text = typeof file?.text === "function" ? await file.text() : ""; } catch { text = ""; }
      entries.push({ name: String(file?.name ?? ""), text });
    }
    return executeRun(my, entries, total, false);
  }

  async function runFiltered(entries) {
    const my = ++seq;
    const list = (Array.isArray(entries) ? entries : []).map((c) => ({
      name: String(c?.name ?? ""), text: String(c?.text ?? ""),
    }));
    if (!list.length) {
      clearRows();
      lastCsv = "";
      lastRows = [];
      setDownloadEnabled(false);
      openDialog();
      const line = "No case matches that.";
      summary.textContent = line;
      summary.className = "check-summary";
      if (typeof announce === "function") announce(line);
      return null;
    }
    return executeRun(my, list.slice(0, RUN_ALL_LIMIT), list.length, true);
  }

  openButton.addEventListener("click", async (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    let filtered = null;
    try {
      filtered = typeof getFilteredCases === "function" ? getFilteredCases() : null;
    } catch { filtered = null; }
    if (filtered !== null && filtered !== undefined) {
      await runFiltered(filtered);
      return;
    }
    try { fileInput.value = ""; } catch {}
    if (typeof fileInput.click === "function") fileInput.click();
  });

  fileInput.addEventListener("change", async () => {
    const files = Array.from(fileInput.files || []);
    try { fileInput.value = ""; } catch {}
    await runFiles(files);
  });

  if (closeButton) closeButton.addEventListener("click", () => close());
  if (downloadButton) {
    downloadButton.addEventListener("click", () => {
      if (!lastCsv) return;
      if (typeof saveCsv === "function") saveCsv(lastCsv);
      if (typeof notify === "function") notify("Table downloaded: " + RUN_ALL_CSV_NAME, false);
    });
  }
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

  setDownloadEnabled(false);
  return {
    open: openDialog, close, runFiles, runFiltered,
    rows: () => lastRows.map((row) => ({ ...row })),
    csv: () => lastCsv,
    currentSummary: () => summary.textContent,
  };
}
