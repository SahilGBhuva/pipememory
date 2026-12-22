// Sample wait check: rerun one finished Field or Custom case at longer sample waits.
// Local only, no dependency. The table and its CSV use the same values.
export const WAIT_CHECK_URL = "/api/sample-wait-check";
export const WAIT_CHECK_CSV_NAME = "pipememory_sample_wait_check.csv";
export const WAIT_CHECK_TITLE = "Sample wait check";
export const WAIT_CHECK_COLUMNS = ["Sample wait (hours)", "Day forecast range", "Change from own wait (low / high)"];
export const WAIT_CHECK_KEYS = ["wait_hours", "day_forecast_range", "change"];
export const WAIT_CHECK_NOTE = "Reruns this case with the case's own wait, then +24, +72 and +168 hours, and the 2000-hour cap. Every wait stops at 2000 hours.";
export const WAIT_CHECK_CAPTION = "Sample wait check: one row per wait. The marked row is this case's own wait.";
export const WAIT_CHECK_HELP = "The change column shows how far the low and high ends of the day forecast range move from the case's own wait, in µg/L. A shift under 0.05 µg/L at both ends makes no real difference to these numbers.";
export const WAIT_RUN_WORKING_DELAY_MS = 1000;
export const WAIT_RUN_TICK_MS = 200;
export const WAIT_RUN_CANCELLED_LINE = "Run cancelled.";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const waitWorkingLine = (seconds) => `Working. ${Math.max(1, Math.floor(Number(seconds) || 1))} s.`;

function headHtml() {
  return `<h3 id="sample-wait-check-h">${esc(WAIT_CHECK_TITLE)}</h3>`;
}

function noteHtml() {
  return `<p class="small wait-check-note">${esc(WAIT_CHECK_NOTE)}</p>`;
}

function loadingStatusHtml() {
  return `<div class="run-status wait-check-run-status" id="wait-check-run-status">` +
    `<span class="run-working" id="wait-check-working" role="timer" aria-label="Sample wait check working time" hidden></span>` +
    `<button class="btn run-cancel" id="wait-check-cancel" type="button" aria-label="Cancel sample wait check" hidden>CANCEL</button>` +
    `<span class="run-cancelled" id="wait-check-cancelled" hidden></span></div>`;
}

// Full section HTML for the loading, error and finished states. The browser parses
// this into the stable host in chapter 3. The finished table has a caption, real
// column headings, one marked own-wait row and a CSV button.
export function sectionHtml({ result = null, loading = false, error = "", cancelled = false } = {}) {
  const open = `<section class="wait-check" id="sample-wait-check" aria-labelledby="sample-wait-check-h">`;
  if (error) {
    return `${open}${headHtml()}${noteHtml()}<p class="small wait-check-status" id="wait-check-status" role="alert" aria-label="Sample wait check error">${esc(error)}</p></section>`;
  }
  if (!result || loading) {
    const status = cancelled ? WAIT_RUN_CANCELLED_LINE : "Checking longer waits...";
    return `${open}${headHtml()}${noteHtml()}<p class="small wait-check-status" id="wait-check-status">${esc(status)}</p>` +
      (cancelled ? "" : loadingStatusHtml()) + `</section>`;
  }
  const rows = Array.isArray(result.rows) ? result.rows : [];
  const body = rows.map((row) => {
    const own = !!row?.is_own_wait;
    return `<tr class="wait-row${own ? " own" : ""}"${own ? ' aria-current="true"' : ""}>` +
      `<td>${esc(row?.wait_hours)}</td><td>${esc(row?.day_forecast_range)}</td><td>${esc(row?.change)}</td></tr>`;
  }).join("");
  const summary = String(result.summary ?? "").trim();
  const rowsLine = String(result.rows_line ?? "").trim();
  const samplesLine = String(result.samples_line ?? "").trim();
  const help = String(result.help ?? "").trim() || WAIT_CHECK_HELP;
  return `${open}${headHtml()}${noteHtml()}` +
    (summary ? `<p class="small wait-check-status" id="wait-check-status">${esc(summary)}</p>` : "") +
    (rowsLine ? `<p class="small wait-check-rows" id="wait-check-rows">${esc(rowsLine)}</p>` : "") +
    (samplesLine ? `<p class="small wait-check-samples" id="wait-check-samples">${esc(samplesLine)}</p>` : "") +
    `<table class="wait-check-table" id="wait-check-table">` +
    `<caption>${esc(WAIT_CHECK_CAPTION)}</caption>` +
    `<thead><tr><th scope="col">${esc(WAIT_CHECK_COLUMNS[0])}</th><th scope="col">${esc(WAIT_CHECK_COLUMNS[1])}</th><th scope="col">${esc(WAIT_CHECK_COLUMNS[2])}</th></tr></thead>` +
    `<tbody>${body}</tbody></table>` +
    `<p class="small wait-check-help" id="wait-check-help">${esc(help)}</p>` +
    `<div class="wait-check-actions"><button class="btn" id="wait-check-download" type="button">Download table (CSV)</button></div>` +
    (cancelled ? `<p class="small run-cancelled wait-check-cancelled-line" role="status">${esc(WAIT_RUN_CANCELLED_LINE)}</p>` : "") +
    `</section>`;
}

