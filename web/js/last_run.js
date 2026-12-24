// Last finished run kept in this browser's local storage.
// Local only, no dependency. The record holds the settings, the data file name
// (not the uploaded file), the result and the methods note. It never leaves
// this browser, and readLastRun returns null for damage or an unknown version.
export const LAST_RUN_KEY = "pm-last-run";
export const LAST_RUN_TOOL = "pipememory";
export const LAST_RUN_VERSION = 1;
export const LAST_RUN_LINE = "Showing your last run from this browser.";
export const LAST_RUN_CLEAR_TEXT = "CLEAR LAST RUN";
export const LAST_RUN_ANNOUNCE = "Showing your last run from this browser.";
export const LAST_RUN_CLEAR_ANNOUNCE = "Last run cleared from this browser.";

const SCENARIOS = ["epa", "field", "custom"];
const isObj = (v) => !!v && typeof v === "object" && !Array.isArray(v);
const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const isText = (v) => typeof v === "string" && v.trim() !== "";

function validDataFile(value) {
  if (value == null || value === "") return null;
  if (typeof value !== "string") return undefined;
  const name = value.trim();
  if (!name || name.length > 200) return undefined;
  return name;
}

function validResult(scenario, r) {
  if (!isObj(r)) return false;
  if (!isObj(r.qoi) || !isObj(r.qoi.quantiles)) return false;
  if (!isNum(r.qoi.quantiles.q05) || !isNum(r.qoi.quantiles.q95)) return false;
  if (!Array.isArray(r.histories) || !r.histories.length) return false;
  if (!Array.isArray(r.plan) || !Array.isArray(r.candidates) || !Array.isArray(r.strategies)) return false;
  if (!isObj(r.diagnostics) || !Array.isArray(r.diagnostics.warnings)) return false;
  if (!isObj(r.marginals) || !isObj(r.marginal_hists)) return false;
  if (scenario === "epa") {
    if (!isObj(r.case) || !isObj(r.truth_protocol)) return false;
    if (!Array.isArray(r.points) || !r.points.length || !r.points.every((p) => isObj(p) && isNum(p.day))) return false;
    if (!Array.isArray(r.days) || !r.days.length || !r.days.every(isNum)) return false;
    if (!Array.isArray(r.observed_days) || !r.observed_days.every(isNum)) return false;
    return true;
  }
  if (!isNum(r.budget)) return false;
  if (!isObj(r.geometry)) return false;
  if (scenario === "custom") {
    if (!isText(r.geometry.material) || !isNum(r.geometry.inner_radius_cm) || !isNum(r.geometry.wall_cm)) return false;
  }
  if (!isNum(r.qoi.t_start)) return false;
  return true;
}

function validInputs(scenario, inp, opt) {
  if (!isObj(inp) || !isObj(opt)) return false;
  if (scenario === "epa") {
    if (!isText(inp.sheet)) return false;
    if (!Array.isArray(inp.observed_days) || !inp.observed_days.length || !inp.observed_days.every(isNum)) return false;
    if (!isNum(inp.budget)) return false;
    return true;
  }
  if (!Array.isArray(inp.observations) || !inp.observations.length) return false;
  if (scenario === "field") {
    if (!isText(inp.geometry)) return false;
    if (!inp.observations.every((o) => isObj(o) && isNum(o.t_start) && isNum(o.tau))) return false;
    if (!isNum(inp.budget) || !isNum(inp.threshold) || !isNum(inp.forecast_stagnation_hours) || !isNum(inp.forecast_day)) return false;
    return isText(inp.objective);
  }
  if (!inp.observations.every((o) => isObj(o) && isNum(o.t_start) && isNum(o.tau) && typeof o.sampled === "boolean"
    && (o.sampled ? (o.value == null || isNum(o.value)) && isNum(o.dl) : true))) return false;
  if (!isText(inp.units) || !isText(inp.material)) return false;
  if (!isNum(inp.inner_radius_cm) || !isNum(inp.wall_cm) || !isNum(inp.budget) || !isNum(inp.threshold)) return false;
  if (!isNum(inp.forecast_day) || !isNum(inp.forecast_stagnation_hours)) return false;
  return isText(inp.objective);
}

