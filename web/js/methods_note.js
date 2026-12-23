// Methods note: one plain paragraph from a finished case, with a copy button.
// Local only, no dependency. The read-only box is a fallback when copy is not allowed.
export const METHODS_NOTE_URL = "/api/methods-note";
export const METHODS_NOTE_TITLE = "Methods note";
export const COPY_TEXT = "Copy note";
export const COPIED_TEXT = "COPIED";
export const COPY_FALLBACK_LABEL = "Methods note text";
export const COPIED_MS = 1600;

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function headHtml(extra = "") {
  return `<div class="methods-note-head"><h3 id="methods-note-h">${esc(METHODS_NOTE_TITLE)}</h3>${extra}</div>`;
}

// Full section HTML for the error and finished states. The browser parses this
// into the stable host in chapter 3. The finished section has one plain
// paragraph, one Tab-reachable copy button and a hidden, labelled read-only box.
export function sectionHtml({ text = "", error = "" } = {}) {
  const open = `<section class="methods-note" id="methods-note" aria-labelledby="methods-note-h">`;
  if (error) {
    return `${open}${headHtml()}<p class="small methods-note-status" id="methods-note-status" role="alert" aria-label="Methods note error">${esc(error)}</p></section>`;
  }
  const body = String(text ?? "").trim();
  return `${open}${headHtml(`<button class="btn" id="methods-note-copy" type="button">${esc(COPY_TEXT)}</button>`)}` +
    `<p class="methods-note-text" id="methods-note-text">${esc(body)}</p>` +
    `<div class="methods-note-fallback" id="methods-note-fallback" hidden>` +
    `<label for="methods-note-box">${esc(COPY_FALLBACK_LABEL)}</label>` +
    `<textarea class="methods-note-box" id="methods-note-box" readonly rows="4" spellcheck="false">${esc(body)}</textarea>` +
    `</div></section>`;
}

