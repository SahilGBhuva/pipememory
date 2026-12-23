// Saved report file: one self-contained offline HTML file from a finished run.
// Local only, no dependency. The file is built by the local server and downloaded
// as one file; if the browser blocks the download, the same HTML shows in a
// labelled read-only box with the text selected.
export const REPORT_FILE_URL = "/api/report-file";
export const SAVE_REPORT_TEXT = "SAVE REPORT FILE";
export const REPORT_FILE_FALLBACK_LINE = "Copy the report from the box.";
export const REPORT_FILE_FALLBACK_LABEL = "Report file content";

function baseName(raw) {
  const text = String(raw ?? "").trim();
  if (!text) return "";
  const name = text.replace(/\\/g, "/").split("/").pop() || "";
  return name.replace(/\.(?:json|csv|txt|html?)$/i, "");
}

function safeSlug(raw) {
  const base = baseName(raw);
  let text = typeof base.normalize === "function" ? base.normalize("NFKD") : base;
  text = text.replace(/[\u0300-\u036f]/g, "");
  text = text.replace(/[^A-Za-z0-9]+/g, "-").replace(/-+/g, "-").replace(/^[-]+|[-]+$/g, "");
  if (text.length > 64) text = text.slice(0, 64).replace(/[-]+$/g, "");
  return text;
}

function safeDate(date) {
  const text = String(date ?? "").trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return text;
  try {
    const now = new Date().toISOString().slice(0, 10);
    return /^\d{4}-\d{2}-\d{2}$/.test(now) ? now : "report";
  } catch {
    return "report";
  }
}

// Safe file name: pipememory-report-<case name or date>.html.
export function reportFileName(caseName = "", date = "") {
  const part = safeSlug(caseName) || safeDate(date);
  return `pipememory-report-${part}.html`;
}

export function fallbackHtml() {
  return `<div class="report-file-fallback" id="report-file-fallback" hidden>` +
    `<p class="report-file-message" id="report-file-message">${REPORT_FILE_FALLBACK_LINE}</p>` +
    `<label for="report-file-box">${REPORT_FILE_FALLBACK_LABEL}</label>` +
    `<textarea class="report-file-box" id="report-file-box" readonly rows="6" spellcheck="false"></textarea>` +
    `</div>`;
}

export function wireReportFile({ root, getSource, requestFile, downloadFile, announce, notify, now } = {}) {
  if (!root || typeof root.addEventListener !== "function") return null;
  let seq = 0;
  let lastHtml = "";
  let lastName = "";
  const pick = (sel) => (typeof root.querySelector === "function" ? root.querySelector(sel) : null);

  function setHidden(el, hidden) {
    if (!el) return;
    el.hidden = hidden;
    if (typeof el.setAttribute === "function" && hidden) el.setAttribute("hidden", "");
    if (typeof el.removeAttribute === "function" && !hidden) el.removeAttribute("hidden");
  }

  function hideFallback() {
    setHidden(pick("#report-file-fallback"), true);
  }

  function showFallback(html) {
    const wrap = pick("#report-file-fallback");
    const box = pick("#report-file-box");
    const message = pick("#report-file-message");
    if (message) message.textContent = REPORT_FILE_FALLBACK_LINE;
    if (box) {
      box.value = html;
      if (typeof box.setAttribute === "function") box.setAttribute("readonly", "");
    }
    setHidden(wrap, false);
    if (box) {
      if (typeof box.focus === "function") box.focus();
      if (typeof box.select === "function") box.select();
      if (typeof box.setSelectionRange === "function") {
        try { box.setSelectionRange(0, String(box.value ?? html).length); } catch {}
      }
    }
  }

  async function save() {
    const my = ++seq;
    const src = typeof getSource === "function" ? getSource() : null;
    if (!src || !src.state) {
      const msg = "Run the analysis first: there is no report file to save yet.";
      if (typeof notify === "function") notify(msg, true);
      else if (typeof announce === "function") announce(msg);
      return false;
    }
    const button = pick("#btn-save-report-file");
    if (button) button.disabled = true;
    hideFallback();
    try {
      let html;
      try {
        const payload = {
          state: src.state,
          data_file: src.data_file || null,
          sample: !!src.sample,
          case_build: src.case_build || null,
          case_note: src.case_note || null,
        };
        if (src.limit_unit === "mg/L") payload.limit_unit = src.limit_unit;
        if (src.rows_read != null) payload.rows_read = src.rows_read;
        if (src.read_seconds != null) payload.read_seconds = src.read_seconds;
        if (src.rows_in_file != null) payload.rows_in_file = src.rows_in_file;
        if (src.truncated) payload.truncated = true;
        html = await requestFile(payload);
      } catch (err) {
        if (my === seq) {
          const detail = String(err && err.message ? err.message : "unknown error").trim().replace(/[.\s]+$/, "");
          const msg = `Report file could not be built: ${detail}. Try again.`;
          if (typeof notify === "function") notify(msg, true);
          else if (typeof announce === "function") announce(msg);
        }
        return false;
      }
      if (my !== seq) return false;
      const content = String(html ?? "").trim();
      if (!content) {
        const msg = "Report file could not be built: the app gave an unexpected answer. Try again.";
        if (typeof notify === "function") notify(msg, true);
        else if (typeof announce === "function") announce(msg);
        return false;
      }
      const dateVal = typeof now === "function" ? now() : new Date();
      const dateText = dateVal instanceof Date ? dateVal.toISOString().slice(0, 10) : String(dateVal ?? "");
      const name = reportFileName(src.caseName || src.data_file || "", dateText);
      let saved = false;
      try {
        const result = await Promise.resolve(
          typeof downloadFile === "function" ? downloadFile(content, name) : false
        );
        saved = result !== false;
      } catch {
        saved = false;
      }
      if (my !== seq) return false;
      lastHtml = content;
      lastName = name;
      if (!saved) {
        showFallback(content);
        if (typeof announce === "function") announce(REPORT_FILE_FALLBACK_LINE);
        return false;
      }
      hideFallback();
      if (typeof notify === "function") notify(`Report file saved: ${name}`);
      if (typeof announce === "function") announce(`Report file saved as ${name}.`);
      return true;
    } finally {
      if (button) button.disabled = false;
    }
  }

  root.addEventListener("click", (e) => {
    const target = e && e.target;
    const btn = target && typeof target.closest === "function" ? target.closest("#btn-save-report-file") : null;
    if (!btn) return;
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    save();
  });

  return {
    save,
    html: () => lastHtml,
    filename: () => lastName,
    fallbackVisible: () => {
      const wrap = pick("#report-file-fallback");
      return !!(wrap && wrap.hidden === false);
    },
  };
}
