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

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function headHtml() {
  return `<h3 id="sample-wait-check-h">${esc(WAIT_CHECK_TITLE)}</h3>`;
}

function noteHtml() {
  return `<p class="small wait-check-note">${esc(WAIT_CHECK_NOTE)}</p>`;
}

// Full section HTML for the loading, error and finished states. The browser parses
// this into the stable host in chapter 3. The finished table has a caption, real
// column headings, one marked own-wait row and a CSV button.
export function sectionHtml({ result = null, loading = false, error = "" } = {}) {
  const open = `<section class="wait-check" id="sample-wait-check" aria-labelledby="sample-wait-check-h">`;
  if (error) {
    return `${open}${headHtml()}${noteHtml()}<p class="small wait-check-status" id="wait-check-status" role="alert" aria-label="Sample wait check error">${esc(error)}</p></section>`;
  }
  if (!result || loading) {
    return `${open}${headHtml()}${noteHtml()}<p class="small wait-check-status" id="wait-check-status">Checking longer waits...</p></section>`;
  }
  const rows = Array.isArray(result.rows) ? result.rows : [];
  const body = rows.map((row) => {
    const own = !!row?.is_own_wait;
    return `<tr class="wait-row${own ? " own" : ""}"${own ? ' aria-current="true"' : ""}>` +
      `<td>${esc(row?.wait_hours)}</td><td>${esc(row?.day_forecast_range)}</td><td>${esc(row?.change)}</td></tr>`;
  }).join("");
  const summary = String(result.summary ?? "").trim();
  const help = String(result.help ?? "").trim() || WAIT_CHECK_HELP;
  return `${open}${headHtml()}${noteHtml()}` +
    (summary ? `<p class="small wait-check-status" id="wait-check-status">${esc(summary)}</p>` : "") +
    `<table class="wait-check-table" id="wait-check-table">` +
    `<caption>${esc(WAIT_CHECK_CAPTION)}</caption>` +
    `<thead><tr><th scope="col">${esc(WAIT_CHECK_COLUMNS[0])}</th><th scope="col">${esc(WAIT_CHECK_COLUMNS[1])}</th><th scope="col">${esc(WAIT_CHECK_COLUMNS[2])}</th></tr></thead>` +
    `<tbody>${body}</tbody></table>` +
    `<p class="small wait-check-help" id="wait-check-help">${esc(help)}</p>` +
    `<div class="wait-check-actions"><button class="btn" id="wait-check-download" type="button">Download table (CSV)</button></div>` +
    `</section>`;
}

// Inline controller: show the section for a finished result, request the check once
// for the same inputs, render the table, announce the end once, and save the CSV.
export function wireSampleWaitCheck({ host, announce, notify, requestCheck, saveCsv, getSource }) {
  if (!host || typeof host.addEventListener !== "function") return null;
  let token = 0;
  let currentKey = "";
  let pendingKey = "";
  let errorKey = "";
  let pendingPromise = null;
  let lastResult = null;
  let lastCsv = "";
  let lastAnnounced = "";
  const cache = new Map();

  function clear() {
    token++;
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
    token++;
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
    pendingPromise = Promise.resolve().then(() => requestCheck(src.payload)).then((res) => {
      if (my !== token || key !== currentKey) return null;
      if (!res || !Array.isArray(res.rows)) throw new Error("The app gave an unexpected answer.");
      pendingKey = "";
      pendingPromise = null;
      cache.set(key, res);
      lastResult = res;
      lastCsv = typeof res.csv === "string" ? res.csv : "";
      host.innerHTML = sectionHtml({ result: res });
      if (src.quiet !== true && lastAnnounced !== key) {
        lastAnnounced = key;
        if (typeof announce === "function") announce(String(res.summary ?? "").trim() || "Sample wait check finished.");
      }
      return res;
    }).catch((err) => {
      if (my !== token || key !== currentKey) return null;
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