// Inline controller: show the section for a finished result, request the check once
// for the same inputs, render the table, announce the end once, and save the CSV.
// A check that runs past 1 s shows the same working line and CANCEL as a run; cancel
// aborts the request and leaves the last good wait answer (if any) in place.
export function wireSampleWaitCheck({ host, announce, notify, requestCheck, saveCsv, getSource,
                                      now = null, setIntervalFn = null, clearIntervalFn = null } = {}) {
  if (!host || typeof host.addEventListener !== "function") return null;
  let token = 0;
  let currentKey = "";
  let pendingKey = "";
  let errorKey = "";
  let pendingPromise = null;
  let lastResult = null;
  let lastCsv = "";
  let lastAnnounced = "";
  let active = null;
  const cache = new Map();
  const pick = (sel) => (typeof host.querySelector === "function" ? host.querySelector(sel) : null);
  const clock = typeof now === "function"
    ? now
    : () => (globalThis.performance && typeof globalThis.performance.now === "function" ? globalThis.performance.now() : Date.now());
  const setInt = typeof setIntervalFn === "function"
    ? setIntervalFn
    : (globalThis.setInterval ? globalThis.setInterval.bind(globalThis) : () => null);
  const clearInt = typeof clearIntervalFn === "function"
    ? clearIntervalFn
    : (globalThis.clearInterval ? globalThis.clearInterval.bind(globalThis) : () => {});

  function endActive() {
    const job = active;
    active = null;
    if (!job) return;
    if (job.status) { try { job.status.finish(); } catch {} }
    if (job.controller) { try { job.controller.abort(); } catch {} }
  }

  function makeStatus(onCancel) {
    const working = pick("#wait-check-working");
    const cancelBtn = pick("#wait-check-cancel");
    if (!working && !cancelBtn) return null;
    let state = "running";
    let startedAt = clock();
    let timer = null;
    let lastSecond = 0;
    let shown = false;
    const stop = () => { if (timer != null) { clearInt(timer); timer = null; } };
    const tick = () => {
      if (state !== "running") return;
      const elapsed = clock() - startedAt;
      if (elapsed < WAIT_RUN_WORKING_DELAY_MS) return;
      const seconds = Math.max(1, Math.floor(elapsed / 1000));
      if (!shown) {
        shown = true;
        if (working) working.hidden = false;
        if (cancelBtn) cancelBtn.hidden = false;
      }
      if (seconds !== lastSecond) {
        lastSecond = seconds;
        if (working) working.textContent = waitWorkingLine(seconds);
      }
    };
    if (cancelBtn) {
      cancelBtn.onclick = () => {
        if (state !== "running") return;
        state = "cancelled";
        stop();
        const hadFocus = !!(host.ownerDocument && host.ownerDocument.activeElement === cancelBtn);
        if (working) working.hidden = true;
        cancelBtn.hidden = true;
        onCancel(hadFocus);
      };
    }
    timer = setInt(tick, WAIT_RUN_TICK_MS);
    return {
      finish() {
        if (state !== "running") return;
        state = "done";
        stop();
        if (working) working.hidden = true;
        if (cancelBtn) cancelBtn.hidden = true;
      },
    };
  }

  function clear() {
    token++;
    endActive();
    currentKey = "";
    pendingKey = "";
    errorKey = "";
    pendingPromise = null;
    lastResult = null;
    lastCsv = "";
    lastAnnounced = "";
    host.innerHTML = "";
  }

  function refresh() {
    const src = typeof getSource === "function" ? getSource() : null;
    if (!src || !src.payload) {
      if (currentKey || host.innerHTML) clear();
      return null;
    }
    let key = "";
    try { key = JSON.stringify(src.payload); } catch { key = ""; }
    if (!key) { clear(); return null; }
    if (key === currentKey) {
      if (lastResult) return lastResult;
      if (pendingKey === key) return pendingPromise;
      if (errorKey === key) return null;
    }
    const prev = { key: currentKey, result: lastResult, csv: lastCsv, lastAnnounced };
    token++;
    endActive();
    const my = token;
    currentKey = key;
    pendingKey = "";
    errorKey = "";
    pendingPromise = null;
    lastResult = null;
    lastCsv = "";
    if (cache.has(key)) {
      lastResult = cache.get(key);
      lastCsv = typeof lastResult.csv === "string" ? lastResult.csv : "";
      host.innerHTML = sectionHtml({ result: lastResult });
      return lastResult;
    }
    pendingKey = key;
    host.innerHTML = sectionHtml({ loading: true });
    const controller = typeof AbortController === "function" ? new AbortController() : null;
    let cancelled = false;
    const cancelPending = (hadFocus) => {
      if (cancelled) return;
      cancelled = true;
      token++;
      endActive();
      pendingKey = "";
      pendingPromise = null;
      currentKey = prev.key;
      lastResult = prev.result;
      lastCsv = prev.csv;
      lastAnnounced = prev.lastAnnounced;
      if (controller) { try { controller.abort(); } catch {} }
      host.innerHTML = prev.result
        ? sectionHtml({ result: prev.result, cancelled: true })
        : sectionHtml({ cancelled: true });
      if (hadFocus) {
        const doc = host.ownerDocument;
        const target = pick("#wait-check-download") || (doc && (doc.getElementById("rerun") || doc.getElementById("cu-run")));
        if (target && typeof target.focus === "function") { try { target.focus({ preventScroll: true }); } catch {} }
      }
      if (typeof announce === "function") announce(WAIT_RUN_CANCELLED_LINE);
    };
    const status = makeStatus(cancelPending);
    active = { controller, status };
    pendingPromise = Promise.resolve()
      .then(() => requestCheck(src.payload, controller ? { signal: controller.signal } : {}))
      .then((res) => {
        if (my !== token || key !== currentKey) return null;
        if (!res || !Array.isArray(res.rows)) throw new Error("The app gave an unexpected answer.");
        if (active && active.controller === controller) {
          if (active.status) { try { active.status.finish(); } catch {} }
          active = null;
        }
        pendingKey = "";
        pendingPromise = null;
        cache.set(key, res);
        lastResult = res;
        lastCsv = typeof res.csv === "string" ? res.csv : "";
        host.innerHTML = sectionHtml({ result: res });
        if (src.quiet !== true && lastAnnounced !== key) {
          lastAnnounced = key;
          if (typeof announce === "function") {
            const line = [String(res.summary ?? "").trim(), String(res.rows_line ?? "").trim(),
              String(res.samples_line ?? "").trim()].filter(Boolean).join(" ") || "Sample wait check finished.";
            announce(line);
          }
        }
        return res;
      }).catch((err) => {
        if (my !== token || key !== currentKey || cancelled) return null;
        if (active && active.controller === controller) {
          if (active.status) { try { active.status.finish(); } catch {} }
          active = null;
        }
        pendingKey = "";
        pendingPromise = null;
        errorKey = key;
        const msg = "Sample wait check could not run: " + (err && err.message ? err.message : "unknown error");
        host.innerHTML = sectionHtml({ error: msg });
        if (src.quiet !== true && typeof announce === "function") announce(msg);
        return null;
      });
    return pendingPromise;
  }

  host.addEventListener("click", (e) => {
    const target = e && e.target;
    const btn = target && typeof target.closest === "function" ? target.closest("#wait-check-download") : null;
    if (!btn || !lastCsv) return;
    if (typeof saveCsv === "function") saveCsv(lastCsv);
    if (typeof notify === "function") notify("Table downloaded: " + WAIT_CHECK_CSV_NAME, false);
  });

  return {
    refresh,
    clear,
    rows: () => (lastResult && Array.isArray(lastResult.rows) ? lastResult.rows.map((row) => ({ ...row })) : []),
    csv: () => lastCsv,
    html: () => host.innerHTML,
  };
}