// Inline controller: build the note once for each finished case, announce it once,
// copy the paragraph as plain text, show COPIED for a moment, and fall back to the
// selected read-only box when copy is not allowed.
export function wireMethodsNote({ host, announce, notify, requestNote, copyText, getSource,
                                  setTimeoutFn, clearTimeoutFn } = {}) {
  if (!host || typeof host.addEventListener !== "function") return null;
  const later = typeof setTimeoutFn === "function" ? setTimeoutFn : setTimeout;
  const clearLater = typeof clearTimeoutFn === "function" ? clearTimeoutFn : clearTimeout;
  let token = 0;
  let currentKey = "";
  let pendingKey = "";
  let errorKey = "";
  let pendingPromise = null;
  let lastText = "";
  let lastAnnounced = "";
  let copiedTimer = null;
  const cache = new Map();

  const pick = (sel) => (typeof host.querySelector === "function" ? host.querySelector(sel) : null);

  function stopCopied() {
    if (copiedTimer != null) { clearLater(copiedTimer); copiedTimer = null; }
  }

  function setButtonText(text) {
    const btn = pick("#methods-note-copy");
    if (btn) btn.textContent = text;
  }

  function clear() {
    token++;
    stopCopied();
    currentKey = "";
    pendingKey = "";
    errorKey = "";
    pendingPromise = null;
    lastText = "";
    lastAnnounced = "";
    host.innerHTML = "";
  }

  function showFallback() {
    const wrap = pick("#methods-note-fallback");
    const box = pick("#methods-note-box");
    if (box) box.value = lastText;
    if (wrap) wrap.hidden = false;
    if (box && typeof box.focus === "function") box.focus();
    if (box && typeof box.select === "function") box.select();
    if (box && typeof box.setSelectionRange === "function") {
      try { box.setSelectionRange(0, String(box.value ?? lastText).length); } catch {}
    }
  }

  function refresh() {
    const src = typeof getSource === "function" ? getSource() : null;
    if (!src || !src.state) {
      if (currentKey || host.innerHTML) clear();
      return null;
    }
    let key = typeof src.key === "string" && src.key ? src.key : "";
    if (!key) {
      try {
        key = JSON.stringify({ state: src.state, data_file: src.data_file || null, sample: !!src.sample,
          rows_read: src.rows_read ?? null, read_seconds: src.read_seconds ?? null,
          rows_in_file: src.rows_in_file ?? null, truncated: !!src.truncated,
          limit_unit: src.limit_unit || null });
      }
      catch { key = ""; }
    }
    if (!key) { clear(); return null; }
    if (key === currentKey) {
      if (lastText) return lastText;
      if (pendingKey === key) return pendingPromise;
      if (errorKey === key) return null;
    }
    token++;
    stopCopied();
    const my = token;
    currentKey = key;
    pendingKey = "";
    errorKey = "";
    pendingPromise = null;
    lastText = "";
    lastAnnounced = "";
    if (cache.has(key)) {
      lastText = cache.get(key);
      host.innerHTML = sectionHtml({ text: lastText });
      return lastText;
    }
    pendingKey = key;
    pendingPromise = Promise.resolve()
      .then(() => {
        const payload = { state: src.state, data_file: src.data_file || null, sample: !!src.sample,
          note: typeof src.note === "string" ? src.note : null, limit_unit: src.limit_unit || null };
        if (src.rows_read != null) payload.rows_read = src.rows_read;
        if (src.read_seconds != null) payload.read_seconds = src.read_seconds;
        if (src.rows_in_file != null) payload.rows_in_file = src.rows_in_file;
        if (src.truncated) payload.truncated = true;
        return requestNote(payload);
      })
      .then((res) => {
        if (my !== token || key !== currentKey) return null;
        const text = typeof res === "string" ? res : String(res?.text ?? "").trim();
        if (!text) throw new Error("The app gave an unexpected answer.");
        pendingKey = "";
        pendingPromise = null;
        cache.set(key, text);
        lastText = text;
        host.innerHTML = sectionHtml({ text });
        if (src.quiet !== true && lastAnnounced !== key) {
          lastAnnounced = key;
          if (typeof announce === "function") announce(`${METHODS_NOTE_TITLE} ready.`);
        }
        return text;
      })
      .catch((err) => {
        if (my !== token || key !== currentKey) return null;
        pendingKey = "";
        pendingPromise = null;
        errorKey = key;
        const detail = String(err && err.message ? err.message : "unknown error").trim().replace(/[.\s]+$/, "");
        const msg = `Methods note could not be built: ${detail}. Try again.`;
        host.innerHTML = sectionHtml({ error: msg });
        if (typeof announce === "function") announce(msg);
        return null;
      });
    return pendingPromise;
  }

  host.addEventListener("click", (e) => {
    const target = e && e.target;
    const btn = target && typeof target.closest === "function" ? target.closest("#methods-note-copy") : null;
    if (!btn || !lastText) return;
    stopCopied();
    const text = lastText;
    Promise.resolve()
      .then(() => (typeof copyText === "function" ? copyText(text) : Promise.reject(new Error("Copy is not available."))))
      .then(() => {
        if (text !== lastText || !pick("#methods-note-copy")) return;
        setButtonText(COPIED_TEXT);
        const wrap = pick("#methods-note-fallback");
        if (wrap) wrap.hidden = true;
        copiedTimer = later(() => {
          copiedTimer = null;
          if (text === lastText) setButtonText(COPY_TEXT);
        }, COPIED_MS);
      })
      .catch(() => {
        if (text !== lastText) return;
        setButtonText(COPY_TEXT);
        showFallback();
        if (typeof notify === "function") {
          notify("Copy is not allowed here. The note text is selected below: copy it by hand.", true);
        }
      });
  });

  return {
    refresh,
    clear,
    text: () => lastText,
    html: () => host.innerHTML,
  };
}