// Build the exact record to store. Extra fields (such as raw file text) are never copied.
export function lastRunRecord({ scenario, inputs, options, results, data_file = null, sample = false, methods_note } = {}) {
  if (!SCENARIOS.includes(scenario)) return null;
  const file = scenario === "epa" ? null : validDataFile(data_file);
  if (file === undefined) return null;
  const note = typeof methods_note === "string" ? methods_note.trim() : "";
  if (!note || note.length > 50000) return null;
  if (!validInputs(scenario, inputs, options) || !validResult(scenario, results)) return null;
  let saved_at;
  try { saved_at = new Date().toISOString(); } catch { saved_at = ""; }
  return {
    tool: LAST_RUN_TOOL,
    version: LAST_RUN_VERSION,
    saved_at,
    scenario,
    inputs,
    options,
    results,
    data_file: file,
    sample: scenario === "custom" ? !!sample : false,
    methods_note: note,
  };
}

export function writeLastRun(storage, record) {
  if (!storage || !record || typeof storage.setItem !== "function") return null;
  if (record.tool !== LAST_RUN_TOOL || record.version !== LAST_RUN_VERSION) return null;
  const clean = lastRunRecord(record);
  if (!clean) return null;
  try {
    storage.setItem(LAST_RUN_KEY, JSON.stringify(clean));
  } catch {
    return null;
  }
  return clean;
}

export function readLastRun(storage) {
  if (!storage || typeof storage.getItem !== "function") return null;
  let raw;
  try {
    raw = storage.getItem(LAST_RUN_KEY);
  } catch {
    return null;
  }
  if (!raw) return null;
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!isObj(data) || data.tool !== LAST_RUN_TOOL || data.version !== LAST_RUN_VERSION) return null;
  if (!SCENARIOS.includes(data.scenario)) return null;
  const file = validDataFile(data.data_file);
  if (file === undefined) return null;
  if (typeof data.methods_note !== "string" || !data.methods_note.trim()) return null;
  if (typeof data.sample !== "boolean") return null;
  if (!validInputs(data.scenario, data.inputs, data.options) || !validResult(data.scenario, data.results)) return null;
  return {
    tool: LAST_RUN_TOOL,
    version: LAST_RUN_VERSION,
    saved_at: typeof data.saved_at === "string" ? data.saved_at : "",
    scenario: data.scenario,
    inputs: data.inputs,
    options: data.options,
    results: data.results,
    data_file: data.scenario === "epa" ? null : file,
    sample: data.scenario === "custom" ? data.sample : false,
    methods_note: data.methods_note.trim(),
  };
}

export function clearLastRun(storage) {
  if (!storage || typeof storage.removeItem !== "function") return false;
  try {
    storage.removeItem(LAST_RUN_KEY);
    return true;
  } catch {
    return false;
  }
}

// Case shape for the same apply path used by Open case.
export function lastRunCase(record) {
  if (!record) return null;
  return {
    scenario: record.scenario,
    inputs: record.inputs,
    options: record.options,
    results: record.results,
    data_file: record.data_file ?? null,
    sample: !!record.sample,
    methods_note: record.methods_note,
  };
}

export function bannerHtml() {
  return `<section class="last-run-bar" id="last-run-bar" aria-labelledby="last-run-text">` +
    `<p class="last-run-text" id="last-run-text">${LAST_RUN_LINE}</p>` +
    `<button class="btn" id="last-run-clear" type="button">${LAST_RUN_CLEAR_TEXT}</button>` +
    `</section>`;
}

// Line at the top with a Tab-reachable clear button. Clear removes only the
// stored run and the line; the current result stays on screen.
export function wireLastRun({ host, clear, announce } = {}) {
  if (!host || typeof host.addEventListener !== "function") return null;

  function show() {
    host.innerHTML = bannerHtml();
  }

  function hide() {
    host.innerHTML = "";
  }

  host.addEventListener("click", (e) => {
    const target = e && e.target;
    const btn = target && typeof target.closest === "function" ? target.closest("#last-run-clear") : null;
    if (!btn) return;
    const ok = typeof clear === "function" ? clear() : false;
    hide();
    if (ok && typeof announce === "function") announce(LAST_RUN_CLEAR_ANNOUNCE);
  });

  return {
    show,
    hide,
    visible: () => {
      if (typeof host.querySelector === "function" && host.querySelector("#last-run-clear")) return true;
      return String(host.innerHTML || "").includes("last-run-clear");
    },
    html: () => String(host.innerHTML || ""),
  };
}
