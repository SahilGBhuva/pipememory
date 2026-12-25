// PIPEMEMORY front end. Every number drawn here comes from the /api backend (solver,
// ensemble inference, Bayesian design). Nothing is precomputed or invented client-side.
import * as d3 from "d3";
import { PipeScene, contaminationColor, COLORMAP_STOPS } from "./pipe3d.js";
import { HIST_EMPTY_TEXT, filterHistories, normalizeHistoryQuery } from "./history_filter.js";
import { SETUP_RESTORED_TEXT, SETUP_START_FRESH_TEXT, readSavedSetup, writeSavedSetup, clearSavedSetup } from "./setup_store.js";
import { WHATS_NEW_URL, wireWhatsNew } from "./whats_new.js";
import { CHECK_CASE_URL, wireCheckCopy } from "./check_copy.js";
import { SAMPLE_RESET_TEXT, resetCustomFields, sampleNoteHtml, shouldSaveSetup, startSampleCase } from "./sample_case.js";
import { nextLiveLine, runFinishedLine } from "./a11y.js";
import { howToReadLine, resultHelp, wireResultHelp } from "./result_help.js";
import { IMPORT_URL, CASE_FILE_SAVE_URL, CASE_FILE_OPEN_URL, CASE_FILE_NO_TEXT, SAVED_CASES_STORE_FAIL, cleanSavedNote, readSavedCases, savedCaseNote, wireImportCases, writeSavedCases } from "./cases_import.js";
import { RUN_ALL_CSV_NAME, RUN_ALL_URL, wireRunAllCases } from "./cases_run.js";
import { wireAllCases } from "./cases_all.js";
import * as Backup from "./backup.js";
import { WAIT_CHECK_CSV_NAME, WAIT_CHECK_URL, wireSampleWaitCheck } from "./wait_check.js";
import { FIELD_FILE_URL, FIELD_XLSX_URL, FIELD_EXAMPLE_XLSX_URL, FIELD_FILE_MAX_BYTES, fieldFileHtml, warningAnnouncement, fieldHeaderLine, missingFieldColumns, missingColumnsLine, dataCheckFromParse, dataCheckError, dataCheckAnnouncement, dataCheckCutAnnouncement, pendingDataCheckRecord, readDataCheck, writeDataCheck, clearDataCheck, DATA_CHECK_CLEAR_ANNOUNCE, ROW_ADDED_ANNOUNCE, ROW_UNDONE_ANNOUNCE, ROW_CHANGED_LINE, ROW_UNDO_MS, ROW_UNDO_TEXT, VALUE_CHANGED_ANNOUNCE, VALUE_UNDONE_ANNOUNCE, ROW_TIME_READONLY_LINE, addRowRefusal, validateAddRow, validateRowValue, dataCheckAfterAdd, dataCheckAfterValueChange, applyEditedValue, restoreEditedRow, fieldColumnNames, fieldDataWarnings, removeAddedRow } from "./field_file.js";
import { METHODS_NOTE_URL, wireMethodsNote } from "./methods_note.js";
import { LAST_RUN_ANNOUNCE, clearLastRun, lastRunCase, lastRunRecord, readLastRun, wireLastRun, writeLastRun } from "./last_run.js";
import { wireResultChart } from "./result_chart.js";
import { buildSendResultMessage, wireSendResult } from "./send_result.js";
import { OFFLINE_LINE_TEXT, isOfflineSupported } from "./offline.js";
import { LIMITS_PRINT_URL, wireLimits } from "./limits.js";
import { REPORT_FILE_URL, fallbackHtml as reportFileFallbackHtml, wireReportFile } from "./report_file.js";
import { wireDisplayOptions } from "./display_options.js";
import { wireFirstRun } from "./first_run.js";
import { EXAMPLE_NAME, EXAMPLE_LINE, EXAMPLE_OWN_TEXT, EXAMPLE_CSV, EXAMPLE_FORECAST_DAY, EXAMPLE_SAVE_REASON, EXAMPLE_PACK_REASON, EXAMPLE_LOAD_TOAST, EXAMPLE_XLSX_TEXT, EXAMPLE_XLSX_NAME } from "./example_data.js";
import { SAMPLE_FILE_NAME, SAMPLE_FILE_LINE, SAMPLE_FILE_LOAD_TOAST, SAMPLE_FILE_CSV, SAMPLE_FILE_ROWS, SAMPLE_FILE_PATH } from "./sample_file.js";
import { decorateGlossaryLinks, wireGlossary } from "./glossary.js";
import { dataProblemsHtml, scanFieldProblems, assignProblemTableIndexes, problemsFromFieldRows, problemsCsv, problemsCsvName } from "./data_problems.js";
import { wireRunStatus } from "./run_status.js";
import { runCompareLine } from "./run_compare.js";
import * as Trend from "./trend.js";

const $ = (s) => document.querySelector(s);
const exampleXlsxLink = $("#example-xlsx");
if (exampleXlsxLink) {
  exampleXlsxLink.textContent = EXAMPLE_XLSX_TEXT;
  exampleXlsxLink.download = EXAMPLE_XLSX_NAME;
  exampleXlsxLink.href = FIELD_EXAMPLE_XLSX_URL;
}
const exampleXlsxName = $("#example-xlsx-name");
if (exampleXlsxName) exampleXlsxName.textContent = `Saves ${EXAMPLE_XLSX_NAME}.`;
const HIST_COLORS = ["#3F7FA6", "#6E5FA6", "#B0567A", "#3E8C74", "#8C7A3A"];
const TAU_LABEL = (tau) => (tau * 24 < 48 ? `${Math.round(tau * 24)} h` : `${+tau.toFixed(1)} d`);
const SAMPLE_WAIT_LABEL = "How long the water stands before you take the sample";
const SAMPLE_WAIT_DEFAULT = 72;
const SAMPLE_WAIT_WARN_ABOVE = 168;
const SAMPLE_WAIT_MAX = 2000;
const FIELD_FORECAST_DEFAULT = 57;
const SAMPLE_WAIT_WARNING = "Past 168 hours the middle can sit low in one run. It is not low on average. Treat the range as the answer.";

const S = {
  mode: "epa", meta: null, slowPath: false,
  epa: { sheet: "Fig2a", observed: [0, 1, 2, 3], revealed: [], budget: 3, showHoldout: false, revealTarget: false, res: null, bench: null, pending: false },
     field: { obs: null, flushLogOk: false, budget: 3, objective: "qoi_var", threshold: 5, geometry: "HDPE A 3/4in",
     rangeRunning: false, rangeProgress: 0, rangeRows: [], rangeLine: "", rangeError: null, rangeCtrl: null, rangeCheck: null,
    forecastDay: String(FIELD_FORECAST_DEFAULT), file: null, dateOrder: null, waitHours: String(SAMPLE_WAIT_DEFAULT), limitUnit: "ug/L", dataUnit: "ug/L", res: null, pending: false, dataChanged: false, userRan: false },
  // Custom investigation: USER-PROVIDED measurements (kept in the user's units as typed); results are SIMULATED.
  custom: { obs: [], units: "ug/L", material: "HDPE", ra: "", wall: "", forecastDay: 57, waitHours: String(SAMPLE_WAIT_DEFAULT), budget: 3, objective: "qoi_var", threshold: 5,
    flushLogOk: false, wallUnc: false, sigmaEst: false, largeEns: false, flowUnc: false, flowRamp: false, wideRange: false, sample: false, example: false, dataFile: null, res: null, stale: false, err: null, notes: [], wallCheckSeq: 0 },
  hist: 0, frames: null, frameCache: new Map(), f: 0, playing: false, speed: 1, playSeconds: 14,
  caseBuild: null, caseFileName: null,
};
let viewSeq = 0; // increments on each tab switch, load, or refresh: only the latest may write the page
let histSeq = 0; // latest history pick within the current tab
const WAIT_CASES = new WeakMap(); // finished result -> exact inputs and options used for it
const NOTE_CONTEXT = new WeakMap(); // finished result -> data file name and sample flag used for it
const NOTE_KEYS = new WeakMap();
let noteKeySeq = 0;
let sampleWaitCheck = null;
let methodsNote = null;
let lastRunBar = null;
let resultChart = null;
let reportFile = null;
let displayOptions = null;
let firstRun = null;
let importCases = null;
let allCases = null;
const RESTORED_RESULTS = new WeakSet(); // finished results restored from the last-run record

// ------------------------------------------------------------------ utils
const fmt = (v, n = 3) => (v == null || !isFinite(v) ? "–" : Math.abs(v) >= 1e4 || (Math.abs(v) < 1e-2 && v !== 0) ? v.toExponential(1) : (+v.toPrecision(n)).toLocaleString());
const fmtR = (a, b) => { if (a == null || b == null) return "–"; const d = Math.max(0, 2 - Math.floor(Math.log10(Math.max(Math.abs(a), 1e-9)))); const k = Math.min(3, d); return `${a.toFixed(k)}–${b.toFixed(k)}`; };
const fmtP = (p) => (p == null || !isFinite(p) ? "–" : p < 0.001 ? "< 0.001" : p > 0.999 ? "> 0.999" : "= " + (+p.toPrecision(2)));
const fmtD = (v) => `${(v * 1e9).toFixed(2)}×10⁻⁹`;
let busyN = 0;
function busy(on) { busyN += on ? 1 : -1; $("#busy").classList.toggle("on", busyN > 0); }
function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast show" + (err ? " err" : "");
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.className = "toast"), err ? 6000 : 3200);
}
// One persistent live region for short screen-reader status lines.
const liveStatus = $("#live-status");
function announce(text) {
  if (!liveStatus) return;
  const line = nextLiveLine(liveStatus.textContent, text);
  if (!line) return;
  liveStatus.textContent = line;
}
function announceCutCheck(check) {
  const cut = dataCheckCutAnnouncement(check);
  if (cut) setTimeout(() => announce(cut), 700);
}

// One active run at a time. The working line appears only after 1 s, and CANCEL aborts the request.
let activeRun = null;
function runButtonFor(mode) {
  return mode === "custom" ? $("#cu-run") : mode === "field" ? $("#rerun") : null;
}
function runStatusNodes(button) {
  if (!button || !button.parentElement) return { button: null, working: null, cancel: null, reason: null, cancelled: null };
  const host = button.parentElement;
  let box = host.querySelector(".run-status");
  if (!box) {
    box = document.createElement("span");
    box.className = "run-status";
    box.innerHTML = `<span class="run-working" id="run-working" role="timer" aria-label="Run working time" hidden></span><button class="btn run-cancel" id="run-cancel" type="button" aria-label="Cancel run" hidden>CANCEL</button><span class="run-reason" id="run-reason" hidden></span><span class="run-cancelled" id="run-cancelled" hidden></span>`;
    host.appendChild(box);
  }
  return {
    button,
    working: box.querySelector("#run-working"),
    cancel: box.querySelector("#run-cancel"),
    reason: box.querySelector("#run-reason"),
    cancelled: box.querySelector("#run-cancelled"),
  };
}
function beginRun(mode) {
  if (activeRun) { activeRun.status.repeat(); return null; }
  const button = runButtonFor(mode);
  const nodes = button ? runStatusNodes(button) : { button: null, working: null, cancel: null, reason: null, cancelled: null };
  const controller = new AbortController();
  const run = { mode, controller, cancelled: false, status: null };
  run.status = wireRunStatus({
    ...nodes,
    announce,
    onCancel: () => {
      run.cancelled = true;
      if (activeRun === run) activeRun = null;
      if (mode === "field") S.field.pending = false;
      syncFirstRun();
      controller.abort();
    },
  });
  activeRun = run;
  run.status.start();
  return run;
}
function finishRun(run) {
  if (!run) return;
  if (activeRun === run) activeRun = null;
  try { run.status.finish(); } catch {}
}
function abortActiveRunSilently() {
  const run = activeRun;
  if (!run) return;
  activeRun = null;
  run.cancelled = true;
  try { run.controller.abort(); } catch {}
  try { run.status.finish(); } catch {}
  if (run.mode === "field") S.field.pending = false;
  syncFirstRun();
}
async function copyPlainText(text) {
  if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") throw new Error("Copy is not allowed in this browser.");
  await navigator.clipboard.writeText(text);
}
// Last valid Custom pipe setup on this device. Results, cases and file data are never stored.
let setupLoadedOnce = false;
let setupRestored = false;
function customSetupStorage() { try { return window.localStorage; } catch { return null; } }
function lastRunStorage() { try { return window.localStorage; } catch { return null; } }
function storePendingFieldCheck(name, check, parsed = null, error = null, columns = null) {
  if (S.field && S.field.file && S.field.file.example === true) {
    clearDataCheck(lastRunStorage());
    return null;
  }
  const record = pendingDataCheckRecord({
    name, check,
    warnings: parsed && Array.isArray(parsed.warnings) ? parsed.warnings : [],
    observations: parsed && check && check.ok ? parsed.observations : null,
    forecast_day: parsed && check && check.ok ? parsed.forecast_day : null,
    error, columns: columns || (S.field.file && S.field.file.columns) || null,
    limit_unit: S.field.limitUnit === "mg/L" ? "mg/L" : "ug/L",
    data_unit: S.field.dataUnit === "mg/L" ? "mg/L" : "ug/L",
    has_own_limits: parsed && parsed.has_own_limits === true,
    own_limit_min: parsed ? parsed.own_limit_min : null,
    own_limit_max: parsed ? parsed.own_limit_max : null,
  });
  if (record) writeDataCheck(lastRunStorage(), record);
  return record;
}
function resultChartStorage() { try { return window.localStorage; } catch { return null; } }
function displayStorage() { try { return window.localStorage; } catch { return null; } }
function firstRunStorage() { return displayStorage(); }
function normalizeFieldRunObs(obs) {
  return (Array.isArray(obs) ? obs : []).map((o) => ({
    t_start: +(o && o.t_start), tau: +(o && o.tau),
    value: o && o.value !== "" && o.value != null ? +o.value : null,
    dl: o && o.dl !== "" && o.dl != null ? +o.dl : null,
    sampled: !o || o.sampled !== false,
    source: (o && o.source) || "user",
  }));
}
function fieldRunInputs(inputs) {
  return {
    observations: normalizeFieldRunObs(inputs && inputs.observations),
    geometry: inputs && inputs.geometry,
    budget: +(inputs && inputs.budget),
    objective: inputs && inputs.objective,
    threshold: +(inputs && inputs.threshold),
    forecast_stagnation_hours: +(inputs && inputs.forecast_stagnation_hours),
    forecast_day: +(inputs && inputs.forecast_day),
  };
}
function fieldRunMatchesCurrent() {
  const f = S.field;
  if (!f.userRan || !f.res || f.pending || f.dataChanged) return false;
  const snap = WAIT_CASES.get(f.res);
  if (!snap || !snap.inputs) return true;
  const now = fieldRunInputs({ observations: f.obs, geometry: f.geometry, budget: f.budget, objective: f.objective, threshold: f.threshold, forecast_stagnation_hours: f.waitHours, forecast_day: f.forecastDay });
  try { return JSON.stringify(fieldRunInputs(snap.inputs)) === JSON.stringify(now); } catch { return true; }
}
function firstRunFieldState() {
  return {
    file: S.field.file, obs: S.field.obs, limitUnit: S.field.limitUnit,
    dlRange: S.meta?.custom?.dl_range_ugL, res: S.field.res, pending: S.field.pending,
    runCurrent: fieldRunMatchesCurrent(),
  };
}
function exampleNoticeShown() { return S.mode === "field" && !!(S.field.file && S.field.file.example === true) && !(S.field.file && S.field.file.sample === true); }
// id="example-line">${esc(EXAMPLE_LINE)}</p>
function sampleNoticeShown() { return S.mode === "field" && !!(S.field.file && S.field.file.sample === true); }
function resultIsExample() {
  if (S.mode !== "field") return false;
  const r = R();
  if (!r) return false;
  const ctx = NOTE_CONTEXT.get(r);
  return !!(ctx && ctx.example === true);
}
function resultIsSample() {
  if (S.mode !== "field") return false;
  const r = R();
  if (!r) return false;
  const ctx = NOTE_CONTEXT.get(r);
  return !!(ctx && ctx.example === true && S.field.file && S.field.file.sample === true);
}
function exampleBlocksCaseFiles() { return S.mode === "field" && (exampleNoticeShown() || sampleNoticeShown() || resultIsExample() || resultIsSample()); }
function syncExampleUi() {
  const on = exampleBlocksCaseFiles();
  const btn = $("#btn-save-case");
  if (btn) {
    btn.disabled = on;
    if (on) { btn.setAttribute("aria-label", EXAMPLE_SAVE_REASON); btn.title = EXAMPLE_SAVE_REASON; }
    else { btn.removeAttribute("aria-label"); btn.title = "Save this case as one plain text file"; }
  }
  try { allCases?.refresh?.(); } catch {}
}
function syncFirstRun() { try { firstRun?.sync?.(); } catch {} }
function focusFirstRunTarget(el) {
  if (!el) return;
  try { el.scrollIntoView?.({ block: "center" }); } catch {}
  if (typeof el.focus === "function") { try { el.focus({ preventScroll: true }); } catch { try { el.focus(); } catch {} } }
}
async function loadExampleData() {
  if (activeRun) abortActiveRunSilently();
  resetFieldRowUndo();
  const seq = ++viewSeq;
  clearDataCheck(lastRunStorage());
  let parsed;
  try { parsed = await api(FIELD_FILE_URL, { text: EXAMPLE_CSV }); }
  catch (err) {
    if (seq === viewSeq) {
      const line = "Example data not loaded: " + (err && err.message ? err.message : "unknown error");
      announce(line); toast(line, true);
    }
    return false;
  }
  if (seq !== viewSeq || S.mode !== "field") return false;
  const check = dataCheckFromParse(EXAMPLE_NAME, parsed);
  if (!check || check.ok !== true) {
    const detail = check && check.detail ? check.detail : "The file could not be read.";
    const line = "Example data not loaded: " + detail;
    announce(line); toast(line, true);
    return false;
  }
  delete check.seconds;
  const warnings = Array.isArray(parsed.warnings) ? parsed.warnings : [];
  S.field.obs = (parsed.observations || []).map((o) => ({ ...o, source: "example" }));
  S.field.forecastDay = String(EXAMPLE_FORECAST_DAY);
  S.field.geometry = "HDPE A 3/4in";
  S.field.objective = "qoi_var";
  S.field.threshold = 5;
  S.field.budget = 3;
  S.field.waitHours = String(SAMPLE_WAIT_DEFAULT);
  S.field.limitUnit = "ug/L";
  S.field.flushLogOk = false;
  S.field.rangeRunning = false; S.field.rangeRows = []; S.field.rangeLine = ""; S.field.rangeError = null; S.field.rangeCheck = null;
  S.field.file = { name: EXAMPLE_NAME, example: true, warnings, check, columns: fieldColumnNames(EXAMPLE_CSV), problems: [], problemRows: [] };
  S.caseBuild = null; S.caseFileName = null; caseNote("", false);
  clearDataCheck(lastRunStorage());
  renderCh2(); renderGlance();
  const line = EXAMPLE_LINE;
  const checkLine = dataCheckAnnouncement(check);
  S.field.file.startLine = line;
  announce(`${checkLine} ${line}`);
  announceCutCheck(check);
  toast(EXAMPLE_LOAD_TOAST);
  return true;
}
async function loadSampleData() {
  if (activeRun) abortActiveRunSilently();
  resetFieldRowUndo();
  const seq = ++viewSeq;
  clearDataCheck(lastRunStorage());
  let parsed;
  try { parsed = await api(FIELD_FILE_URL, { text: SAMPLE_FILE_CSV }); }
  catch (err) {
    if (seq === viewSeq) {
      const line = "Sample data not loaded: " + (err && err.message ? err.message : "unknown error");
      announce(line); toast(line, true);
    }
    return false;
  }
  if (seq !== viewSeq || S.mode !== "field") return false;
  const check = dataCheckFromParse(SAMPLE_FILE_NAME, parsed);
  if (!check || check.ok !== true) {
    const detail = check && check.detail ? check.detail : "The file could not be read.";
    const line = "Sample data not loaded: " + detail;
    announce(line); toast(line, true);
    return false;
  }
  delete check.seconds;
  const warnings = Array.isArray(parsed.warnings) ? parsed.warnings : [];
  S.field.obs = (parsed.observations || []).map((o) => ({ ...o, source: "sample" }));
  S.field.forecastDay = String(57);
  S.field.geometry = "HDPE A 3/4in";
  S.field.objective = "qoi_var";
  S.field.threshold = 5;
  S.field.budget = 3;
  S.field.waitHours = String(SAMPLE_WAIT_DEFAULT);
  S.field.limitUnit = "ug/L";
  S.field.flushLogOk = false;
  S.field.rangeRunning = false; S.field.rangeRows = []; S.field.rangeLine = ""; S.field.rangeError = null; S.field.rangeCheck = null;
  S.field.file = { name: SAMPLE_FILE_NAME, example: true, sample: true, warnings, check, columns: fieldColumnNames(SAMPLE_FILE_CSV), problems: [], problemRows: [] };
  S.caseBuild = null; S.caseFileName = null; caseNote("", false);
  clearDataCheck(lastRunStorage());
  renderCh2(); renderGlance();
  const line = SAMPLE_FILE_LINE;
  const checkLine = dataCheckAnnouncement(check);
  S.field.file.startLine = line;
  announce(`${checkLine} ${line}`);
  announceCutCheck(check);
  toast(SAMPLE_FILE_LOAD_TOAST);
  // Run it so the user sees a full result.
  try { await run(); } catch (e) {}
  return true;
}
async function goToFirstRunStep(stepId) {
  if (stepId === "load" && arguments[1] === "sample") {
    if (S.mode !== "field") await setMode("field");
    await loadSampleData();
    return;
  }
  if (S.mode !== "field") return;
  if (stepId === "load" && arguments[1] === "example") { loadExampleData(); return; }
  if (stepId === "load") { focusFirstRunTarget($("#field-file-load")); return; }
  if (stepId === "check") {
    const el = $("#data-check") || $("#field-file-host");
    if (!el) return;
    if (!el.matches?.("button, a[href], input, select, textarea, [tabindex]")) el.setAttribute("tabindex", "-1");
    focusFirstRunTarget(el);
    return;
  }
  if (stepId === "limit") {
    const el = $("#obs-tbody input[data-k='dl']") || $("#field-dl-unit");
    if (!el) return;
    focusFirstRunTarget(el);
    if (el.tagName === "INPUT" && typeof el.select === "function") el.select();
    return;
  }
  if (stepId === "run") focusFirstRunTarget($("#rerun"));
}
function customSetupLimits() { return S.meta?.custom?.limits || {}; }
function customSetupMaterials() { return Object.keys(S.meta?.custom?.materials || {}); }
function maybeSaveCustomSetup() {
  if (!shouldSaveSetup({ mode: S.mode, caseBuild: S.caseBuild, sample: S.custom.sample })) return null;
  return writeSavedSetup(customSetupStorage(), S.custom, customSetupLimits(), customSetupMaterials());
}
function applySavedSetup(setup) {
  const C = S.custom;
  C.material = setup.pipeSize.material;
  C.ra = setup.pipeSize.innerRadiusCm;
  C.wall = setup.pipeSize.wallCm;
  C.forecastDay = setup.forecastDay;
  C.waitHours = setup.waitHours;
  C.budget = setup.budget;
  C.wallUnc = setup.options.wallUnc;
  C.sigmaEst = setup.options.sigmaEst;
  C.largeEns = setup.options.largeEns;
    C.wideRange = !!setup.options.wideRange;
  C.flowUnc = setup.options.flowUnc;
  C.flowRamp = setup.options.flowRamp;
  C.obs = setup.sampleDays.map((d) => ({ t_start: d.flushDay, hours: d.standHours, sampled: d.sampled, result: "", dl: "", source: "user" }));
  C.units = "ug/L"; C.objective = "qoi_var"; C.threshold = 5; C.dataFile = null;
  C.flushLogOk = false; C.notes = []; C.res = null; C.stale = false; C.err = null; C.sample = false; C.example = false;
  C.wallCheckSeq = (C.wallCheckSeq || 0) + 1;
}
function restoreSavedSetupOnce() {
  if (setupLoadedOnce) return false;
  setupLoadedOnce = true;
  const setup = readSavedSetup(customSetupStorage(), customSetupLimits(), customSetupMaterials());
  if (!setup) return false;
  applySavedSetup(setup);
  setupRestored = true;
  return true;
}
function startFreshCustom() {
  const C = S.custom;
  clearSavedSetup(customSetupStorage());
  ++viewSeq;
  pause();
  S.hist = 0; S.frames = null;
  resetCustomFields(C);
  setupRestored = false; setupLoadedOnce = true; S.caseBuild = null; S.caseFileName = null;
  caseNote("", false);
  renderCh2(); renderEmptyCustom();
  announce(SETUP_START_FRESH_TEXT);
  toast("Start fresh. Form reset to its starting values.");
  $("#cu-example")?.focus({ preventScroll: true });
}
async function api(path, body, opts = {}) {
  busy(true);
  try {
    const init = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    if (opts && opts.signal) init.signal = opts.signal;
    let r;
    try { r = await fetch(path, init); }
    catch (e) {
      if (typeof navigator !== "undefined" && navigator.onLine === false) throw new Error("This cannot be done offline.");
      throw e;
    }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail || r.statusText));
    return j;
  } finally { busy(false); }
}
const tip = $("#tip");
function showTip(e, html) { tip.innerHTML = html; tip.style.opacity = 1; tip.style.left = Math.min(e.clientX + 14, innerWidth - 300) + "px"; tip.style.top = (e.clientY + 14) + "px"; }
function hideTip() { tip.style.opacity = 0; }
const R = () => (S.mode === "epa" ? S.epa.res : S.mode === "field" ? S.field.res : S.custom.res);
const liveLoad = (seq, m, r) => seq === viewSeq && S.mode === m && (r === undefined || R() === r);
const LS = () => (S.mode === "custom" ? S.custom : S.field); // line-mode (field or custom) settings
const QDAY = () => (S.mode === "epa" ? 27 : (R()?.qoi?.t_start ?? 57));
const QTAU = () => (R()?.qoi?.tau ?? 3);
const QHOURS = () => {
  const r = R();
  if (r?.forecast_stagnation_hours != null) return r.forecast_stagnation_hours;
  if (r?.qoi?.stagnation_hours != null) return r.qoi.stagnation_hours;
  return Math.round((r?.qoi?.tau ?? 3) * 24);
};
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const U = () => (S.mode === "epa" ? "mg/L" : "µg/L");

// ------------------------------------------------------------------ 3D stage
const pipe = new PipeScene($("#pipe"), { background: "transparent" });
$("#legend-bar").style.background = `linear-gradient(90deg, ${COLORMAP_STOPS.map(([t, c]) => `${c} ${t * 100}%`).join(",")})`;

function scaleMaxFor(h) { return h.K * h.C_exp; }
function framesKey(h) { const g = R()?.geometry; return S.mode + JSON.stringify([h.D_cm2_s, h.K, h.C_exp, h.T_exp_days, S.mode === "epa" ? S.epa.sheet : fieldTests(), S.mode === "custom" ? [g.material, g.inner_radius_cm, g.wall_cm] : 0]); }
async function fetchFrames(h) {
  const key = framesKey(h);
  let fr = S.frameCache.get(key);
  if (!fr) {
    const r = R();
    fr = S.mode === "epa"
      ? await api("/api/epa/frames", { sheet: S.epa.sheet, D_cm2_s: h.D_cm2_s, K: h.K, C_exp: h.C_exp, T_exp_days: h.T_exp_days })
      : S.mode === "custom"
      ? await api("/api/custom/frames", { D_cm2_s: h.D_cm2_s, K: h.K, C_exp: h.C_exp, T_exp_days: h.T_exp_days, tests: fieldTests(), material: r.geometry.material, inner_radius_cm: r.geometry.inner_radius_cm, wall_cm: r.geometry.wall_cm })
      : await api("/api/field/frames", { D_cm2_s: h.D_cm2_s, K: h.K, C_exp: h.C_exp, T_exp_days: h.T_exp_days, tests: fieldTests(), geometry: r.geometry.name });
    S.frameCache.set(key, fr);
  }
  return fr;
}

async function loadFrames(keepFrame = false, seq = viewSeq, ok = null) {
  const m = S.mode, r = R();
  if (!liveLoad(seq, m, r) || (ok && !ok()) || !r || !r.histories.length) return false;
  const h = r.histories[Math.min(S.hist, r.histories.length - 1)];
  let fr;
  try { fr = await fetchFrames(h); }
  catch (e) {
    if (m === "field" && fieldTests().length > 60) {
      S.frames = null;
      const ld = $("#pipe-loading");
      if (ld) { ld.style.display = ""; ld.textContent = "Pipe animation is not available for a long Field record."; }
      return false;
    }
    throw e;
  }
  if (!liveLoad(seq, m, r) || (ok && !ok())) return false;
  const frac = S.frames ? S.f / (S.frames.frames.length - 1) : 0;
  S.frames = fr; S.frames.h = h; S.frames.scaleMax = scaleMaxFor(h);
  pipe.setGeometry({ inner_radius_cm: fr.inner_radius_cm, outer_radius_cm: fr.outer_radius_cm, r_faces: fr.r_faces });
  $("#pipe-loading").style.display = "none"; $("#pipe").style.opacity = "";
  buildTimeline();
  const i0 = fr.frames.findIndex((x) => x.t >= -fr.t_offset - 1e-9 && x.phase !== "start");
  setFrame((S.playing || keepFrame) && frac > 0 ? frac * (fr.frames.length - 1) : Math.max(0, i0));
  renderLegend();
  renderStageText();
  return true;
}
function fieldTests() {
  const r = R(); if (!r || S.mode === "epa") return [];
  const t = r.observations.map((o) => ({ t_start: o.t_start, tau: o.tau }));
  r.plan.forEach((p) => t.push({ t_start: p.t_start, tau: p.tau }));
  return t;
}

function renderLegend() {
  const m = S.frames.scaleMax, u = U();
  $("#legend-title").innerHTML = `Colour = benzene in the wall, not temperature · ${u}-equivalent, log scale`;
  $("#legend-ticks").innerHTML = [3, 2, 1, 0].map((k, i) => `<span>${i === 0 ? "less " : ""}${fmt(m / 10 ** k, 2)}${i === 3 ? " more" : ""}</span>`).join("");
}

function setFrame(i) {
  const fr = S.frames; if (!fr) return;
  S.f = Math.max(0, Math.min(fr.frames.length - 1, i));
  const k = Math.floor(S.f), a = fr.frames[k], b = fr.frames[Math.min(k + 1, fr.frames.length - 1)], w = S.f - k;
  const Cp = a.Cp.map((v, j) => v + (b.Cp[j] - v) * w);
  const Cw = a.Cw + (b.Cw - a.Cw) * w;
  pipe.setState({ Cp, Cw, K: fr.K, scaleMax: fr.scaleMax, decades: 3, phase: b.phase === "flush" && w > 0.5 ? "flush" : a.phase });
  const t = a.t + (b.t - a.t) * w + fr.t_offset;
  $("#head").style.left = (S.f / (fr.frames.length - 1)) * 100 + "%";
  const phaseName = { start: "clean pipe", expose: "contaminated water held", expose_batch: "contaminated soak", stagnate: "stagnant water", flow: "normal flowing service", idle: "line idle (stagnant, not sampled)", flush: "flush / changeout", fill: "refill" }[a.phase] || a.phase;
  S.phaseName = phaseName; S.tNow = t; S.CwNow = Cw;
  const tr = $("#track");
  if (tr) {
    tr.setAttribute("aria-valuenow", String(Math.round((S.f / Math.max(1, fr.frames.length - 1)) * 100)));
    tr.setAttribute("aria-valuetext", `day ${t >= 0 ? "+" : ""}${t.toFixed(t < -1 || t > 10 ? 1 : 2)} · ${phaseName}`);
  }
  $("#tl-meta").innerHTML = `<b>day ${t >= 0 ? "+" : ""}${t.toFixed(t < -1 || t > 10 ? 1 : 2)}</b> · ${phaseName}`;
  const wallMax = d3.max(fr.frames, (x) => x.wall_mass) || 1;
  const wm = a.wall_mass + (b.wall_mass - a.wall_mass) * w, wat = a.water_mass + (b.water_mass - a.water_mass) * w;
  const vol = fr.r_centres.map((r, j) => Math.PI * (fr.r_faces[j + 1] ** 2 - fr.r_faces[j] ** 2));
  const tot = d3.sum(Cp, (v, j) => v * vol[j]); let acc = 0, d90 = 0;
  for (let j = 0; j < Cp.length; j++) { acc += Cp[j] * vol[j]; if (acc >= 0.9 * tot) { d90 = fr.r_faces[j + 1] - fr.inner_radius_cm; break; } }
  S.wallPct = tot > 0 ? (100 * wm) / wallMax : 0; S.wallShare = wm + wat > 0 ? (100 * wm) / (wm + wat) : 0;
  $("#readouts").innerHTML = `
    <dt>Water C<sub>w</sub></dt><dd>${fmt(Cw)} ${U()}</dd>
    <dt>Wall inventory</dt><dd>${tot > 0 ? fmt(S.wallPct, 3) : "0"}% of peak</dd>
    <dt>Mass in wall / water</dt><dd>${Math.round(S.wallShare)}% / ${Math.round(100 - S.wallShare)}%</dd>
    <dt>90% of wall mass within</dt><dd>${tot > 0 ? (d90 * 10).toFixed(2) + " mm" : "–"}</dd>
    <dt>Mass-ledger error</dt><dd>${fmt(fr.max_rel_ledger_error, 2)}</dd>`;
  drawProfile(Cp, Cw, fr);
  moveEvidencePlayhead(t);
  window.dispatchEvent(new CustomEvent("pm:frame", { detail: { t, phase: a.phase, Cw } }));
}

function drawProfile(Cp, Cw, fr) {
  const svg = d3.select("#profile-svg"), W = 250, H = 96, m = { l: 26, r: 6, t: 6, b: 18 };
  const wall = (fr.outer_radius_cm - fr.inner_radius_cm) * 10;
  const x = d3.scaleLinear([-wall * 0.18, wall], [m.l, W - m.r]);
  const y = d3.scaleLinear([0, fr.scaleMax], [H - m.b, m.t]).clamp(true);
  const pts = fr.r_centres.map((r, j) => [(r - fr.inner_radius_cm) * 10, Cp[j]]);
  const line = [[0, Cw * fr.K], ...pts];
  svg.selectAll("*").remove();
  svg.append("rect").attr("class", "water").attr("x", x(-wall * 0.18)).attr("width", x(0) - x(-wall * 0.18)).attr("y", y(Cw * fr.K)).attr("height", H - m.b - y(Cw * fr.K));
  svg.append("path").attr("class", "area").attr("d", d3.area().x((d) => x(d[0])).y0(H - m.b).y1((d) => y(d[1]))(line));
  svg.append("path").attr("class", "curve").attr("d", d3.line().x((d) => x(d[0])).y((d) => y(d[1]))(line));
  svg.append("line").attr("class", "ax").attr("x1", m.l).attr("x2", W - m.r).attr("y1", H - m.b).attr("y2", H - m.b);
  svg.append("line").attr("class", "ax").attr("x1", x(0)).attr("x2", x(0)).attr("y1", m.t).attr("y2", H - m.b);
  svg.append("text").attr("x", x(0) + 3).attr("y", H - 5).text("inner wall");
  svg.append("text").attr("x", W - m.r).attr("y", H - 5).attr("text-anchor", "end").text(`outer · ${wall.toFixed(1)} mm`);
  svg.append("text").attr("x", m.l - 3).attr("y", m.t + 8).attr("text-anchor", "end").text("K·C₀");
  svg.append("text").attr("x", x(-wall * 0.09)).attr("y", m.t + 8).attr("text-anchor", "middle").text("water");
  $("#profile-depth").textContent = "Cp vs depth (linear)";
}

// ------------------------------------------------------------------ timeline
function idxAtT(fr, t) { const n = fr.frames.length - 1; const i = fr.frames.findIndex((x) => x.t >= t - 1e-9); return i < 0 ? n : i; }
function buildTimeline() {
  const fr = S.frames, n = fr.frames.length - 1;
  const segs = $("#segs"); segs.innerHTML = "";
  fr.segments.filter((s) => s.t1 > s.t0).forEach((s) => {
    const i0 = idxAtT(fr, s.t0), i1 = idxAtT(fr, s.t1);
    const el = document.createElement("div"); el.className = "seg-b"; el.dataset.k = s.kind;
    el.style.left = (i0 / n) * 100 + "%"; el.style.width = Math.max(0.2, ((i1 - i0) / n) * 100 - 0.15) + "%"; el.title = s.label;
    segs.appendChild(el);
  });
  fr.samples.forEach((s) => { const el = document.createElement("div"); el.className = "sample"; el.style.left = (idxAtT(fr, s.t) / n) * 100 + "%"; segs.appendChild(el); });
  const ticks = $("#ticks"); ticks.innerHTML = "";
  const want = S.mode === "epa" ? [0, 3, 6, 13, 20, 27] : S.mode === "custom" ? d3.ticks(0, QDAY() + QTAU(), 6) : [0, 7, 14, 28, 42, 56, 90];
  const tStart = fr.frames[0].t + fr.t_offset;
  [tStart, ...want].forEach((d, k) => {
    if (k && (d - fr.t_offset) > fr.frames[n].t + 1e-6) return;
    const i = k === 0 ? 0 : idxAtT(fr, d - fr.t_offset);
    const sp = document.createElement("span"); sp.style.left = (i / n) * 100 + "%"; sp.textContent = k === 0 ? `day ${Math.round(d)}` : `${d}`;
    if (k === 0) sp.style.transform = "none";
    ticks.appendChild(sp);
  });
  // drop any label that would collide with the one before it (narrow screens)
  let lastRight = -Infinity;
  [...ticks.children].forEach((sp) => { const r = sp.getBoundingClientRect(); if (!r.width) return; if (r.left < lastRight + 6) sp.remove(); else lastRight = r.right; });
}
function trackPos(e) { const r = $("#track").getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)); }
$("#track").addEventListener("pointerdown", (e) => {
  if (!S.frames) return; pause();
  const mv = (ev) => setFrame(trackPos(ev) * (S.frames.frames.length - 1));
  mv(e); $("#track").setPointerCapture(e.pointerId);
  $("#track").onpointermove = mv; $("#track").onpointerup = () => ($("#track").onpointermove = null);
});
$("#track").addEventListener("keydown", (e) => { if (!S.frames) return; if (e.key === "ArrowRight") setFrame(S.f + 1); if (e.key === "ArrowLeft") setFrame(S.f - 1); if (e.key === " ") { e.preventDefault(); toggle(); } });
let last = 0;
function loop(ts) {
  if (S.playing && S.frames) {
    const dt = Math.min(0.05, (ts - last) / 1000);
    const n = S.frames.frames.length - 1;
    let f = S.f + dt * S.speed * (n / S.playSeconds);
    if (S.playUntil != null && f >= S.playUntil) { f = S.playUntil; pause(); }
    if (f >= n) { f = n; pause(); }
    setFrame(f);
  }
  last = ts; requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
function play(until = null) { if (!S.frames) return; S.playUntil = until; if (S.f >= S.frames.frames.length - 1) S.f = 0; S.playing = true; $("#play-icon").setAttribute("d", "M2 1h3v10H2zM7 1h3v10H7z"); }
function pause() { S.playing = false; $("#play-icon").setAttribute("d", "M2 1l9 5-9 5z"); }
function toggle() { S.playing ? pause() : play(); }
$("#play").onclick = toggle;
$("#details-btn").onclick = (e) => { const on = $("#stage").classList.toggle("details"); e.currentTarget.setAttribute("aria-pressed", on); e.currentTarget.textContent = on ? "Hide solver details" : "Solver details"; };

function renderStageText() {
  const h = S.frames.h, r = R();
  const epa = S.mode === "epa";
  $("#stage-title").textContent = epa ? r.case.label : S.mode === "custom" ? `${S.custom.sample ? "Sample" : "Your"} ${r.geometry.material} line` : `Simulated ¾″ HDPE line`;
  $("#stage-sub").innerHTML = `${S.mode === "custom" ? `r ${r.geometry.inner_radius_cm} cm, wall ${r.geometry.wall_cm} cm · ` : ""}Representative history ${S.hist + 1} of ${r.histories.length}: ${fmt(h.C_exp)} ${U()} for ${fmt(h.T_exp_days, 2)} days · D ${fmtD(h.D_cm2_s)} cm²/s · K ${fmt(h.K, 3)}`;
  renderChips();
}
function renderChips() {
  const r = R(); const box = $("#chips"); box.innerHTML = "";
  r.histories.forEach((h, i) => {
    const b = document.createElement("button"); b.className = "chip"; b.setAttribute("aria-pressed", i === S.hist);
    b.innerHTML = `<span class="sw" style="background:${HIST_COLORS[i]}"></span>History ${i + 1} <span class="mono">${fmt(h.T_exp_days, 2)} d</span>`;
    b.onclick = () => selectHist(i); box.appendChild(b);
  });
}
async function selectHist(i) {
  const seq = viewSeq, m = S.mode, r = R(); if (!r) return;
  const my = ++histSeq, ok = () => my === histSeq;
  S.hist = i;
  await loadFrames(true, seq, ok);
  if (!liveLoad(seq, m, r) || !ok()) return;
  await renderHistList(seq);
  if (!liveLoad(seq, m, r) || !ok()) return;
  drawEvidence();
}

// ------------------------------------------------------------------ evidence chart
let EV = null;
function drawEvidence() {
  const r = R(); if (!r) return;
  const svg = d3.select("#ev-svg"); const box = $(".evidence");
  const W = box.clientWidth - 28, H = box.clientHeight - box.querySelector(".head").offsetHeight - 18;
  svg.attr("width", W).attr("height", H); svg.selectAll("*").remove();
  const epa = S.mode === "epa";
  const m = { l: 52, r: 16, t: epa ? 8 : 24, b: 24 };
  let series, pts = [];
  if (epa) {
    series = r.days.map((d, j) => ({ x: d, ...Object.fromEntries(["q05", "q25", "q50", "q75", "q95"].map((k) => [k, r.bands[k][j]])), p05: r.prior_bands.q05[j], p95: r.prior_bands.q95[j] }));
    r.points.forEach((p) => {
      const isRev = S.epa.revealed.includes(p.day);
      if (p.role === "observed") pts.push({ x: p.day, y: p.value, cls: isRev ? "pt-revealed" : "pt-obs", lab: isRev ? "MEASURED (EPA) · revealed and used" : "MEASURED (EPA) · used" });
      else if (p.role === "holdout" && S.epa.showHoldout) pts.push({ x: p.day, y: p.value, cls: "pt-hold", lab: "MEASURED (EPA) · held out, not used" });
      else if (p.role === "target" && r.qoi.measured != null) pts.push({ x: p.day, y: r.qoi.measured, cls: "pt-revealed", lab: "MEASURED (EPA) · day-27 target revealed" });
    });
  } else {
    series = r.display.map((s, j) => ({ x: s.t_start + s.tau, ...Object.fromEntries(["q05", "q25", "q50", "q75", "q95"].map((k) => [k, r.bands[k][j]])), p05: r.prior_bands.q05[j], p95: r.prior_bands.q95[j] }));
    const cu = S.mode === "custom", f = cu ? r.unit_factor : 1, iu = cu ? UNIT_LABEL(r.input_units) : "";
    r.observations.forEach((o, i) => {
      if (cu && o.sampled === false) return; // a flush that was not analysed has no result to plot
      const who = cu ? "YOUR MEASUREMENT (entered; not verified)" : S.field.obs?.[i]?.source === "user" ? "ENTERED BY YOU" : "SIMULATED";
      const entered = cu && f !== 1 ? `<br>entered as ${o.value == null ? "< " + fmt(o.dl / f) : fmt(o.value / f)} ${iu}` : "";
      pts.push({ x: o.t_start + o.tau, y: o.value ?? o.dl, nd: o.value == null, cls: "pt-obs", lab: `${who} · ${TAU_LABEL(o.tau)}-stagnation result${o.value == null ? " (non-detect, plotted at DL)" : ""}${entered}` });
    });
  }
  const allY = series.flatMap((s) => [s.q05, s.q95, s.p05, s.p95]).concat(pts.map((p) => p.y)).filter((v) => v > 0);
  if (!epa) allY.push(r.thresholds.california_mcl, r.qoi.quantiles.q05 || 0.01, r.qoi.quantiles.q95);
  const ymin = Math.max(d3.min(allY) * 0.6, epa ? 0.05 : 0.01), ymax = d3.max(allY) * 1.6;
  const x = d3.scaleLinear([epa ? -0.5 : 0, epa ? 28.5 : QDAY() + QTAU() + 2], [m.l, W - m.r]);
  const y = d3.scaleLog([ymin, ymax], [H - m.b, m.t]).clamp(true);
  EV = { x, y, m, H, W };
  svg.append("g").attr("class", "grid").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(W - m.l - m.r)).tickFormat(""));
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(epa ? 10 : 12).tickSizeOuter(0));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4, "~g").tickSizeOuter(0));
  svg.append("text").attr("class", "axlabel").attr("x", 10).attr("y", H - m.b).attr("transform", `rotate(-90 10 ${H - m.b})`).attr("text-anchor", "start").text(U());
  const curve = epa ? d3.curveLinear : d3.curveMonotoneX;
  const area = (lo, hi) => d3.area().x((d) => x(d.x)).y0((d) => y(d[lo])).y1((d) => y(d[hi])).curve(curve);
  svg.append("path").datum(series).attr("class", "priorband").attr("d", area("p05", "p95"));
  svg.append("path").datum(series).attr("class", "band90").attr("d", area("q05", "q95"));
  svg.append("path").datum(series).attr("class", "band50").attr("d", area("q25", "q75"));
  svg.append("path").datum(series).attr("class", "median").attr("d", d3.line().x((d) => x(d.x)).y((d) => y(d.q50)).curve(curve));
  const glyph = (gx, q, label) => {
    svg.append("line").attr("x1", gx).attr("x2", gx).attr("y1", y(q.q05)).attr("y2", y(q.q95)).attr("stroke", "var(--amber)").attr("stroke-width", 6).attr("opacity", 0.35);
    svg.append("line").attr("x1", gx - 6).attr("x2", gx + 6).attr("y1", y(q.q50)).attr("y2", y(q.q50)).attr("stroke", "var(--amber)").attr("stroke-width", 1.6);
    svg.append("text").attr("class", "plan-num qoi-l halo").attr("x", gx - 10).attr("y", y(q.q05) + 16).attr("text-anchor", "end").attr("fill", "var(--amber)").text(label);
  };
  if (epa) {
    r.histories.forEach((h, i) => svg.append("path").attr("class", "hist-line").attr("stroke", HIST_COLORS[i]).attr("stroke-width", i === S.hist ? 1.8 : 0.9)
      .attr("opacity", i === S.hist ? 0.95 : 0.45).attr("d", d3.line().x((d, j) => x(r.days[j])).y((d) => y(d))(h.curve)));
    glyph(x(27), r.qoi.quantiles, "forecast · day 27 (simulated)");
    r.plan.forEach((p) => { const j = r.days.indexOf(p.day); const yy = y(r.bands.q50[j]);
      svg.append("circle").attr("class", "plan-mark").attr("cx", x(p.day)).attr("cy", yy).attr("r", 7);
      svg.append("text").attr("class", "plan-num").attr("x", x(p.day)).attr("y", yy - 10).attr("text-anchor", "middle").text(p.rank); });
  } else {
    // limit labels sit in a dedicated top strip so measured dots and lines never cover them
    [[r.thresholds.federal_mcl, "5 µg/L federal MCL"], [r.thresholds.california_mcl, "1 µg/L CA MCL"]].forEach(([v]) => {
      svg.append("line").attr("class", "thr").attr("x1", m.l).attr("x2", W - m.r).attr("y1", y(v)).attr("y2", y(v));
    });
    svg.append("text").attr("class", "thr-l halo").attr("x", m.l + 4).attr("y", 15).attr("text-anchor", "start").text("5 µg/L federal MCL");
    svg.append("text").attr("class", "thr-l halo").attr("x", W - m.r - 4).attr("y", 15).attr("text-anchor", "end").text("1 µg/L CA MCL");
    glyph(x(QDAY() + QTAU()), r.qoi.quantiles, `forecast · ${QHOURS()} h standing from day ${QDAY()} (simulated)`);
    let prevX = -1e9, lift = 0;
    [...r.plan].sort((a, b) => a.t_start + a.tau - (b.t_start + b.tau)).forEach((p) => { const cx = x(p.t_start + p.tau);
      lift = cx - prevX < 40 ? (lift + 12) % 36 : 0; prevX = cx;
      svg.append("line").attr("class", "plan-mark").attr("x1", cx).attr("x2", cx).attr("y1", m.t + 10).attr("y2", H - m.b).attr("stroke-dasharray", "2 3");
      svg.append("text").attr("class", "plan-num").attr("x", cx).attr("y", m.t + 6 + lift).attr("text-anchor", "middle").attr("class", "plan-num halo").text(`#${p.rank} ${TAU_LABEL(p.tau)}`); });
  }
  const ov = svg.append("rect").attr("x", m.l).attr("y", m.t).attr("width", W - m.l - m.r).attr("height", H - m.t - m.b).attr("fill", "transparent");
  ov.on("mousemove", (e) => { const xv = x.invert(d3.pointer(e)[0]); const s = series.reduce((a, b) => (Math.abs(b.x - xv) < Math.abs(a.x - xv) ? b : a));
    showTip(e, `<b>${epa ? "day " + s.x : `if the next test stood ${QHOURS()} h, drawn day ` + fmt(s.x)}</b> · SIMULATED forecast<br>median ${fmt(s.q50)} ${U()}<br>90% interval ${fmt(s.q05)} – ${fmt(s.q95)}<br><span style="color:var(--ink-3)">prior 90%: ${fmt(s.p05)} – ${fmt(s.p95)}</span>`); })
    .on("mouseleave", hideTip);
  const dots = svg.append("g").selectAll("circle").data(pts).join("circle").attr("class", (d) => (d.nd ? "pt-hold" : d.cls)).attr("cx", (d) => x(d.x)).attr("cy", (d) => y(d.y)).attr("r", 4.2);
  dots.on("mousemove", (e, d) => showTip(e, `<b>${d.nd ? "< " : ""}${fmt(d.y)} ${U()}</b> · day ${fmt(d.x, 3)}<br>${d.lab}`)).on("mouseleave", hideTip);
  svg.append("line").attr("id", "ev-play").attr("class", "now-line").attr("y1", m.t).attr("y2", H - m.b).attr("x1", -10).attr("x2", -10);
  $("#ev-title").textContent = epa ? `Extraction series · EPA ${r.sheet}` : S.mode === "custom" ? (S.custom.sample ? "Stagnation tests · sample case" : "Stagnation tests · your measurements") : "Stagnation tests · simulated site";
  $("#ev-sub").textContent = epa ? "days after the soak · each dot = benzene measured after the water stood still · band = forecast range" : S.mode === "custom" ? `${S.custom.sample ? "dots = built-in sample values" : "dots = your results"} · ${SAMPLE_WAIT_LABEL}: ${QHOURS()} hours · amber band = simulated forecast` : `dots = simulated results · ${SAMPLE_WAIT_LABEL}: ${QHOURS()} hours · amber band = simulated forecast`;
  $("#ev-key").innerHTML = epa
    ? `<span><i class="k-dot" style="background:var(--teal)"></i>measured · used</span><span><i class="k-ring"></i>measured · held out</span><span><i class="k-band"></i>simulated forecast 90/50%</span><span><i class="k-band" style="background:rgba(27,31,28,.05);border-color:rgba(27,31,28,.3)"></i>prior</span>`
    : S.mode === "custom"
    ? `<span><i class="k-dot" style="background:var(--teal)"></i>${S.custom.sample ? "sample value" : "your measurement"}</span><span><i class="k-ring"></i>${S.custom.sample ? "sample non-detect (at DL)" : "your non-detect (at DL)"}</span><span><i class="k-band"></i>simulated forecast 90/50%</span>`
    : `<span><i class="k-dot" style="background:var(--violet)"></i>simulated result</span><span><i class="k-band"></i>simulated forecast 90/50%</span>`;
  if (S.mode === "field") svg.selectAll(".pt-obs").style("fill", "var(--violet)");
  if (S.frames) moveEvidencePlayhead(S.tNow ?? -1);
}
function moveEvidencePlayhead(t) {
  if (!EV) return; const el = document.getElementById("ev-play"); if (!el) return;
  const xx = t >= 0 ? EV.x(S.mode === "epa" ? t : t) : -10; el.setAttribute("x1", xx); el.setAttribute("x2", xx);
}
addEventListener("resize", () => { drawEvidence(); drawCandidates(); resultChart?.resize?.(); });

// ------------------------------------------------------------------ chapter 2: evidence
let fieldRowsTimer = 0;
let fieldRowsToken = 0;
let fieldRowUndo = null;
let fieldRowUndoTimer = null;
let fieldValueEdit = null;
let fieldValueError = null;
let fieldLimitError = null;
const FIELD_EDITABLE_LIMIT = 200;
const fieldLimitUnitLabel = (unit) => (unit === "mg/L" ? "mg/L" : "µg/L");
const fieldLimitFactor = (unit) => (unit === "mg/L" ? 1000 : 1);
function fieldLimitNum(v) {
  const x = Number(v);
  return isFinite(x) ? String(Number(x.toPrecision(12))) : "";
}
function fieldLimitDisplay(ug, unit = S.field.limitUnit) {
  return fieldLimitNum(Number(ug) / fieldLimitFactor(unit));
}
function maxFieldObsValue() {
  const vals = (S.field.obs || []).map((o) => Number(o && o.value)).filter((x) => Number.isFinite(x));
  return vals.length ? Math.max(...vals) : Infinity;
}
function fieldLimitToUg(raw, unit = S.field.limitUnit) {
  const s = String(raw ?? "").trim();
  if (s === "") return NaN;
  const x = Number(s);
  return isFinite(x) ? Number((x * fieldLimitFactor(unit)).toPrecision(12)) : NaN;
}
// Same bad-input rules and words as the Custom detection limit, in whichever unit is picked.
function fieldLimitProblem(n, raw, unit = S.field.limitUnit) {
  const s = String(raw ?? "").trim(), x = s === "" ? NaN : Number(s);
  if (s === "" || !isFinite(x) || !(x > 0)) return `Row ${n}: the detection limit must be a positive number (for example 0.5).`;
  const range = S.meta?.custom?.dl_range_ugL || [1e-6, S.meta?.custom?.solubility_ugL || 1.79e6];
  const fac = fieldLimitFactor(unit), u = fieldLimitUnitLabel(unit);
  const lo = range[0] / fac, hi = range[1] / fac;
  if (x < lo || x > hi) return `Row ${n}: the detection limit must be between ${fmt(lo, 3)} and ${fmt(hi, 3)} ${u}. Check the units.`;
  return "";
}
function fieldLimitsValueText() {
  const file = S.field && S.field.file;
  const hasOwn = !!(file && (file.has_own_limits || file.file_has_own_limits || (file.check && file.check.has_own_limits)));
  if (hasOwn) {
    const min = file.own_limit_min != null ? file.own_limit_min : (file.check && file.check.own_limit_min);
    const max = file.own_limit_max != null ? file.own_limit_max : (file.check && file.check.own_limit_max);
    if (min != null && max != null) return `This file has its own detection limits. ${fieldLimitDisplay(min, "ug/L")} to ${fieldLimitDisplay(max, "ug/L")} µg/L`;
    return "This file has its own detection limits.";
  }
  const obs = S.field.obs || [], u = fieldLimitUnitLabel(S.field.limitUnit);
  const groups = new Map();
  obs.forEach((o, i) => {
    const dl = Number(o && o.dl);
    if (!isFinite(dl) || dl <= 0) return;
    const key = String(Number(dl.toPrecision(12)));
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(i + 1);
  });
  if (!groups.size) return "";
  const one = (key) => `${fieldLimitDisplay(key, S.field.limitUnit)} ${u}`;
  if (groups.size === 1) {
    const [key, rows] = [...groups.entries()][0];
    return rows.length === 1 ? `${one(key)} on row ${rows[0]}` : `${one(key)} on all ${rows.length} rows`;
  }
  return [...groups.entries()].map(([key, rows]) => `${one(key)} (row${rows.length === 1 ? "" : "s"} ${rows.join(", ")})`).join("; ");
}
function commitFieldDlEdit(row, idx, input) {
  const unit = S.field.limitUnit, problem = fieldLimitProblem(idx + 1, input.value, unit);
  const note = document.getElementById(`fi-dl-note-${idx + 1}`);
  if (problem) {
    fieldLimitError = { row, text: problem };
    input.value = fieldLimitDisplay(row.dl, unit);
    input.setAttribute("aria-invalid", "true");
    if (note) { note.textContent = problem; note.hidden = false; }
    announce(problem);
    toast(problem, true);
    return;
  }
  const ug = fieldLimitToUg(input.value, unit);
  fieldLimitError = null;
  row.dl = ug;
  row.source = "user";
  input.value = fieldLimitDisplay(ug, unit);
  input.removeAttribute("aria-invalid");
  if (note) { note.textContent = ""; note.hidden = true; }
  const val = document.getElementById("field-limits-value");
  if (val) val.textContent = fieldLimitsValueText();
  syncFirstRun();
}
function clearFieldRowUndoTimer() {
  if (fieldRowUndoTimer != null) { try { clearTimeout(fieldRowUndoTimer); } catch {} fieldRowUndoTimer = null; }
}
function resetFieldRowUndo() {
  clearFieldRowUndoTimer();
  fieldRowUndo = null;
  fieldValueEdit = null;
  fieldValueError = null;
  fieldLimitError = null;
}
function fieldUndoRowHtml() {
  const entry = fieldRowUndo;
  if (entry && entry.kind === "edit") {
    return `<tr class="field-add-undo-row field-edit-undo-row"><td colspan="7"><div class="case-delete-line case-delete-undo-line">` +
      `<span>Row changed.</span><button class="btn case-delete-undo field-edit-undo" id="field-edit-undo" type="button" data-row-undo="1" aria-label="${ROW_UNDO_TEXT}">${ROW_UNDO_TEXT}</button></div></td></tr>`;
  }
  return `<tr class="field-add-undo-row"><td colspan="7"><div class="case-delete-line case-delete-undo-line">` +
    `<span>Row added.</span><button class="btn case-delete-undo field-add-undo" id="field-add-undo" type="button" data-row-undo="1" aria-label="${ROW_UNDO_TEXT}">${ROW_UNDO_TEXT}</button></div></td></tr>`;
}
function startFieldRowUndoTimer(entry) {
  clearFieldRowUndoTimer();
  fieldRowUndoTimer = setTimeout(() => {
    if (fieldRowUndo !== entry) return;
    fieldRowUndo = null;
    fieldRowUndoTimer = null;
    document.querySelectorAll(".field-add-undo-row").forEach((el) => el.remove());
  }, ROW_UNDO_MS);
  if (fieldRowUndoTimer && typeof fieldRowUndoTimer.unref === "function") fieldRowUndoTimer.unref();
}
function fieldCountText(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
function fieldObsPlainRowHtml(o) {
  const val = o.sampled === false ? "" : (o.value == null ? "ND" : esc(o.value));
  return `<tr class="is-obs"><td>${esc(o.t_start)}</td><td>${esc(TAU_LABEL(o.tau))}</td><td>${o.sampled === false ? "no" : "yes"}</td><td>${val}</td><td>${esc(fieldLimitDisplay(o.dl, S.field.limitUnit))} ${esc(fieldLimitUnitLabel(S.field.limitUnit))}</td><td class="txt">${esc(o.source || "user")}</td><td></td></tr>`;
}
function fieldObsRowHtml(o, i) {
  const editing = fieldValueEdit && fieldValueEdit.row === o;
  const valueErr = fieldValueError && fieldValueError.row === o ? fieldValueError.text : "";
  const dlUnit = fieldLimitUnitLabel(S.field.limitUnit);
  const dlErr = fieldLimitError && fieldLimitError.row === o ? fieldLimitError.text : "";
  const valueCell = o.sampled === false
    ? `<span class="field-value-plain">flush only</span>`
    : editing
      ? `<input class="field-value-input" type="text" value="${o.value == null ? "" : esc(o.value)}" placeholder="ND" data-value-input="${i}" aria-labelledby="fi-row-${i + 1} fi-h-value" aria-describedby="fi-value-note-${i + 1}" ${valueErr ? 'aria-invalid="true"' : ""} autocomplete="off">`
      : `<span class="sr-only" id="fi-value-${i + 1}">${o.value == null ? "ND" : esc(o.value)}</span><button type="button" class="field-cell-display field-value-display" data-value-edit="${i}" aria-labelledby="fi-row-${i + 1} fi-h-value fi-value-${i + 1}" aria-describedby="fi-value-note-${i + 1}">${o.value == null ? "ND" : esc(o.value)}</button>`;
  return `<tr class="is-obs"><td><span class="sr-only" id="fi-row-${i + 1}">Row ${i + 1}</span><button type="button" class="field-cell-display field-time-display" data-time-try="${i}" aria-labelledby="fi-row-${i + 1} fi-h-start" aria-describedby="fi-time-note-${i + 1}">${esc(o.t_start)}</button><p class="field-cell-note field-time-note" id="fi-time-note-${i + 1}" hidden>${esc(ROW_TIME_READONLY_LINE)}</p></td>
        <td><select data-i="${i}" data-k="tau" aria-labelledby="fi-row-${i + 1} fi-h-tau">${[1 / 3, 1, 2, 3].map((t) => `<option value="${t}" ${Math.abs(t - o.tau) < 1e-6 ? "selected" : ""}>${TAU_LABEL(t)}</option>`).join("")}</select></td>
        <td><input type="checkbox" ${o.sampled === false ? "" : "checked"} data-i="${i}" data-k="sampled" aria-labelledby="fi-row-${i + 1} fi-h-sampled"></td>
        <td class="field-value-cell">${valueCell}<p class="field-cell-note field-value-note" id="fi-value-note-${i + 1}" ${valueErr ? "" : "hidden"}>${esc(valueErr)}</p></td><td class="field-dl-cell"><div class="field-dl-edit"><input type="text" inputmode="decimal" value="${esc(fieldLimitDisplay(o.dl, S.field.limitUnit))}" data-i="${i}" data-k="dl" aria-labelledby="fi-row-${i + 1} fi-h-dl" aria-describedby="fi-dl-note-${i + 1}" ${dlErr ? 'aria-invalid="true"' : ""} autocomplete="off"><span class="unit field-dl-unit">${dlUnit}</span></div><p class="field-cell-note field-dl-note" id="fi-dl-note-${i + 1}" ${dlErr ? "" : "hidden"}>${esc(dlErr)}</p></td>
        <td class="txt">${o.source || "user"}</td><td><button class="x" data-del="${i}" aria-label="remove row ${i + 1}">×</button></td></tr>`;
}
function renderFieldRows(tbody, obs, token) {
  if (!tbody) return;
  if (obs.length <= FIELD_EDITABLE_LIMIT) {
    tbody.innerHTML = obs.map((o, i) => fieldObsRowHtml(o, i) + (fieldRowUndo && fieldRowUndo.row === o ? fieldUndoRowHtml() : "")).join("");
    return;
  }
  // Long records: let the Data check paint first, then fill one read-only row list in small
  // chunks so the page keeps responding while 20,000 rows arrive.
  const chunk = 2000;
  let next = 0;
  const appendChunk = () => {
    if (!tbody.isConnected || token !== fieldRowsToken) return;
    const undoIndex = fieldRowUndo ? obs.indexOf(fieldRowUndo.row) : -1;
    const end = Math.min(next + chunk, obs.length);
    let html = "";
    for (let i = next; i < end; i++) {
      html += fieldObsPlainRowHtml(obs[i]);
      if (i === undoIndex) html += fieldUndoRowHtml();
    }
    tbody.insertAdjacentHTML("beforeend", html);
    next = end;
    if (next < obs.length) fieldRowsTimer = setTimeout(appendChunk, 0);
  };
  requestAnimationFrame(() => {
    fieldRowsTimer = setTimeout(appendChunk, 0);
  });
}

function renderFieldDataChangedState() {
  pause();
  S.frames = null;
  const g = $("#glance");
  if (g) g.innerHTML = `<p class="g-now field-data-changed" id="field-data-changed">${esc(ROW_CHANGED_LINE)}</p>`;
  for (const id of ["ev-sub", "ev-key", "ch3-diag", "hist-list", "marg", "ch4-intro", "ch4-extra", "plan", "reveal-out", "ch5-intro", "strat", "bench", "readouts", "chips", "segs", "ticks", "tl-meta", "legend-ticks", "profile-svg"]) {
    const el = document.getElementById(id);
    if (el) el.innerHTML = "";
  }
  const hc = $("#hist-count"); if (hc) hc.textContent = "";
  const he = $("#hist-empty"); if (he) he.hidden = true;
  const pd = $("#profile-depth"); if (pd) pd.textContent = "";
  d3.select("#ev-svg").selectAll("*").remove();
  d3.select("#cand-svg").attr("height", 0).selectAll("*").remove();
  const ld = $("#pipe-loading");
  if (ld) { ld.style.display = ""; ld.textContent = "Press Run analysis to run all rows."; }
  const p = $("#pipe"); if (p && p.style) p.style.opacity = ".2";
  const st = $("#stage-sub"); if (st) st.textContent = "";
  const et = $("#ev-title"); if (et) et.textContent = "Rebound forecast";
  methodsNote?.clear?.();
  sampleWaitCheck?.clear?.();
  resultChart?.clear?.();
}
function clearFieldResultForDataChange() {
  if (activeRun) abortActiveRunSilently();
  S.field.res = null;
  S.field.pending = false;
  S.field.dataChanged = true;
  S.field.userRan = false;
  S.caseBuild = null;
  S.caseFileName = null;
  caseNote("", false);
  clearLastRun(lastRunStorage());
  lastRunBar?.hide?.();
  renderFieldDataChangedState();
  syncFirstRun();
}
function undoFieldAddedRow() {
  const entry = fieldRowUndo;
  if (!entry) return;
  clearFieldRowUndoTimer();
  fieldRowUndo = null;
  const obs = S.field.obs;
  removeAddedRow(obs, entry.row);
  clearFieldResultForDataChange();
  if (S.field.file) {
    S.field.file.check = entry.prevCheck;
    S.field.file.warnings = entry.prevWarnings;
    S.field.forecastDay = entry.prevForecastDay;
    storePendingFieldCheck(S.field.file.name, S.field.file.check,
      { observations: obs, warnings: entry.prevWarnings, forecast_day: S.field.forecastDay }, null, S.field.file.columns);
  }
  renderCh2();
  announce(ROW_UNDONE_ANNOUNCE);
  $("#add-row-btn")?.focus({ preventScroll: true });
}
function fieldFocusTarget(el) {
  if (!el || !el.dataset) return null;
  if (el.dataset.valueEdit != null) return { valueEdit: el.dataset.valueEdit };
  if (el.dataset.timeTry != null) return { timeTry: el.dataset.timeTry };
  if (el.dataset.del != null) return { del: el.dataset.del };
  if (el.dataset.i != null && el.dataset.k != null) return { i: el.dataset.i, k: el.dataset.k };
  if (el.id) return { id: el.id };
  return null;
}
function focusFieldAfterRender(info) {
  if (!info) return;
  let el = null;
  if (info.id != null) el = document.getElementById(info.id);
  else if (info.valueEdit != null) el = document.querySelector(`#obs-tbody [data-value-edit="${info.valueEdit}"]`);
  else if (info.timeTry != null) el = document.querySelector(`#obs-tbody [data-time-try="${info.timeTry}"]`);
  else if (info.del != null) el = document.querySelector(`#obs-tbody [data-del="${info.del}"]`);
  else if (info.i != null && info.k != null) el = document.querySelector(`#obs-tbody [data-i="${info.i}"][data-k="${info.k}"]`);
  if (el && el.focus) el.focus({ preventScroll: true });
}
function undoFieldEditedRow() {
  const entry = fieldRowUndo;
  if (!entry || entry.kind !== "edit") return;
  const idx = S.field.obs.indexOf(entry.row);
  clearFieldRowUndoTimer();
  fieldRowUndo = null;
  fieldValueEdit = null;
  fieldValueError = null;
  restoreEditedRow(entry.row, entry);
  clearFieldResultForDataChange();
  if (S.field.file) {
    S.field.file.check = entry.prevCheck;
    S.field.file.warnings = entry.prevWarnings;
    S.field.forecastDay = entry.prevForecastDay;
    if (entry.problemRows) {
      S.field.file.problemRows = entry.problemRows;
      S.field.file.problems = problemsFromFieldRows(entry.problemRows);
    }
    storePendingFieldCheck(S.field.file.name, S.field.file.check,
      { observations: S.field.obs, warnings: entry.prevWarnings, forecast_day: S.field.forecastDay }, null, S.field.file.columns);
  }
  renderCh2();
  announce(VALUE_UNDONE_ANNOUNCE);
  if (idx >= 0) $(`#obs-tbody [data-value-edit="${idx}"]`)?.focus({ preventScroll: true });
}
function undoFieldRow() {
  const entry = fieldRowUndo;
  if (!entry) return;
  if (entry.kind === "edit") undoFieldEditedRow();
  else undoFieldAddedRow();
}
function startFieldValueEdit(i) {
  const o = S.field.obs && S.field.obs[i];
  if (!o || o.sampled === false || S.field.obs.length > FIELD_EDITABLE_LIMIT) return;
  if (fieldValueEdit && fieldValueEdit.row === o) { $(`#obs-tbody [data-value-input="${i}"]`)?.focus({ preventScroll: true }); return; }
  fieldValueEdit = { row: o };
  fieldValueError = null;
  renderCh2();
  const inp = $(`#obs-tbody [data-value-input="${i}"]`);
  if (inp) { inp.focus({ preventScroll: true }); inp.select(); }
}
function cancelFieldValueEdit(i) {
  const o = S.field.obs && S.field.obs[i];
  if (!o || !fieldValueEdit || fieldValueEdit.row !== o) return;
  fieldValueEdit = null;
  fieldValueError = null;
  renderCh2();
  $(`#obs-tbody [data-value-edit="${i}"]`)?.focus({ preventScroll: true });
}
function showFieldTimeNote(i) {
  document.querySelectorAll("#obs-tbody .field-time-note").forEach((p) => { p.hidden = true; });
  const note = document.getElementById(`fi-time-note-${i + 1}`);
  if (note) note.hidden = false;
}
function commitFieldValueEdit(row, input, opts = {}) {
  const edit = fieldValueEdit;
  if (!edit || edit.row !== row || !input) return;
  const idx = S.field.obs.indexOf(row);
  if (idx < 0) return;
  const viaEnter = opts.via === "enter";
  const res = validateRowValue({ valueText: input.value, rowNumber: idx + 1, columns: S.field.file?.columns || null });
  if (!res.ok) {
    fieldValueError = { row, text: res.error };
    if (viaEnter) {
      const note = document.getElementById(`fi-value-note-${idx + 1}`);
      if (note) { note.textContent = res.error; note.hidden = false; }
      input.setAttribute("aria-invalid", "true");
      if (fieldValueEdit === edit) input.focus({ preventScroll: true });
      return;
    }
    fieldValueEdit = null;
    renderCh2();
    focusFieldAfterRender(opts.nextFocus);
    return;
  }
  const oldValue = row.value == null ? null : row.value;
  const oldDl = row.dl;
  if (res.value === oldValue && (res.dlOverride == null || res.dlOverride === oldDl)) {
    fieldValueEdit = null;
    fieldValueError = null;
    renderCh2();
    if (viaEnter) $(`#obs-tbody [data-value-edit="${idx}"]`)?.focus({ preventScroll: true });
    else focusFieldAfterRender(opts.nextFocus);
    return;
  }
  const prevCheck = S.field.file?.check ? JSON.parse(JSON.stringify(S.field.file.check)) : null;
  const prevWarnings = Array.isArray(S.field.file?.warnings) ? S.field.file.warnings.slice() : [];
  const prevForecastDay = S.field.forecastDay;
  const oldSource = row.source;
  const prevProblemRows = S.field.file && Array.isArray(S.field.file.problemRows) ? S.field.file.problemRows.map((r) => ({ ...r })) : null;
  applyEditedValue(row, res);
  const nextCheck = S.field.file ? (dataCheckAfterValueChange(prevCheck, S.field.obs, idx, res.valueText) || prevCheck) : null;
  const nextWarnings = fieldDataWarnings(S.field.obs);
  if (S.field.file) {
    S.field.file.check = nextCheck;
    S.field.file.warnings = nextWarnings;
    if (Array.isArray(S.field.file.problemRows)) {
      S.field.file.problemRows = S.field.file.problemRows.map((r) => (r && r.tableIndex === idx ? { ...r, value: res.valueText } : r));
      S.field.file.problems = problemsFromFieldRows(S.field.file.problemRows);
    }
    storePendingFieldCheck(S.field.file.name, nextCheck,
      { observations: S.field.obs, warnings: nextWarnings, forecast_day: S.field.forecastDay }, null, S.field.file.columns);
  }
  fieldValueEdit = null;
  fieldValueError = null;
  clearFieldResultForDataChange();
  fieldRowUndo = { kind: "edit", row, oldValue, oldDl, oldSource, prevCheck, prevWarnings, prevForecastDay };
  fieldRowUndo.problemRows = prevProblemRows;
  startFieldRowUndoTimer(fieldRowUndo);
  renderCh2();
  if (viaEnter) $(`#obs-tbody [data-value-edit="${idx}"]`)?.focus({ preventScroll: true });
  else focusFieldAfterRender(opts.nextFocus);
  announce(VALUE_CHANGED_ANNOUNCE);
}
function renderCh2() {
  if (activeRun) abortActiveRunSilently();
  syncExampleUi();
  const r = R(), body = $("#ch2-body");
  if (S.mode === "epa") {
    $("#ch2-title").textContent = "Real EPA measurements, deliberately sparse.";
    const cases = S.meta.epa_cases.map((c) => `<option value="${c.sheet}" ${c.sheet === S.epa.sheet ? "selected" : ""}>${c.sheet} · ${c.label}</option>`).join("");
    body.innerHTML = `
      <p>US EPA researchers soaked pipe segments in benzene-contaminated water and then measured how much came back out after repeated water changes (Haupert et al., 2023). The data are <b>public domain</b>. We give the model only the first days and keep the rest hidden, to test it the way a field investigation would work.</p>
      <div class="ctl"><label for="sheet">Pipe experiment</label><select id="sheet">${cases}</select></div>
      <div class="callout ok"><b>${r.observed_days.length} measured values in use</b> (days ${r.observed_days.join(", ")}). Day 27 is the hidden forecast target. Tick a day to add it; untick to remove it.</div>
      <div class="scroll-table"><table class="data" aria-label="EPA measured values"><thead><tr><th id="epa-h-use">use</th><th>day</th><th>stagnation before</th><th>measured mg/L</th><th></th></tr></thead><tbody>
      ${r.points.map((p, i) => { const prev = i ? r.days[i] - r.days[i - 1] : null; const hidden = p.role !== "observed" && !S.epa.showHoldout && !(p.role === "target" && r.qoi.measured != null);
        return `<tr class="${p.role === "observed" ? "is-obs" : p.role === "target" ? "is-target" : ""}"><td>${p.role === "target" ? "–" : `<input type="checkbox" data-day="${p.day}" ${p.role === "observed" ? "checked" : ""} aria-labelledby="epa-h-use epa-day-${p.day}">`}</td>
        <td id="epa-day-${p.day}"><span class="sr-only">day </span>${p.day}</td><td>${prev == null ? "end of soak" : prev + " d"}</td><td>${hidden ? "<span style='color:var(--ink-3)'>hidden</span>" : fmt(p.value)}</td>
        <td class="txt">${p.role === "target" ? "forecast target" : S.epa.revealed.includes(p.day) ? "revealed" : ""}</td></tr>`; }).join("")}
      </tbody></table></div>
      <p><label class="note"><input type="checkbox" id="show-hold" ${S.epa.showHoldout ? "checked" : ""}> Show held-out EPA measurements on the chart (they stay out of the model)</label></p>
      <p class="small">The dataset reports values as % of C₀. We convert them to mg/L using the paper's Table 1 fitted C₀ (${r.case.C0} mg/L). Pipe geometry (${r.case.inner_radius_cm} cm inner radius, ${r.case.wall_cm} cm wall) is measured, from the paper's SI Table S1. The ${r.diagnostics.dl} mg/L detection limit is an assumption.</p>`;
    $("#sheet").onchange = (e) => { S.epa.sheet = e.target.value; S.epa.observed = [0, 1, 2, 3]; S.epa.revealed = []; S.hist = 0; $("#reveal-out").innerHTML = ""; refresh(); };
    body.querySelectorAll("input[data-day]").forEach((cb) => (cb.onchange = () => {
      const d = +cb.dataset.day; S.epa.observed = cb.checked ? [...S.epa.observed, d] : S.epa.observed.filter((x) => x !== d);
      if (!S.epa.observed.length) { cb.checked = true; S.epa.observed = [d]; toast("Keep at least one measurement.", true); return; }
      refresh();
    }));
    $("#show-hold").onchange = (e) => { S.epa.showHoldout = e.target.checked; renderCh2(); drawEvidence(); };
  } else if (S.mode === "custom") {
    renderCustomCh2(body);
  } else {
    $("#ch2-title").textContent = "A simulated service line you can edit.";
    const fieldWaitMsg = sampleWaitProblem(S.field.waitHours) || sampleWaitWarning(S.field.waitHours);
    const fieldDay = +S.field.forecastDay || FIELD_FORECAST_DEFAULT;
    body.innerHTML = `
      <div class="callout"><b>Simulated site.</b> No real field dataset is public. The default results are generated from a hidden synthetic history plus lab noise, and they are labelled simulated. Type over them with your own lab results to use real data.</div>
      <div class="field-file-bar"><button class="btn" id="field-file-load" type="button">Load field data file</button><button class="btn" id="field-many-load" type="button">RUN MANY FILES</button><input type="file" id="field-file" accept=".csv,.txt,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" hidden aria-label="Load field data file"><input type="file" id="field-many-files" accept=".csv,.txt,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" hidden multiple aria-label="Run many field data files"><label class="small" for="field-date-order">Dates:</label><select id="field-date-order" aria-label="Date order"><option value="">Not chosen</option><option value="day">Dates are day first</option><option value="month">Dates are month first</option></select><span class="small field-file-hint">CSV, TXT or XLSX columns: day, value (µg/L). Optional: stagnation_hours, detection_limit. XLSX reads the first sheet. Drop a file on this bar.</span></div>
      <div id="field-file-host">${fieldFileHtml(S.field.file)}</div>
      <div id="field-many-host"></div>
      <p>Each test means: flush on day <i>t</i>, let the water stand for the stagnation time, then send the first draw to the lab. Leave the value blank for a non-detect. It is treated as censored below the detection limit, not as zero.</p>
      ${S.field.obs.length > FIELD_EDITABLE_LIMIT ? `<p class="small field-readonly-note" id="field-readonly-note">Long record: all ${fieldCountText(S.field.obs.length)} rows are shown read-only so the page stays quick. Press Run analysis to run all rows.</p>` : ""}
      <div class="field-limits" id="field-limits" role="group" aria-labelledby="field-limits-h">
        <span class="field-limits-title" id="field-limits-h">Detection limits</span>
        <span class="field-limits-value" id="field-limits-value">${esc(fieldLimitsValueText())}</span>
        <label class="field-limits-unit" for="field-dl-unit">Unit <select id="field-dl-unit" aria-describedby="field-dl-note"><option value="ug/L" ${S.field.limitUnit === "ug/L" ? "selected" : ""}>µg/L</option><option value="mg/L" ${S.field.limitUnit === "mg/L" ? "selected" : ""}>mg/L</option></select></label>
        <span class="small field-dl-note" id="field-dl-note">Data is in µg/L. The limit can be entered in mg/L.</span>
        <label class="field-limits-unit" for="field-data-unit">Data unit <select id="field-data-unit" aria-describedby="field-data-unit-note"><option value="ug/L" ${S.field.dataUnit === "ug/L" ? "selected" : ""}>µg/L</option><option value="mg/L" ${S.field.dataUnit === "mg/L" ? "selected" : ""}>mg/L</option></select></label>
        <span class="small field-data-unit-note" id="field-data-unit-note">Values are read in this unit and changed to µg/L.</span>
      </div>
      ${(exampleNoticeShown() || sampleNoticeShown()) ? `<div class="example-banner" id="example-banner" role="note" aria-label="Sample data notice"><p class="example-line" id="example-line">${esc(sampleNoticeShown() ? SAMPLE_FILE_LINE : EXAMPLE_LINE)}</p><button class="btn example-load-own" id="example-load-own" type="button">${esc(EXAMPLE_OWN_TEXT)}</button></div>` : ""}
      ${S.field.file && S.field.dataUnit === "mg/L" ? `<p class="small" id="field-data-unit-conversion">Your file is in mg/L. Values were changed to µg/L.</p>` : ""}
      ${S.field.file && S.field.dataUnit === "mg/L" && maxFieldObsValue() < 0.001 ? `<p class="small" id="field-data-unit-warn">These values look very small for mg/L. Check the unit.</p>` : ""}
      <div class="x-scroll"><table class="data" id="obs-table" aria-label="Field observations"><thead><tr><th id="fi-h-start">flush day</th><th id="fi-h-tau">stagnation</th><th id="fi-h-sampled">sampled</th><th id="fi-h-value">µg/L</th><th id="fi-h-dl">DL</th><th id="fi-h-source">source</th><th><span class="sr-only">remove</span></th></tr></thead><tbody id="obs-tbody"></tbody></table></div>
      <div id="data-problems-host">${dataProblemsHtml(S.field.file?.problems || [], { rowsCount: Math.max(Array.isArray(S.field.file?.problemRows) ? S.field.file.problemRows.length : 0, Number(S.field.file?.check?.rows_read) || 0) })}</div>
      <label class="confirm"><input type="checkbox" id="flushlog" ${S.field.flushLogOk ? "checked" : ""}> Every flush since day 0 is entered above, including flushes that were not sampled (untick "sampled" for those).</label>
      ${S.field.flushLogOk ? "" : `<div class="callout warn" role="alert"><b>Flush log not confirmed: forecasts are provisional.</b> An omitted flush changes the wall inventory and can hide a model mismatch.</div>`}
      <p><button class="btn" id="add-obs">+ Add measurement</button> <button class="btn primary" id="rerun">Run analysis</button> <button class="btn" id="reset-obs">Reset to simulated defaults</button></p>
      <div class="ctl"><label for="geom">Pipe</label><select id="geom">${Object.entries(S.meta.geometry_presets).map(([k, v]) => `<option value="${k}" ${k === S.field.geometry ? "selected" : ""}>${k} · r ${v[0]} cm, wall ${v[1]} cm</option>`).join("")}</select></div>
      <div class="ctl"><label for="objective">What to focus on</label><select id="objective">${[["qoi_var", `Narrow the day-${fieldDay} rebound forecast`], ["exceed", `Would the day-${fieldDay} first draw exceed the threshold? (modelled)`], ["history_var", "Pin down the exposure concentration and duration"], ["eig", "Learn the most about the whole history"]].map(([k, l]) => `<option value="${k}" ${S.field.objective === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div class="ctl"><label for="thr">Threshold</label><select id="thr"><option value="5" ${S.field.threshold == 5 ? "selected" : ""}>5 µg/L · US federal MCL</option><option value="1" ${S.field.threshold == 1 ? "selected" : ""}>1 µg/L · California MCL</option></select></div>
      <div class="ctl"><label for="field-wait">${SAMPLE_WAIT_LABEL}</label><div class="inline"><input type="number" id="field-wait" min="1" max="2000" step="1" inputmode="numeric" value="${esc(S.field.waitHours)}"><span class="unit">hours</span></div></div>
      <p class="small">Default: 72 hours. This is the target wait for the forecast first draw, starting on day ${fieldDay}. Enter a whole number of hours from 1 to 2000. Waits above 168 hours show a warning.</p>
      <div id="field-wait-warn" class="callout warn" role="status" aria-label="Sample wait warning"${fieldWaitMsg ? "" : " hidden"}>${esc(fieldWaitMsg)}</div>
      <p class="small">Pipe geometry is from the paper's SI Table S1 (measured lab pipes). Between flushes the line is assumed stagnant, the condition the physics was validated for. The 0.5 µg/L detection limit is an assumption; no source states one. Tests may not overlap and must finish by day ${fieldDay}.</p>`;
    decorateGlossaryLinks(body);
    const problemsHost = body.querySelector("#data-problems-host");
    if (problemsHost) {
      problemsHost.addEventListener("click", (ev) => {
        const exportBtn = ev.target && ev.target.closest ? ev.target.closest("#data-problems-export") : null;
        if (exportBtn) {
          ev.preventDefault();
          const file = S.field.file;
          if (!file || !Array.isArray(file.problems) || !file.problems.length) return;
          const csv = problemsCsv(file.problems);
          const name = problemsCsvName(new Date());
          download(new Blob([csv], { type: "text/csv;charset=utf-8" }), name);
          toast(`Problem rows exported: ${name}`);
          return;
        }
        const fixBtn = ev.target && ev.target.closest ? ev.target.closest("[data-problem-fix]") : null;
        if (fixBtn) {
          ev.preventDefault();
          const idx = Number(fixBtn.dataset.problemFix);
          if (Number.isInteger(idx) && idx >= 0) startFieldValueEdit(idx);
        }
      });
    }
    clearTimeout(fieldRowsTimer);
    const fieldToken = ++fieldRowsToken;
    const obsBody = body.querySelector("#obs-tbody");
    renderFieldRows(obsBody, S.field.obs, fieldToken);
    const dlUnitSelect = body.querySelector("#field-dl-unit");
    if (dlUnitSelect) dlUnitSelect.onchange = (e) => {
      S.field.limitUnit = e.target.value === "mg/L" ? "mg/L" : "ug/L";
      fieldLimitError = null;
      if (S.field.file && S.field.file.check) {
        storePendingFieldCheck(S.field.file.name, S.field.file.check,
          { observations: S.field.obs, warnings: S.field.file.warnings, forecast_day: S.field.forecastDay }, null, S.field.file.columns);
      }
      renderCh2();
      methodsNote?.refresh();
      const sel = $("#field-dl-unit"); if (sel) sel.focus({ preventScroll: true });
      announce(`Detection limit unit: ${fieldLimitUnitLabel(S.field.limitUnit)}. Data stays in µg/L.`);
    };
    const dataUnitSelect = body.querySelector("#field-data-unit");
    if (dataUnitSelect) dataUnitSelect.onchange = (e) => {
      S.field.dataUnit = e.target.value === "mg/L" ? "mg/L" : "ug/L";
      if (S.field.file && S.field.file.check) {
        storePendingFieldCheck(S.field.file.name, S.field.file.check,
          { observations: S.field.obs, warnings: S.field.file.warnings, forecast_day: S.field.forecastDay }, null, S.field.file.columns);
      }
      renderCh2();
      methodsNote?.refresh();
      const sel = $("#field-data-unit"); if (sel) sel.focus({ preventScroll: true });
      announce(`Data unit: ${S.field.dataUnit === "mg/L" ? "mg/L" : "µg/L"}.`);
    };
    const manyBtn = body.querySelector("#field-many-load");
    const manyInput = body.querySelector("#field-many-files");
    if (manyBtn && manyInput) {
      manyBtn.onclick = () => { manyInput.value = ""; manyInput.click(); };
      manyInput.onchange = async (e) => {
        const files = e.target.files ? Array.from(e.target.files) : [];
        e.target.value = "";
        if (files.length) await runManyFieldFiles(files);
      };
    }
    const obsTable = body.querySelector("#obs-table");
    if (obsTable) {
      obsTable.onchange = (ev) => {
        const el = ev.target && ev.target.closest ? ev.target.closest("[data-k]") : null;
        if (!el) return;
        const o = S.field.obs[+el.dataset.i], k = el.dataset.k;
        if (!o) return;
        if (k === "sampled") { o.sampled = el.checked; o.source = "user"; renderCh2(); return; }
        if (k === "dl") { commitFieldDlEdit(o, +el.dataset.i, el); return; }
        o[k] = +el.value;
        o.source = "user";
      };
      obsTable.onclick = (ev) => {
        const undoBtn = ev.target && ev.target.closest ? ev.target.closest("[data-row-undo]") : null;
        if (undoBtn) { ev.preventDefault(); undoFieldRow(); return; }
        const valueBtn = ev.target && ev.target.closest ? ev.target.closest("[data-value-edit]") : null;
        if (valueBtn) { ev.preventDefault(); startFieldValueEdit(+valueBtn.dataset.valueEdit); return; }
        const timeBtn = ev.target && ev.target.closest ? ev.target.closest("[data-time-try]") : null;
        if (timeBtn) { ev.preventDefault(); showFieldTimeNote(+timeBtn.dataset.timeTry); announce(ROW_TIME_READONLY_LINE); return; }
        const b = ev.target && ev.target.closest ? ev.target.closest("[data-del]") : null;
        if (!b) return;
        if (S.field.obs.length <= 1) return toast("Keep at least one measurement.", true);
        S.field.obs.splice(+b.dataset.del, 1); refresh();
      };
      obsTable.addEventListener("keydown", (ev) => {
        const inp = ev.target && ev.target.closest ? ev.target.closest("[data-value-input]") : null;
        if (!inp) return;
        const i = +inp.dataset.valueInput, row = S.field.obs[i];
        if (!row) return;
        if (ev.key === "Enter") { ev.preventDefault(); commitFieldValueEdit(row, inp, { via: "enter" }); }
        else if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); cancelFieldValueEdit(i); }
      });
      obsTable.addEventListener("focusout", (ev) => {
        const inp = ev.target && ev.target.closest ? ev.target.closest("[data-value-input]") : null;
        if (!inp) return;
        const i = +inp.dataset.valueInput, row = S.field.obs[i];
        if (!row || !fieldValueEdit || fieldValueEdit.row !== row) return;
        commitFieldValueEdit(row, inp, { via: "blur", nextFocus: fieldFocusTarget(ev.relatedTarget) });
      });
    }
    $("#add-obs").onclick = () => { const lastO = S.field.obs.at(-1); S.field.obs.push({ t_start: Math.min(54, Math.ceil((lastO ? lastO.t_start + lastO.tau : 0) + 1)), tau: 1, value: null, dl: 0.5, source: "user" }); renderCh2(); };
    $("#rerun").onclick = () => {
      const line = S.field.file?.startLine || "";
      if (S.field.file) S.field.file.startLine = "";
      return refresh(null, line ? { startLine: line } : {});
    };
    $("#flushlog").onchange = (e) => { S.field.flushLogOk = e.target.checked; renderCh2(); };
    $("#reset-obs").onclick = () => { resetFieldRowUndo(); S.field.dataChanged = false; S.field.obs = structuredClone(S.meta.field_default_observations); S.field.waitHours = String(SAMPLE_WAIT_DEFAULT); S.field.forecastDay = String(FIELD_FORECAST_DEFAULT); S.field.limitUnit = "ug/L"; S.field.file = null; S.caseFileName = null; clearDataCheck(lastRunStorage()); refresh(); };
    $("#objective").onchange = (e) => { S.field.objective = e.target.value; refresh(); };
    $("#geom").onchange = (e) => { S.field.geometry = e.target.value; S.frameCache.clear(); refresh(); };
    $("#thr").onchange = (e) => { S.field.threshold = +e.target.value; refresh(); };
    const fieldFileInput = $("#field-file");
    const exampleOwn = $("#example-load-own");
    if (exampleOwn) exampleOwn.onclick = () => { if (fieldFileInput) { fieldFileInput.value = ""; fieldFileInput.click(); } };
    const sampleOwn = $("#sample-load-own");
    if (sampleOwn) sampleOwn.onclick = () => { if (fieldFileInput) { fieldFileInput.value = ""; fieldFileInput.click(); } };
    $("#field-file-load").onclick = () => { if (fieldFileInput) { fieldFileInput.value = ""; fieldFileInput.click(); } };
    const fieldDateOrder = $("#field-date-order");
    if (fieldDateOrder) { fieldDateOrder.value = S.field.dateOrder || ""; fieldDateOrder.onchange = (e) => { S.field.dateOrder = e.target.value || null; }; }
    async function loadFieldXlsxFile(f, prevWasExample, failCheck) {
      if (f.size > FIELD_FILE_MAX_BYTES) return failCheck("Field data file too large (limit 900 kB).", "The file is too large.");
      const started = (typeof performance !== "undefined" && performance.now ? performance.now() : Date.now());
      let bytes;
      try { bytes = await f.arrayBuffer(); }
      catch { return failCheck("Could not read " + f.name + ".", "The file could not be read."); }
      let parsed;
      try {
        busy(true);
        const resp = await fetch(FIELD_XLSX_URL, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: bytes });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || resp.statusText));
        parsed = data;
      } catch (err) {
        if (S.mode !== "field") return;
        const detail = err && err.message ? err.message : "unknown error";
        const oldMsg = "Field data file not loaded: " + detail;
        return failCheck(oldMsg, detail, null);
      } finally { busy(false); }
      if (S.mode !== "field") return;
      const elapsed = (((typeof performance !== "undefined" && performance.now ? performance.now() : Date.now()) - started) / 1000);
      const check = dataCheckFromParse(f.name, parsed, elapsed);
      if (!check || check.ok !== true) {
        const detail = check && check.detail ? check.detail : "The file could not be read.";
        return failCheck("Field data file not loaded: " + detail, detail, null);
      }
      const warnings = Array.isArray(parsed.warnings) ? parsed.warnings : [];
      const columns = parsed.columns && typeof parsed.columns === "object"
        ? { day: String(parsed.columns.day || "day"), value: String(parsed.columns.value || "value") }
        : { day: "day", value: "value" };
      const __duFactor = S.field.dataUnit === "mg/L" ? 1000 : 1;
      S.field.obs = (parsed.observations || []).map((o) => {
        if (__duFactor === 1) return { ...o };
        const own = !!(parsed.has_own_limits);
        return {
          ...o,
          value: o.value == null ? null : Number((+o.value * __duFactor).toPrecision(12)),
          dl: (own || o.value != null) ? o.dl : (o.dl == null ? null : Number((+o.dl * __duFactor).toPrecision(12))),
        };
      });
      S.field.forecastDay = String(parsed.forecast_day ?? FIELD_FORECAST_DEFAULT);
      S.field.file = { name: f.name, warnings, check, columns, problems: [], problemRows: [] };
      S.field.file.has_own_limits = !!(parsed.has_own_limits || check.has_own_limits);
      S.field.file.own_limit_min = parsed.own_limit_min != null ? parsed.own_limit_min : check.own_limit_min;
      S.field.file.own_limit_max = parsed.own_limit_max != null ? parsed.own_limit_max : check.own_limit_max;
      S.caseFileName = null;
      if (prevWasExample) clearFieldResultForDataChange();
      storePendingFieldCheck(f.name, check, { ...parsed, warnings }, null, columns);
      renderCh2();
      const fileName = f.name;
      const line = warningAnnouncement(fileName, warnings);
      S.field.file.startLine = line;
      const checkLine = dataCheckAnnouncement(check);
      announce(line ? `${checkLine} ${line}` : checkLine);
      announceCutCheck(check);
      const sheetText = check.sheet ? ` on sheet ${check.sheet}` : "";
      toast(`Loaded ${parsed.n_used ?? S.field.obs.length} measurement${(parsed.n_used ?? S.field.obs.length) === 1 ? "" : "s"} from ${fileName}${sheetText}`);
      $("#field-file-load")?.focus({ preventScroll: true });
    }
    if (fieldFileInput) fieldFileInput.onchange = async (e) => {
      const f = e.target.files && e.target.files[0]; e.target.value = ""; if (!f) return;
      resetFieldRowUndo();
      const prevWasExample = !!(S.field.file && S.field.file.example === true);
      const failCheck = (oldMsg, detail, scanResult = null) => {
        const wasExample = !!(S.field.file && S.field.file.example === true);
        const check = dataCheckError(f.name, detail);
        S.field.file = { name: f.name, error: oldMsg, warnings: [], check };
        const problemScan = scanResult && Array.isArray(scanResult.problems) ? scanResult.problems : [];
        if (problemScan.length) {
          if (Array.isArray(scanResult.drafts) && scanResult.drafts.length) {
            S.field.obs = scanResult.drafts.map((o) => ({ ...o }));
            const mapped = assignProblemTableIndexes(problemScan, scanResult.rows, S.field.obs, true);
            S.field.file.problems = mapped.problems;
            S.field.file.problemRows = mapped.rows;
          } else {
            S.field.file.problems = problemScan.map((p) => ({ ...p, tableIndex: null }));
            S.field.file.problemRows = [];
          }
        }
        if (wasExample && !(scanResult && Array.isArray(scanResult.drafts) && scanResult.drafts.length)) {
          S.field.obs = structuredClone(S.meta.field_default_observations);
          S.field.forecastDay = String(FIELD_FORECAST_DEFAULT);
        }
        storePendingFieldCheck(f.name, check, null, oldMsg);
        renderCh2();
        announce(dataCheckAnnouncement(check));
        toast(oldMsg, true);
        $("#field-file-load")?.focus({ preventScroll: true });
      };
      if (/\.xlsx$/i.test(f.name || "")) return loadFieldXlsxFile(f, prevWasExample, failCheck);
      if (f.size > FIELD_FILE_MAX_BYTES) return failCheck("Field data file too large (limit 900 kB).", "The file is too large.");
      const started = (typeof performance !== "undefined" && performance.now ? performance.now() : Date.now());
      let text;
      try { text = await f.text(); } catch { return failCheck("Could not read " + f.name + ".", "The file could not be read."); }
      if (S.mode !== "field") return;
      const scan = scanFieldProblems(text);
      const headerLine = fieldHeaderLine(text);
      if (!headerLine) {
        const oldMsg = "Field data file not loaded: " + (!text.trim() ? "The field data file is empty." : "The field data file has no rows.");
        return failCheck(oldMsg, "The file could not be read.", scan);
      }
      const miss = missingFieldColumns(text);
      if (miss.length) {
        const oldMsg = `Field data file not loaded: Line ${headerLine}: the header must include ${miss.join(", ")} (optional: stagnation_hours, detection_limit).`;
        return failCheck(oldMsg, missingColumnsLine(miss), scan);
      }
      let parsed;
      try { parsed = await api(FIELD_FILE_URL, { text, date_order: S.field.dateOrder }); }
      catch (err) {
        if (S.mode !== "field") return;
        const oldMsg = "Field data file not loaded: " + (err && err.message ? err.message : "unknown error");
        return failCheck(oldMsg, "The file could not be read.", scan);
      }
      if (S.mode !== "field") return;
      const elapsed = (((typeof performance !== "undefined" && performance.now ? performance.now() : Date.now()) - started) / 1000);
      const check = dataCheckFromParse(f.name, parsed, elapsed);
      if (!check || check.ok !== true) {
        const detail = check && check.detail ? check.detail : "The file could not be read.";
        return failCheck("Field data file not loaded: " + detail, detail, scan);
      }
      const warnings = Array.isArray(parsed.warnings) ? parsed.warnings : [];
      const columns = fieldColumnNames(text);
      const __duFactor2 = S.field.dataUnit === "mg/L" ? 1000 : 1;
      S.field.obs = (parsed.observations || []).map((o) => {
        if (__duFactor2 === 1) return { ...o };
        const own = !!(parsed.has_own_limits);
        return {
          ...o,
          value: o.value == null ? null : Number((+o.value * __duFactor2).toPrecision(12)),
          dl: (own || o.value != null) ? o.dl : (o.dl == null ? null : Number((+o.dl * __duFactor2).toPrecision(12))),
        };
      });
      S.field.forecastDay = String(parsed.forecast_day ?? FIELD_FORECAST_DEFAULT);
      S.field.file = { name: f.name, warnings, check, columns };
      S.field.file.has_own_limits = !!(parsed.has_own_limits || check.has_own_limits);
      S.field.file.own_limit_min = parsed.own_limit_min != null ? parsed.own_limit_min : check.own_limit_min;
      S.field.file.own_limit_max = parsed.own_limit_max != null ? parsed.own_limit_max : check.own_limit_max;
      S.caseFileName = null;
      const mapped = assignProblemTableIndexes(scan.problems, scan.rows, S.field.obs, false);
      S.field.file.problems = mapped.problems;
      S.field.file.problemRows = mapped.rows;
      if (prevWasExample) clearFieldResultForDataChange();
      storePendingFieldCheck(f.name, check, { ...parsed, warnings }, null, columns);
      renderCh2();
      const line = warningAnnouncement(f.name, warnings);
      S.field.file.startLine = line;
      const checkLine = dataCheckAnnouncement(check);
      // One announcement when the block appears; the warning line stays part of it when present.
      announce(line ? `${checkLine} ${line}` : checkLine);
      announceCutCheck(check);
      toast(`Loaded ${parsed.n_used ?? S.field.obs.length} measurement${(parsed.n_used ?? S.field.obs.length) === 1 ? "" : "s"} from ${f.name}`);
      $("#field-file-load")?.focus({ preventScroll: true });
      // The block is read-only: no run starts here. The worker checks the file and then presses Recompute.
    };
    body.querySelector("#data-check-clear")?.addEventListener("click", () => {
      if (!S.field.file) return;
      resetFieldRowUndo();
      const wasExample = S.field.file.example === true;
      S.field.file = null;
      if (wasExample) {
        S.field.obs = structuredClone(S.meta.field_default_observations);
        S.field.forecastDay = String(FIELD_FORECAST_DEFAULT);
        S.field.waitHours = String(SAMPLE_WAIT_DEFAULT);
        S.field.limitUnit = "ug/L";
        clearFieldResultForDataChange();
      }
      clearDataCheck(lastRunStorage());
      renderCh2();
      announce(DATA_CHECK_CLEAR_ANNOUNCE);
      $("#field-file-load")?.focus({ preventScroll: true });
    });
    const fileBar = body.querySelector(".field-file-bar");
    if (fileBar && fieldFileInput) {
      fileBar.addEventListener("dragover", (e) => { e.preventDefault(); });
      fileBar.addEventListener("drop", (e) => {
        e.preventDefault();
        const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
        if (!file) return;
        try {
          const dt = new DataTransfer();
          dt.items.add(file);
          fieldFileInput.files = dt.files;
          fieldFileInput.dispatchEvent(new Event("change"));
        } catch {}
      });
    }
    const fw = $("#field-wait");
    const fieldWaitMessage = () => {
      const problem = sampleWaitProblem(S.field.waitHours);
      const msg = problem || sampleWaitWarning(S.field.waitHours), el = $("#field-wait-warn");
      if (el) { el.textContent = msg; el.hidden = !msg; }
      fw?.classList.toggle("bad", !!problem);
      return problem;
    };
    fw.oninput = (e) => { S.field.waitHours = e.target.value.trim(); fieldWaitMessage(); };
    fw.onchange = () => { const p = fieldWaitMessage(); if (p) { announce(p); toast(p, true); return; } refresh(); };

    const addBtn = body.querySelector("#add-row-btn");
    const addForm = body.querySelector("#field-add-row-form");
    const addNotice = body.querySelector("#field-add-row-notice");
    const addDay = body.querySelector("#field-add-day");
    const addValue = body.querySelector("#field-add-value");
    const addDayErr = body.querySelector("#field-add-day-error");
    const addValueErr = body.querySelector("#field-add-value-error");
    const setAddFieldError = (input, p, text) => {
      if (p) { p.textContent = text || ""; p.hidden = !text; }
      if (input) {
        if (text) input.setAttribute("aria-invalid", "true");
        else input.removeAttribute("aria-invalid");
      }
    };
    const closeAddForm = (restoreFocus = true) => {
      if (addForm) addForm.hidden = true;
      if (addDay) addDay.value = "";
      if (addValue) addValue.value = "";
      setAddFieldError(addDay, addDayErr, "");
      setAddFieldError(addValue, addValueErr, "");
      if (restoreFocus) addBtn?.focus({ preventScroll: true });
    };
    const showAddRefusal = (line) => {
      if (addForm) addForm.hidden = true;
      if (addNotice) { addNotice.textContent = line || ""; addNotice.hidden = !line; }
    };
    const submitAddForm = () => {
      if (!S.field.file) return;
      const refusal = addRowRefusal(S.field.file.check, S.field.obs.length);
      if (refusal) { showAddRefusal(refusal); return; }
      const fields = validateAddRow({
        dayText: addDay ? addDay.value : "", valueText: addValue ? addValue.value : "",
        observations: S.field.obs, columns: S.field.file.columns,
      });
      setAddFieldError(addDay, addDayErr, fields.errors.day);
      setAddFieldError(addValue, addValueErr, fields.errors.value);
      if (!fields.ok) {
        (fields.errors.day ? addDay : addValue)?.focus({ preventScroll: true });
        return;
      }
      const prevCheck = S.field.file.check ? JSON.parse(JSON.stringify(S.field.file.check)) : null;
      const prevWarnings = Array.isArray(S.field.file.warnings) ? S.field.file.warnings.slice() : [];
      const prevForecastDay = S.field.forecastDay;
      const obs = S.field.obs;
      const row = fields.row;
      obs.push(row);
      obs.sort((a, b) => Number(a.t_start) - Number(b.t_start));
      const nextCheck = dataCheckAfterAdd(prevCheck, obs) || prevCheck;
      const nextWarnings = fieldDataWarnings(obs);
      S.field.file.check = nextCheck;
      S.field.file.warnings = nextWarnings;
      const maxEnd = Math.max(...obs.map((o) => Number(o.t_start) + (Number.isFinite(Number(o.tau)) && Number(o.tau) > 0 ? Number(o.tau) : 3)));
      const nextForecast = Math.min(365, Math.max(FIELD_FORECAST_DEFAULT, Math.ceil(maxEnd + 6 - 1e-9)));
      S.field.forecastDay = String(nextForecast);
      clearFieldResultForDataChange();
      fieldRowUndo = { row, prevCheck, prevWarnings, prevForecastDay };
      startFieldRowUndoTimer(fieldRowUndo);
      storePendingFieldCheck(S.field.file.name, nextCheck,
        { observations: obs, warnings: nextWarnings, forecast_day: S.field.forecastDay }, null, S.field.file.columns);
      renderCh2();
      $("#add-row-btn")?.focus({ preventScroll: true });
      announce(ROW_ADDED_ANNOUNCE);
    };
    addBtn?.addEventListener("click", () => {
      if (!S.field.file) return;
      const refusal = addRowRefusal(S.field.file.check, S.field.obs.length);
      if (refusal) { showAddRefusal(refusal); return; }
      if (addNotice) { addNotice.textContent = ""; addNotice.hidden = true; }
      setAddFieldError(addDay, addDayErr, "");
      setAddFieldError(addValue, addValueErr, "");
      if (addForm) addForm.hidden = false;
      if (addDay) { addDay.value = ""; addDay.focus({ preventScroll: true }); }
      if (addValue) addValue.value = "";
    });
    addForm?.addEventListener("submit", (e) => { e.preventDefault(); submitAddForm(); });
    addForm?.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { e.preventDefault(); if (e.stopPropagation) e.stopPropagation(); closeAddForm(true); }
      else if (e.key === "Enter" && e.target && e.target.tagName === "INPUT") { e.preventDefault(); submitAddForm(); }
    });
    body.querySelector("#field-add-cancel")?.addEventListener("click", () => closeAddForm(true));
  }
  syncFirstRun();
}

// ------------------------------------------------------------------ custom investigation (user data)
// Rows are kept exactly as the user typed them, in the user's units; the backend converts and validates.
// Every value the user enters is labelled as theirs; everything computed from it is labelled simulated.
const UNIT_LABEL = (u) => (u === "mg/L" ? "mg/L" : "µg/L");
function sampleWaitProblem(hours) {
  const raw = String(hours ?? "").trim(), h = raw === "" ? NaN : +raw;
  return raw === "" || !Number.isInteger(h) || h < 1 || h > SAMPLE_WAIT_MAX
    ? `${SAMPLE_WAIT_LABEL} must be a whole number of hours from 1 to 2000.`
    : "";
}
function sampleWaitWarning(hours) {
  const raw = String(hours ?? "").trim(), h = raw === "" ? NaN : +raw;
  return Number.isInteger(h) && h > SAMPLE_WAIT_WARN_ABOVE && h <= SAMPLE_WAIT_MAX
    ? SAMPLE_WAIT_WARNING
    : "";
}
function parseResult(v) {
  v = String(v ?? "").trim();
  if (v === "") return { empty: true };
  if (/^(nd|n\.d\.|bdl)$/i.test(v)) return { nd: true };
  if (v.startsWith("<")) { const x = +v.slice(1).trim(); return isFinite(x) && x > 0 ? { nd: true, lt: x } : { err: true }; }
  const x = +v;
  return isFinite(x) && x >= 0 ? { value: x } : { err: true };
}
function customProblems() {
  const C = S.custom, L = S.meta.custom.limits, P = [];
  const geo = [["ra", "inner radius", "Inner radius", L.inner_radius_cm], ["wall", "wall thickness", "Wall thickness", L.wall_cm]];
  geo.forEach(([k, lab, Lab, [lo, hi]]) => {
    const raw = C[k], v = raw === "" || raw == null ? NaN : +raw;
    if (raw === "" || raw == null || !isFinite(v)) P.push(`Enter the ${lab} (${lo}–${hi} cm).`);
    else if (v < lo || v > hi) P.push(`${Lab} must be between ${lo} and ${hi} cm.`);
  });
  const d = C.forecastDay === "" ? NaN : +C.forecastDay;
  if (C.forecastDay === "" || !Number.isInteger(d) || d < 1 || d > 365) P.push("The forecast day must be a whole day from 1 to 365.");
  const waitProblem = sampleWaitProblem(C.waitHours);
  if (waitProblem) P.push(waitProblem);
  const b = C.budget === "" ? NaN : +C.budget;
  if (C.budget === "" || !Number.isInteger(b) || b < 0 || b > 10) P.push("Lab budget must be a whole number from 0 to 10.");
  if (!C.obs.length) P.push("Add at least one row, or import a CSV.");
  else if (!C.obs.some((o) => o.sampled)) P.push("At least one row must have a lab result (sampled).");
  const u = UNIT_LABEL(C.units), fac = C.units === "mg/L" ? 1000 : 1;
  const range = S.meta.custom.dl_range_ugL || [1e-6, S.meta.custom.solubility_ugL || 1.79e6];
  const dlMin = range[0] / fac, dlMax = range[1] / fac;
  const vMax = (S.meta.custom.solubility_ugL || 1.79e6) / fac;
  const timed = [];
  C.obs.forEach((o, i) => {
    const n = i + 1;
    const a = o.t_start === "" ? NaN : +o.t_start, h = o.hours === "" ? NaN : +o.hours;
    const aOk = isFinite(a) && a >= 0 && a <= 365, hOk = isFinite(h) && h > 0 && h <= 720;
    if (!aOk) P.push(o.t_start === "" || !isFinite(a) ? `Row ${n}: enter the flush day (0–365).` : `Row ${n}: the flush day must be between 0 and 365 days.`);
    if (!hOk) P.push(o.hours === "" || !isFinite(h) ? `Row ${n}: enter the stagnation time in hours (more than 0, at most 720).` : `Row ${n}: stagnation must be more than 0 and at most 720 hours.`);
    if (aOk && hOk) {
      timed.push({ n, a, tau: h / 24 });
      if (Number.isInteger(d) && d >= 1 && d <= 365 && a + h / 24 > d + 1e-9) P.push(`Row ${n}: this test ends after the forecast day (${d}); move the forecast day later.`);
    }
    if (!o.sampled) return;
    const pr = parseResult(o.result);
    if (pr.empty) P.push(`Row ${n}: enter the lab result, or ND for a non-detect.`);
    else if (pr.err) P.push(`Row ${n}: the result must be a number, ND or <DL.`);
    else if (pr.value != null && pr.value > vMax) P.push(`Row ${n}: the result ${fmt(pr.value, 4)} ${u} is above the solubility of benzene in water (at most ${fmt(vMax, 3)} ${u}). Check the units.`);
    const explicitDl = !(o.dl === "" || o.dl == null);
    const dl = explicitDl ? +o.dl : pr.lt;
    if (dl == null || !isFinite(dl) || !(dl > 0)) P.push(`Row ${n}: the detection limit must be a positive number (for example 0.5).`);
    else if (dl < dlMin || dl > dlMax) P.push(`Row ${n}: the detection limit must be between ${fmt(dlMin, 3)} and ${fmt(dlMax, 3)} ${u}. Check the units.`);
    else if (pr.lt != null && Math.abs(pr.lt - dl) > 1e-9 * Math.max(1, dl)) P.push(`Row ${n}: "<${pr.lt}" disagrees with the detection limit ${dl}.`);
  });
  timed.forEach((cur, idx) => {
    const prev = timed[idx - 1]; if (!prev) return;
    if (cur.a < prev.a - 1e-9) P.push(`Row ${cur.n} starts on day ${+cur.a.toFixed(6)}, before row ${prev.n} on day ${+prev.a.toFixed(6)}. Enter rows in time order, earliest flush first.`);
    else if (cur.a < prev.a + prev.tau - 1e-9) P.push(`Rows ${prev.n} and ${cur.n} overlap: the test flushed on day ${+prev.a.toFixed(6)} stands until day ${+(prev.a + prev.tau).toFixed(6)}, but the next flush is on day ${+cur.a.toFixed(6)}. Each flush ends the previous stagnation; correct the days or stagnation times.`);
  });
  if (!C.flushLogOk) P.push("Confirm the sampling and flushing history.");
  return P;
}
function customWarnings() {
  const C = S.custom, u = UNIT_LABEL(C.units), W = [];
  const fac = C.units === "mg/L" ? 1000 : 1, range = S.meta.custom.dl_range_ugL || [1e-6, 1.79e6];
  const dlMin = range[0] / fac, dlMax = range[1] / fac;
  C.obs.forEach((o, i) => {
    if (!o.sampled) return;
    const pr = parseResult(o.result), dl = o.dl === "" || o.dl == null ? pr.lt : +o.dl;
    if (pr.value != null && isFinite(pr.value) && isFinite(dl) && dl >= dlMin && dl <= dlMax && pr.value < dl)
      W.push(`Row ${i + 1}: result ${fmt(pr.value, 4)} ${u} is below its detection limit ${fmt(dl, 4)} ${u}. It will be treated as a non-detect (censored below ${fmt(dl, 4)} ${u}), not as a measured value.`);
  });
  return W;
}
function buildCustomRequest() {
  const C = S.custom;
  const observations = C.obs.map((o) => {
    if (!o.sampled) return { t_start: +o.t_start, tau: +o.hours / 24, value: null, dl: null, sampled: false, source: "user" };
    const pr = parseResult(o.result), dl = o.dl === "" || o.dl == null ? pr.lt : +o.dl;
    return { t_start: +o.t_start, tau: +o.hours / 24, value: pr.value ?? null, dl, sampled: true, source: "user" };
  });
  return { observations, budget: +C.budget, objective: C.objective, threshold: +C.threshold, units: C.units, material: C.material,
    inner_radius_cm: +C.ra, wall_cm: +C.wall, forecast_day: +C.forecastDay,
    forecast_stagnation_hours: +C.waitHours, flush_log_confirmed: C.flushLogOk,
    wall_uncertain: !!C.wallUnc, adaptive_sigma: !!C.sigmaEst, large_ensemble: !!C.largeEns,
    flow_uncertain: !!C.flowUnc, flow_ramp: !!C.flowRamp, wide_range: !!C.wideRange, defer_wall_check: true, defer_sensitivity: true,
    slow_path: !!S.slowPath };
}
function customAlert() {
  if (S.mode !== "custom") return "";
  const C = S.custom, r = C.res; let h = "";
  if (C.stale) h += `<span class="cu-alert stale"><b>Inputs changed.</b> The results on this page are from the previous analysis. Run the analysis again to update them.</span>`;
  if (r?.diagnostics.mismatch) h += `<span class="cu-alert bad"><b>Model mismatch.</b> No modelled history reproduces your measurements. Do not rely on these forecasts or this plan. Details are in the warning list.</span>`;
  if (r?.flow_blocked) h += `<span class="cu-alert warn"><b>Flow answer blocked.</b> The tests have no idle gap (a stagnant soak protocol), so the flow option is not supported. The stagnant answer is the one to use.</span>`;
  if (r?.options_not_used && Object.keys(r.options_not_used).some((k) => k !== "flow")) h += `<span class="cu-alert warn"><b>An option was not used.</b> The warnings say which option and why.</span>`;
  if (r && !r.geometry.in_measured_range) h += `<span class="cu-alert warn"><b>Outside the measured pipe range.</b> The physics extrapolates beyond the lab pipes behind its parameters.</span>`;
  return h;
}
function customStatusHtml() {
  const C = S.custom, r = C.res; let h = "";
  if (!C.err && !r) {
    const W = customWarnings();
    if (W.length) h += `<div class="callout warn cu-prewarn" role="status" aria-label="Sample wait warning">${W.map(esc).join("<br>")}</div>`;
  }
  if (C.err) h += `<div class="callout warn" role="alert" aria-label="Analysis error"><b>${C.err.startsWith("CSV not imported") ? "Import failed." : "Not analysed."}</b> ${esc(C.err)}</div>`;
  if (r) {
    const q = r.qoi.quantiles, d = r.diagnostics, ns = r.observations.filter((o) => o.sampled !== false).length;
    const wallNote = r.geometry.wall_uncertain ? (r.wall_blocked ? " Wall option on, but not used: the entered wall is too far from the measured range, so the entered wall was kept fixed." : " Pipe wall thickness treated as uncertain (0.8×–1.25× the entered value).") : "";
    const noiseNote = r.adaptive_sigma ? (r.adaptive_sigma_blocked ? ` Noise option on, but not used: fewer than 3 detected results were entered, so sigma stayed ${fmt(d.sigma, 2)}.` : ` Lab noise scale estimated from your results (sigma used = ${d.sigma} for the forecast and the plan).`) : "";
    const largeNote = r.large_ensemble ? (r.large_ensemble_blocked ? " Larger history ensemble option on, but not used: fewer than 3 tests with lab results were entered, so the 300×90 ensemble was used." : ` Larger history ensemble used (${d.n_phys}×${d.n_conc} = ${d.n_scenarios.toLocaleString()} histories) for the forecast and the plan.`) : "";
    const flowNote = r.flow_blocked ? " A flow option is on, but the tests have no idle gap (a stagnant soak protocol). The flow answer is not supported by this protocol, so the stagnant answer here is the one to use." : r.flow_ramp ? " Steady rising flow ramp between tests allowed: mixture of stagnant gaps, full-gap flow, an unknown flowing fraction and a rising ramp estimated from your results (mean starting fraction " + fmt(d.mean_flow_fraction, 2) + ", mean rise " + fmt(d.mean_flow_slope, 2) + " per gap)." : r.flow_uncertain ? " Flowing use between tests allowed: mixture of stagnant gaps, full-gap flow and an unknown flowing fraction estimated from your results (mean fraction " + fmt(d.mean_flow_fraction, 2) + ")." : "";
    h += `<div class="callout ${d.mismatch || r.flow_blocked || r.wall_blocked || r.adaptive_sigma_blocked || r.large_ensemble_blocked ? "warn" : "ok"} cu-result">${howToReadLine()}${C.stale ? `<b>Inputs changed since this analysis.</b> The results on this page are for the previous inputs; run again to update them.<br>` : ""}
      <b>Analysed ${r.observations.length} flush${r.observations.length > 1 ? "es" : ""} (${ns} with lab results)</b>, entered in ${UNIT_LABEL(r.input_units)} and analysed in µg/L.${wallNote}${noiseNote}${largeNote}${flowNote}${C.wideRange ? " Wider range on: this range is wider for days far from your last measurement, because the normal range missed real points on held-out data." : ""}${C.wideRange && r.qoi.wide_range_capped ? " This range is at its widest allowed, because the forecast day is far from your last measurement. Treat it as a rough guide." : ""}
      Day-${r.qoi.t_start} first-draw forecast · ${SAMPLE_WAIT_LABEL}: ${QHOURS()} hours: <b>${fmtR(q.q05, q.q95)} µg/L</b> (90% interval, simulated).
      <div class="result-help-row"><span class="help-tag">Forecast range</span>${resultHelp("forecast")}<span class="help-tag">Sample wait</span>${resultHelp("wait")}</div>
      ${d.mismatch ? "<br><b>Model mismatch: do not rely on this forecast.</b>" : ""}${r.flow_blocked ? "<br><b>Flow answer blocked: the stagnant answer is the one to use.</b>" : ""}${d.warnings.length ? ` ${d.warnings.length} warning${d.warnings.length > 1 ? "s" : ""} in the warning list.` : ""}</div>`;
  }
  return h;
}
function customRangeWarnHtml() {
  const C = S.custom, mr = S.meta.custom.measured_range, ra = parseFloat(C.ra), wl = parseFloat(C.wall);
  const outR = isFinite(ra) && (ra < mr.inner_radius_cm[0] || ra > mr.inner_radius_cm[1]);
  const outW = isFinite(wl) && (wl < mr.wall_cm[0] || wl > mr.wall_cm[1]);
  if (!outR && !outW) return "";
  return `<div class="callout warn"><b>Outside the measured range.</b> ${outR ? `The radius ${ra} cm` : ""}${outR && outW ? " and " : ""}${outW ? `${outR ? "the" : "The"} wall ${wl} cm` : ""} ${outR && outW ? "are" : "is"} outside the lab pipes behind the model's parameters. The analysis will run, but the physics extrapolates and every result will be flagged.</div>`;
}
function syncObjectiveLabels() {
  const q = S.custom.forecastDay, obj = $("#cu-obj"); if (!obj) return;
  const labels = { qoi_var: `Narrow the day-${q} rebound forecast`, exceed: `Would the day-${q} first draw exceed the threshold? (modelled)`,
    history_var: "Pin down the exposure concentration and duration", eig: "Learn the most about the whole history" };
  Object.entries(labels).forEach(([k, l]) => { const o = obj.querySelector(`option[value="${k}"]`); if (o) o.textContent = l; });
}
function updateRunState() {
  if (S.mode !== "custom" || !$("#cu-run")) return;
  const C = S.custom, L = S.meta.custom.limits, P = customProblems();
  const btn = $("#cu-run");
  btn.disabled = P.length > 0;
  const running = !!activeRun && activeRun.mode === "custom";
  if (running) { btn.classList.add("is-running"); btn.setAttribute("aria-busy", "true"); }
  else { btn.classList.remove("is-running"); btn.removeAttribute("aria-busy"); }
  $("#cu-why").textContent = P.length ? (P.length > 1 ? `Still needed: ${P.join(" · ")}` : P[0]) : "Ready. The analysis takes a few seconds.";
  const badNum = (raw, lo, hi, whole = false) => { const s = String(raw ?? "").trim(); if (s === "") return false; const x = +s; return !isFinite(x) || x < lo || x > hi || (whole && !Number.isInteger(x)); };
  const checks = [["#cu-ra", badNum(C.ra, ...L.inner_radius_cm)], ["#cu-wall", badNum(C.wall, ...L.wall_cm)],
    ["#cu-day", badNum(C.forecastDay, 1, 365, true)], ["#cu-wait", badNum(C.waitHours, 1, 2000, true)], ["#cu-budget", badNum(C.budget, 0, 10, true)]];
  checks.forEach(([sel, bad]) => { const f = $(sel); if (!f) return; f.classList.toggle("bad", !!bad); if (bad) f.setAttribute("aria-invalid", "true"); else f.removeAttribute("aria-invalid"); });
  const rw = $("#cu-range-warn"); if (rw) rw.innerHTML = customRangeWarnHtml();
  const warn = sampleWaitWarning(C.waitHours), el = $("#cu-wait-warn"), big = $("#cu-wait-big");
  if (el) { el.textContent = warn; el.hidden = !warn; }
  if (big) big.hidden = !(warn && !C.largeEns);
  $("#cu-status").innerHTML = customStatusHtml();
}
function submitCustomFromKeyboard() {
  const btn = $("#cu-run");
  if (btn && !btn.disabled) { btn.click(); return; }
  const P = customProblems();
  const line = P.length ? P[0] : ($("#cu-why")?.textContent || "");
  if (!line) return;
  announce(line);
  toast(line, true);
}
function markStale(resetConfirm = false) {
  const C = S.custom; C.err = null; C.wallCheckSeq++;
  if (resetConfirm && C.flushLogOk) { C.flushLogOk = false; C.notes = [...C.notes.filter((n) => !n.startsWith("The table changed")), "The table changed: confirm the sampling and flushing history again."]; }
  if (C.res && !C.stale) { C.stale = true; renderCh4(); }
  sampleWaitCheck?.refresh();
  methodsNote?.refresh();
  resultChart?.refresh();
  updateRunState();
}
function renderCustomCh2(body) {
  const C = S.custom, M = S.meta.custom, u = UNIT_LABEL(C.units), L = M.limits, mr = M.measured_range;
  const rampOn = !!C.flowRamp;
  $("#ch2-title").textContent = "Your pipe, your laboratory results.";
  const ra = parseFloat(C.ra), wl = parseFloat(C.wall);
  const outR = isFinite(ra) && (ra < mr.inner_radius_cm[0] || ra > mr.inner_radius_cm[1]), outW = isFinite(wl) && (wl < mr.wall_cm[0] || wl > mr.wall_cm[1]);
  const presets = Object.entries(S.meta.geometry_presets).map(([k, v]) => `<option value="${esc(k)}">${esc(k)} · r ${v[0]} cm, wall ${v[1]} cm</option>`).join("");
  const q = C.forecastDay;
  const waitWarn = sampleWaitWarning(C.waitHours);
  body.innerHTML = `
    ${setupRestored ? `<div class="callout cu-setup" id="cu-setup-note"><span>${esc(SETUP_RESTORED_TEXT)}</span> <button type="button" class="btn" id="cu-start-fresh">Start fresh</button></div>` : ""}
    <div class="cu-start"><b>How to start</b><ol>
      <li><a href="#cu-pipe"><b>Pipe:</b></a> pick the material and enter the inner radius and wall, or fill them from a measured EPA lab pipe.</li>
      <li><a href="#cu-flushes"><b>Results:</b></a> type one row per flush, or download the <a href="/api/custom/template.csv" download="pipememory_custom_template.csv">CSV template</a>, fill it in and import it.</li>
      <li><a href="#cu-budget-h"><b>Run:</b></a> choose the forecast day, ${SAMPLE_WAIT_LABEL}, and lab budget, confirm the flush history, then press <i>Run analysis</i>.</li></ol>
      <p><button class="btn primary" id="cu-sample" type="button">Try a sample case</button> <span class="small">Fills the form with a built-in sample case and runs the normal analysis. Edit it or press Reset; it is not saved unless you press Save case.</span></p>
      <p><button class="btn" id="cu-example">Load an example</button> <span class="small">Fills a measured ¾″ HDPE pipe and four placeholder rows (not real data) so you can see a full run.</span></p>
      <p><button class="btn" id="cu-epa2b">Load EPA Fig2b lab data</button> <span class="small">Fills real EPA lab results for a lab pipe, so you can try the option ticks below (entered in mg/L, analysed in µg/L).</span></p></div>
    <div class="callout cu-scope"><b>Your measurements, simulated forecasts.</b> Values you enter are shown as <b>your measurements</b>; PIPEMEMORY does not verify them. Every history, forecast and plan is <b>simulated model output</b>. Your data are sent only to compute this page and are not stored.</div>
    <div class="callout warn cu-apply"><b>Use only within the model's scope.</b><ul>
      <li>Benzene in polyethylene pipe (HDPE or PEX) only. Not copper, PVC or other contaminants.</li>
      <li>The line stood still between flushes unless you tick a flowing-use option. The physics was tested on still lab pipe at 19–22 °C, not on flowing, heated or fire-damaged pipe.</li>
      <li>If the pipe behaves differently from the model, forecast intervals miss the truth in most cases. If the analysis reports <b>model mismatch</b>, do not use its forecasts.</li>
      <li>Decision support only. It does not certify water as safe or replace required sampling or the judgement of engineers, laboratories and regulators.</li></ul></div>

    <h3 class="cu-h" id="cu-pipe"><span>1</span>Pipe</h3>
    <div class="ctl"><label for="cu-mat">Material</label><select id="cu-mat">${Object.entries(M.materials).map(([k, l]) => `<option value="${k}" ${C.material === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
    <p class="small cu-matnote"><b>HDPE and PEX use the same model ranges.</b> The material records the pipe type; only the dimensions change the physics. PEX-a was not tested by EPA.</p>
    <div class="ctl"><label for="cu-preset">Fill pipe size from</label><select id="cu-preset"><option value="">A measured EPA lab pipe (optional)…</option>${presets}</select></div>
    <div class="ctl"><label for="cu-ra">Inner radius</label><div class="inline"><input type="number" id="cu-ra" min="${L.inner_radius_cm[0]}" max="${L.inner_radius_cm[1]}" step="any" inputmode="decimal" placeholder="e.g. 0.95" value="${esc(C.ra)}"><span class="unit">cm</span></div></div>
    <div class="ctl"><label for="cu-wall">Wall thickness</label><div class="inline"><input type="number" id="cu-wall" min="${L.wall_cm[0]}" max="${L.wall_cm[1]}" step="any" inputmode="decimal" placeholder="e.g. 0.22" value="${esc(C.wall)}"><span class="unit">cm</span></div></div>
    <p class="small">Inner radius is half the inner diameter. Accepted: radius ${L.inner_radius_cm[0]}–${L.inner_radius_cm[1]} cm, wall ${L.wall_cm[0]}–${L.wall_cm[1]} cm. The wall diffusivity and partition coefficient are not measured for your pipe; they come from EPA lab pipes with radius ${mr.inner_radius_cm[0]}–${mr.inner_radius_cm[1]} cm and wall ${mr.wall_cm[0]}–${mr.wall_cm[1]} cm.</p>
    <div class="cu-opt"><label class="confirm cu-confirm"><input type="checkbox" id="cu-wallunc" ${C.wallUnc ? "checked" : ""}><span><b>My wall thickness is uncertain.</b> Try walls from 0.8× to 1.25× the value you entered (simulated). Off by default.</span></label><details class="more cu-opt-more"><summary>More detail</summary><p>Vary the wall at random from 0.8× to 1.25× the value entered (for example, 0.19–0.30 cm for an entered 0.24 cm wall; simulated). The estimate stays close to the wall you entered, so a wrong wall entry gives a wrong result. The switch mostly helps when the wall you entered is close to the real wall, and it cannot rescue a wall typed far wrong. Off by default: unlike the wall, the inner radius is not varied, and results are only as good as the entered dimensions. With this box ticked, the app adds three quick fixed-wall forecasts (wall at 0.8×, 1.0× and 1.25× the entered value) and shows one line in step 3 Diagnostics and one field in the export with the three answers and their spread as a percent; the wall check has no warning banner and no cut-off. If the entered wall is so far off that 0.8×–1.25× cannot reach the measured lab-pipe wall range (0.16–0.337 cm), this option is not used and a warning says so. Slower: negligible without this box; with it, about 0.7 s the first time, then cached (about instant on repeat).</p></details></div>
    <div class="cu-opt"><label class="confirm cu-confirm"><input type="checkbox" id="cu-sigmaest" ${C.sigmaEst ? "checked" : ""}><span><b>Estimate the lab noise level from my results.</b> Raise the assumed lab noise if your results vary more than expected (simulated, experimental). Needs 3 or more detected results. Off by default.</span></label><details class="more cu-opt-more"><summary>More detail</summary><p>Fit once with the assumed noise (sigma = 0.15), compare each detected result with a fit that leaves that result out (leave-one-out residuals), raise sigma if those residuals are larger, and fit again (simulated, experimental). A high noise estimate can also mean the model fits your data badly, not only that the lab is noisy. The model-mismatch warning is still checked at the starting noise level, so raising sigma does not remove it. Slower: slightly (an extra pass over your results; a forecast-only test took about 64 ms vs 59 ms). Off by default: sigma is never lowered, 3 detected results are needed, and a few results give a rough estimate. With fewer than 3 detected results, this option is not used and a warning says so.</p></details></div>
    <div class="cu-opt"><label class="confirm cu-confirm"><input type="checkbox" id="cu-largeens" ${C.largeEns ? "checked" : ""}><span><b>Use a larger history ensemble.</b> Try more possible histories for a steadier range. Slower, and needs 3 or more tests with lab results. Off by default.</span></label><details class="more cu-opt-more"><summary>More detail</summary><p>Larger history ensemble (900×270 instead of 300×90). Slower: about 9× to build the ensemble (about 0.55 s vs 0.06 s in our test); a full example analysis also takes longer (about 1.55 s vs 1.2 s in our test). Samples the possible histories more finely and gives a better calibrated 90% interval (simulated check: about 1.6% wider in the control case, up to about 14% wider when the model is wrong). The forecast and the plan use the same larger ensemble. Off by default. With fewer than 3 tests that have lab results, this option is not used and a warning says so.</p></details></div>
    <div class="cu-opt"><label class="confirm cu-confirm"><input type="checkbox" id="cu-widerange" ${C.wideRange ? "checked" : ""}><span><b>Use a wider range for days far from my last measurement.</b> The normal range missed real points on held-out data; this widens it with distance. Off by default.</span></label><details class="more cu-opt-more"><summary>More detail</summary><p>Widens the forecast range as the forecast day gets further from your last measurement. The amount was chosen from held-out real example points. Off by default: with it off, every range stays as before.</p></details></div>
    <div class="cu-opt"><label class="confirm cu-confirm${rampOn ? " is-overridden" : ""}"><input type="checkbox" id="cu-flowunc" ${!rampOn && C.flowUnc ? "checked" : ""} ${rampOn ? "disabled" : ""}><span><b>Water may have flowed between tests (normal use).</b> Allow flowing use between tests (simulated, experimental). Off by default.<span id="cu-flowunc-off" class="cu-override"${rampOn ? "" : " hidden"}>Overridden by the flow ramp option below: this three-case mixture is switched off and is not used in the analysis.</span></span></label><details class="more cu-opt-more"><summary>More detail</summary><p>Mix three equal-weight cases: stagnant gaps (default), clean-water flow for the whole gap, and an unknown flowing fraction of each gap estimated from your results (simulated, experimental). Slower: slightly (about 0.10 s vs 0.06 s to build the mixture in our test; the full example analysis took about the same). Off by default: flowing use is outside the conditions the EPA model was validated for. Simulated check (90% intervals): flowing use 0.27 → 0.90, stagnant control 0.88 → 0.90 (larger ensemble: 0.38 → 0.91 and 0.91 → 0.91); the control interval is about 6% wider. A flow that ramps up over time is still under-covered by this option (0.46); tick the ramp option below to add it. The forecast and the plan use the mixture. If every test starts as the previous one ends (as in a lab soak or changeout series), the flow answer is not supported by this protocol: the app blocks the flow option and shows the stagnant answer as the one to use. The switch stays on, but this run does not use flow.</p></details></div>
    <div class="cu-opt"><label class="confirm cu-confirm"><input type="checkbox" id="cu-flowramp" ${C.flowRamp ? "checked" : ""}><span><b>Flow may ramp up steadily between tests.</b> Allow a steady rising flow between tests (simulated, experimental). Switches off the flowing-use option above. Off by default.</span></label><details class="more cu-opt-more"><summary>More detail</summary><p>Mix four cases: stagnant gaps (default), clean-water flow for the whole gap, an unknown flowing fraction of each gap, and a steady rising ramp whose flowing fraction of each gap increases from gap to gap (simulated, experimental). The ramp case gets half the prior weight and the other three one-sixth each; when ticked, it overrides and switches off the flowing-use option above, whether or not that box was ticked first, and it also works on its own. Slower: slightly (about 0.11 s vs 0.06 s to build the mixture in our test; the full example analysis took about the same). Off by default: flowing use is outside the conditions the EPA model was validated for. Simulated check (90% intervals, 100 truths, adaptive sigma off): shallow ramp 0.55 → 0.92, medium ramp 0.34 → 0.86, steep ramp 0.33 → 0.89 at 300×90; larger ensemble 0.56 → 0.95, 0.37 → 0.85, 0.36 → 0.93; stagnant control 0.88 → 0.91 (flow option 0.90), larger 0.91 → 0.92. Adaptive sigma on gives 0.86–0.95 on ramps and control 0.92–0.93. The forecast and the plan use the mixture. If every test starts as the previous one ends (as in a lab soak or changeout series), the flow answer is not supported by this protocol: the app blocks the flow option and shows the stagnant answer as the one to use. The switch stays on, but this run does not use flow. It only models a rising flow fraction; if the detected results fall from test to test, a warning says that a falling flow is not modelled.</p></details></div>
    <div id="cu-range-warn">${customRangeWarnHtml()}</div>

    <h3 class="cu-h" id="cu-flushes"><span>2</span>Flushes and laboratory results</h3>
    <p class="small">One row per flush, in time order. <b>Day 0</b> is the first flush after contaminated water stopped entering the line. A row means: flush on that day, let the water stand for the row's stand time, collect the first draw. Untick <i>sampled</i> for a flush whose water was not analysed; it still counts, because every flush empties the water and changes what the wall releases next.</p>
    <div class="cu-tools">
      <label class="cu-units" for="cu-units">Units <select id="cu-units"><option value="ug/L" ${C.units === "ug/L" ? "selected" : ""}>µg/L (ppb)</option><option value="mg/L" ${C.units === "mg/L" ? "selected" : ""}>mg/L (ppm)</option></select></label>
      <button class="btn" id="cu-import">Import CSV</button><input type="file" id="cu-file" accept=".csv,text/csv" hidden aria-label="Import CSV file">
      <a class="btn" id="cu-template" href="/api/custom/template.csv" download="pipememory_custom_template.csv">CSV template</a>
    </div>
    ${C.notes.length ? `<div class="callout cu-notes">${C.notes.map(esc).join("<br>")}</div>` : ""}
    <div class="scroll-table cu-table"><table class="data" id="cu-table" aria-label="Custom sample observations"><thead><tr><th id="cu-h-row">#</th><th id="cu-h-start">flush day</th><th id="cu-h-hours">stand time (h)</th><th id="cu-h-sampled">sampled</th><th id="cu-h-result">result (${u})</th><th id="cu-h-dl">DL (${u})</th><th><span class="sr-only">remove</span></th></tr></thead><tbody>
    ${C.obs.length ? C.obs.map((o, i) => {
      const pr = o.sampled ? parseResult(o.result) : {}, bad = o.sampled && (pr.err || pr.empty);
      return `<tr class="is-obs ${o.planned ? "is-planned" : ""}"><td class="txt"><span id="cu-row-${i + 1}"><span class="sr-only">Row </span>${i + 1}</span></td>
        <td><input type="number" min="0" max="365" step="any" inputmode="decimal" value="${esc(o.t_start)}" data-i="${i}" data-k="t_start" aria-labelledby="cu-row-${i + 1} cu-h-start"></td>
        <td><input type="number" min="0" max="720" step="any" inputmode="decimal" value="${esc(o.hours)}" data-i="${i}" data-k="hours" aria-labelledby="cu-row-${i + 1} cu-h-hours"></td>
        <td><input type="checkbox" ${o.sampled ? "checked" : ""} data-i="${i}" data-k="sampled" aria-labelledby="cu-row-${i + 1} cu-h-sampled"></td>
        <td><input type="text" class="${bad ? "bad" : ""}" value="${o.sampled ? esc(o.result) : ""}" ${o.sampled ? "" : "disabled"} placeholder="${o.sampled ? "number or ND" : "flush only"}" data-i="${i}" data-k="result" aria-labelledby="cu-row-${i + 1} cu-h-result"></td>
        <td><input type="number" min="0" step="any" inputmode="decimal" value="${o.sampled ? esc(o.dl) : ""}" ${o.sampled ? "" : "disabled"} placeholder="${o.sampled ? "required" : "–"}" data-i="${i}" data-k="dl" aria-labelledby="cu-row-${i + 1} cu-h-dl"></td>
        <td><button class="x" data-del="${i}" aria-label="remove row ${i + 1}">×</button></td></tr>`; }).join("")
      : `<tr><td colspan="7" class="txt cu-empty">No rows yet. Import a CSV, or add rows by hand.</td></tr>`}
    </tbody></table></div>
    <p><button class="btn" id="cu-add">+ Add row</button> ${C.obs.length ? `<button class="btn" id="cu-clear">Clear table</button>` : ""}</p>
    <p class="small"><b>Non-detects:</b> type <span class="mono">ND</span> or <span class="mono">&lt;DL</span> as the result. They are treated as censored below that row's detection limit: never as zero, and never as proof of absence. Results below the detection limit are also treated as censored. Enter the laboratory's reporting limit for every sampled row; PIPEMEMORY does not assume one for your data.</p>

    <h3 class="cu-h" id="cu-budget-h"><span>3</span>Forecast and budget</h3>
    <div class="ctl"><label for="cu-wait">${SAMPLE_WAIT_LABEL}</label><div class="inline"><input type="number" id="cu-wait" min="${L.forecast_stagnation_hours[0]}" max="${L.forecast_stagnation_hours[1]}" step="1" inputmode="numeric" value="${esc(C.waitHours)}"><span class="unit">hours</span></div></div>
    <p class="small">Default: 72 hours. This is the target wait for the forecast first draw, starting on the forecast day. Enter a whole number of hours from 1 to 2000. Waits above 168 hours show a warning.</p>
    <div class="wait-warn-row">
      <div id="cu-wait-warn" class="callout warn" role="status" aria-label="Sample wait warning"${waitWarn ? "" : " hidden"}>${esc(waitWarn)}</div>
      <button type="button" class="btn" id="cu-wait-big"${waitWarn && !C.largeEns ? "" : " hidden"}>Use a larger history ensemble</button>
    </div>
    <div class="ctl"><label for="cu-day">Forecast day</label><div class="inline"><input type="number" id="cu-day" min="1" max="365" step="1" value="${esc(q)}"><span class="unit">days after day 0</span></div></div>
    <p class="small">The forecast is the first draw after the water stands for the wait above, starting on this day. Your entered tests must finish by this day; new tests in the plan must finish 3 days before it.</p>
    <div class="ctl"><label for="cu-budget">Lab budget</label><div class="inline"><input type="number" id="cu-budget" min="0" max="10" step="1" value="${esc(C.budget)}"><span class="unit">additional tests (0–10)</span></div></div>
    <div class="ctl"><label for="cu-obj">What to focus on</label><select id="cu-obj">${[["qoi_var", `Narrow the day-${q} rebound forecast`], ["exceed", `Would the day-${q} first draw exceed the threshold? (modelled)`], ["history_var", "Pin down the exposure concentration and duration"], ["eig", "Learn the most about the whole history"]].map(([k, l]) => `<option value="${k}" ${C.objective === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
    <div class="ctl"><label for="cu-thr">Threshold</label><select id="cu-thr"><option value="5" ${C.threshold == 5 ? "selected" : ""}>5 µg/L · US federal MCL</option><option value="1" ${C.threshold == 1 ? "selected" : ""}>1 µg/L · California MCL</option></select></div>

    <label class="confirm cu-confirm"><input type="checkbox" id="cu-flushlog" ${C.flushLogOk ? "checked" : ""}><span><b>I confirm the sampling and flushing history.</b> The table lists every flush since day 0, in order, including flushes that were not sampled; the line was not in normal use between them unless a flowing-use option is ticked.</span></label>
    <div class="cu-run"><button class="btn primary" id="cu-run">Run analysis</button><span class="note" id="cu-why" role="status" aria-label="Run readiness" aria-live="polite"></span></div>
    ${C.sample ? sampleNoteHtml(esc) : ""}
    <section class="cu-result-panel" id="cu-result-panel" role="region" aria-labelledby="cu-result-h">
      <h3 class="sr-only" id="cu-result-h">Analysis result</h3>
      <div id="cu-status"></div>
    </section>`;

  const set = (k, v, structural = false) => { C[k] = v; markStale(structural); };
  $("#cu-mat").onchange = (e) => { set("material", e.target.value); maybeSaveCustomSetup(); };
  $("#cu-preset").onchange = (e) => {
    const g = S.meta.geometry_presets[e.target.value]; if (!g) return;
    C.ra = String(g[0]); C.wall = String(g[1]); C.material = e.target.value.startsWith("PEX") ? "PEX" : "HDPE";
    markStale();
    const mat = $("#cu-mat"), raEl = $("#cu-ra"), wallEl = $("#cu-wall");
    if (mat) mat.value = C.material;
    if (raEl) raEl.value = C.ra;
    if (wallEl) wallEl.value = C.wall;
    updateRunState();
    maybeSaveCustomSetup();
    toast(`Prefilled from ${e.target.value} (measured, SI Table S1)`);
  };
  [["#cu-ra", "ra"], ["#cu-wall", "wall"]].forEach(([id, k]) => { $(id).oninput = (e) => { C[k] = e.target.value.trim(); updateRunState(); maybeSaveCustomSetup(); }; $(id).onchange = () => { markStale(); maybeSaveCustomSetup(); }; });
  $("#cu-wallunc").onchange = (e) => { C.wallUnc = e.target.checked; markStale(); maybeSaveCustomSetup(); };
  $("#cu-sigmaest").onchange = (e) => { C.sigmaEst = e.target.checked; markStale(); maybeSaveCustomSetup(); };
  $("#cu-largeens").onchange = (e) => { C.largeEns = e.target.checked; markStale(); maybeSaveCustomSetup(); };
  const wr = $("#cu-widerange"); if (wr) wr.onchange = (e) => { C.wideRange = e.target.checked; markStale(); maybeSaveCustomSetup(); };
  $("#cu-wait-big").onclick = useLargerEnsemble;
  const syncFlowOptions = () => {
    const fu = $("#cu-flowunc"), ramp = $("#cu-flowramp"), note = $("#cu-flowunc-off"), lab = fu?.closest("label");
    if (!fu || !ramp) return;
    if (C.flowRamp) C.flowUnc = false;
    fu.checked = !!C.flowUnc; fu.disabled = !!C.flowRamp;
    ramp.checked = !!C.flowRamp;
    lab?.classList.toggle("is-overridden", !!C.flowRamp);
    if (note) note.hidden = !C.flowRamp;
  };
  $("#cu-flowunc").onchange = (e) => { C.flowUnc = e.target.checked; markStale(); maybeSaveCustomSetup(); };
  $("#cu-flowramp").onchange = (e) => { C.flowRamp = e.target.checked; if (C.flowRamp) C.flowUnc = false; syncFlowOptions(); markStale(); maybeSaveCustomSetup(); };
  syncFlowOptions();
  $("#cu-units").onchange = (e) => {
    C.units = e.target.value;
    C.notes = [...C.notes.filter((n) => !n.startsWith("Units changed to")), `Units changed to ${UNIT_LABEL(C.units)}. Numbers were not converted. Check that every result and detection limit is in ${UNIT_LABEL(C.units)} before running.`];
    markStale(true); renderCh2(); $("#cu-units")?.focus({ preventScroll: true }); toast(`Units set to ${UNIT_LABEL(C.units)} for every result and detection limit. Numbers are not converted: check them.`);
  };
  if ($("#cu-start-fresh")) $("#cu-start-fresh").onclick = startFreshCustom;
  $("#cu-sample").onclick = trySampleCase;
  $("#cu-example").onclick = loadCustomExample;
  $("#cu-epa2b").onclick = loadEpaFig2bExample;
  $("#cu-import").onclick = () => $("#cu-file").click();
  $("#cu-file").onchange = async (e) => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    if (f.size > 50000) return toast("CSV too large (limit 50 kB, 40 rows).", true);
    if (C.obs.length && !confirm(`Replace the ${C.obs.length} row(s) in the table with ${f.name}?`)) return;
    await importCsvText(await f.text(), f.name);
    $("#cu-import")?.focus({ preventScroll: true });
  };
  body.querySelectorAll("#cu-table [data-k]").forEach((el) => {
    const o = C.obs[+el.dataset.i], k = el.dataset.k;
    if (k === "sampled") { el.onchange = () => { const idx = +el.dataset.i; o.sampled = el.checked; markStale(true); maybeSaveCustomSetup(); renderCh2(); document.querySelector(`#cu-table [data-i="${idx}"][data-k="sampled"]`)?.focus({ preventScroll: true }); }; return; }
    el.oninput = () => { o[k] = el.value.trim(); if (k === "result") { const pr = parseResult(o[k]); el.classList.toggle("bad", !!(pr.err || pr.empty)); } updateRunState(); if (k === "t_start" || k === "hours") maybeSaveCustomSetup(); };
    el.onchange = () => { if (k !== "result" && k !== "dl") markStale(true); else markStale(); if (k === "t_start" || k === "hours") maybeSaveCustomSetup(); };
  });
  body.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => {
    const idx = +b.dataset.del; C.obs.splice(idx, 1); markStale(true); maybeSaveCustomSetup(); renderCh2();
    const next = C.obs.length ? document.querySelector(`#cu-table [data-del="${Math.min(idx, C.obs.length - 1)}"]`) : $("#cu-add");
    next?.focus({ preventScroll: true });
  }));
  $("#cu-add").onclick = () => {
    const last = C.obs.at(-1), lastDl = [...C.obs].reverse().find((o) => o.sampled && o.dl !== "")?.dl ?? "";
    C.obs.push({ t_start: last ? Math.ceil(+last.t_start + +last.hours / 24) : 0, hours: 72, sampled: true, result: "", dl: lastDl });
    markStale(true); maybeSaveCustomSetup(); renderCh2();
    document.querySelector(`#cu-table [data-i="${C.obs.length - 1}"][data-k="result"]`)?.focus();
  };
  if ($("#cu-clear")) $("#cu-clear").onclick = () => { if (!confirm(`Remove all ${C.obs.length} row(s)?`)) return; C.obs = []; C.notes = []; C.dataFile = null; markStale(true); renderCh2(); $("#cu-add")?.focus({ preventScroll: true }); };
  $("#cu-wait").oninput = (e) => { C.waitHours = e.target.value.trim(); updateRunState(); maybeSaveCustomSetup(); };
  $("#cu-wait").onchange = () => { markStale(); maybeSaveCustomSetup(); };
  $("#cu-day").oninput = (e) => { C.forecastDay = e.target.value.trim(); updateRunState(); maybeSaveCustomSetup(); };
  $("#cu-day").onchange = () => { markStale(); syncObjectiveLabels(); maybeSaveCustomSetup(); };
  $("#cu-budget").oninput = (e) => { C.budget = e.target.value.trim(); updateRunState(); maybeSaveCustomSetup(); };
  $("#cu-budget").onchange = () => { markStale(); updateRunState(); maybeSaveCustomSetup(); };
  $("#cu-obj").onchange = (e) => set("objective", e.target.value);
  $("#cu-thr").onchange = (e) => set("threshold", +e.target.value);
  $("#cu-flushlog").onchange = (e) => { C.flushLogOk = e.target.checked; if (C.flushLogOk) C.notes = C.notes.filter((n) => !n.startsWith("The table changed")); updateRunState(); };
  $("#cu-run").onclick = runCustom;
  body.onkeydown = (e) => {
    if (e.key !== "Enter" || e.defaultPrevented || e.isComposing) return;
    const t = e.target;
    if (!t || !t.matches || t.disabled || t.readOnly) return;
    if (!t.matches("input:not([type=file]):not([type=hidden]), select, textarea")) return;
    e.preventDefault();
    t.blur();
    submitCustomFromKeyboard();
  };
  updateRunState();
}
$("#ch2-body")?.addEventListener("change", (e) => {
  if (S.mode !== "custom") return;
  const t = e.target;
  if (!t || !t.matches || !t.matches("#cu-ra, #cu-wall, #cu-day, #cu-wait, #cu-budget, #cu-table [data-k], #cu-flushlog")) return;
  const P = customProblems();
  if (P.length) announce(P[0]);
});
$("#ch2-body")?.addEventListener("click", (e) => {
  if (S.mode === "custom" && e.target?.closest?.("#cu-sample-reset")) { e.preventDefault(); resetSampleCase(); }
});
async function useLargerEnsemble() {
  if (activeRun) { activeRun.status.repeat(); return; }
  const C = S.custom;
  C.largeEns = true;
  const cb = $("#cu-largeens"); if (cb) cb.checked = true;
  markStale();
  updateRunState();
  maybeSaveCustomSetup();
  await runCustom();
}
async function runCustom(seq = null) {
  if (activeRun) { activeRun.status.repeat(); return false; }
  if (typeof seq !== "number") seq = ++viewSeq;
  const m = S.mode;
  if (seq !== viewSeq || m !== "custom") return false;
  const C = S.custom, P = customProblems();
  if (P.length) { renderCh2(); announce(P[0]); toast(P[0], true); return false; }
  announce("Run started");
  const body = buildCustomRequest();
  const id = ++C.wallCheckSeq;
  const run = beginRun("custom");
  if (!run) return false;
  let res;
  try { res = await api("/api/custom/analyze", body, { signal: run.controller.signal }); }
  catch (e) {
    if (run.cancelled) return false;
    finishRun(run);
    if (seq !== viewSeq || S.mode !== m) return false;
    C.err = e.message; renderCh2(); sampleWaitCheck?.refresh(); methodsNote?.refresh(); resultChart?.refresh(); announce("Not analysed. " + e.message); toast("Not analysed: " + e.message, true); return false;
  }
  if (run.cancelled) return false;
  if (seq !== viewSeq || S.mode !== m) { finishRun(run); return false; }
  finishRun(run);
  C.res = res; C.stale = false; C.err = null; S.hist = 0; S.caseBuild = null; pause();
  const wcCase = casePayload();
  if (wcCase) rememberWaitCase(res, wcCase.scenario, wcCase.inputs, wcCase.options);
  rememberNoteContext(res, "custom");
  renderCh2(); renderCh4(); renderCh5(); drawEvidence();
  if (!document.activeElement || document.activeElement === document.body) $("#cu-run")?.focus({ preventScroll: true });
  const sensP = api("/api/custom/sensitivity", body).catch((e) => ({ error: e.message }));
  await renderHistList(seq); if (seq !== viewSeq || S.mode !== m) return false;
  await loadFrames(true, seq); if (seq !== viewSeq || S.mode !== m) return false;
  const live = () => seq === viewSeq && S.mode === m && id === C.wallCheckSeq && C.res === res && !C.stale;
  if (res.geometry?.wall_uncertain && !res.wall_blocked) {
    try {
      const wc = await api("/api/custom/wall_check", body);
      if (live()) { res.diagnostics.wall_check = wc.wall_check; await renderHistList(seq); }
    } catch (e) {
      if (live()) {
        res.diagnostics.wall_check = { status: "error", line: "WALL CHECK: not available. " + e.message };
        await renderHistList(seq);
      }
    }
    if (seq !== viewSeq || S.mode !== m) return false;
  }
  const sens = await sensP;
  if (seq !== viewSeq || S.mode !== m) return false;
  if (live() && res.answer_rests_on) {
    res.answer_rests_on.sensitivity = sens?.error
      ? { status: "error", line: "Option check: not available (" + sens.error + ")." }
      : sens;
    res.answer_rests_on.sensitivity_line = res.answer_rests_on.sensitivity.line;
    await renderHistList(seq);
    if (seq !== viewSeq || S.mode !== m) return false;
  }
  if (res.diagnostics.mismatch) toast("Model mismatch: no modelled history reproduces your data. Do not rely on the forecast.", true);
  else toast(C.sample ? "Sample case complete · built-in values in, simulated forecasts out" : "Analysis complete · your measurements in, simulated forecasts out");
  announce(runFinishedLine(res, m, fmtR));
  if (!window.PM_NO_SCROLL) {
    const target = C.sample ? document.getElementById("cu-status") : document.getElementById("ch-4");
    target?.scrollIntoView({ block: C.sample ? "center" : "start", behavior: "smooth" });
  }
  await saveLastRunIfFinished(seq, m, res);
  return true;
}
async function trySampleCase() {
  const C = S.custom;
  return startSampleCase({
    C,
    replaceRows: () => !(C.obs.length && !C.sample) || confirm(`Replace the ${C.obs.length} row(s) in the table with the sample case?`),
    switchToCustom: async () => {
      if (S.mode !== "custom") await setMode("custom");
      pause(); S.hist = 0; S.frames = null;
      setupRestored = false; setupLoadedOnce = true; S.caseBuild = null; S.caseFileName = null;
      caseNote("", false);
    },
    showFilled: () => { renderCh2(); renderEmptyCustom(); },
    run: () => runCustom(),
  });
}
function resetSampleCase() {
  const C = S.custom;
  ++viewSeq;
  pause(); S.hist = 0; S.frames = null;
  resetCustomFields(C);
  setupRestored = false; setupLoadedOnce = true; S.caseBuild = null; S.caseFileName = null;
  caseNote("", false);
  renderCh2(); renderEmptyCustom();
  announce(SAMPLE_RESET_TEXT);
  toast(SAMPLE_RESET_TEXT);
  $("#cu-sample")?.focus({ preventScroll: true });
}
async function loadCustomExample() {
  const C = S.custom;
  if (C.obs.length && !confirm(`Replace the ${C.obs.length} row(s) in the table with the example?`)) return;
  const g = S.meta.geometry_presets["HDPE A 3/4in"];
  C.material = "HDPE"; C.ra = String(g[0]); C.wall = String(g[1]); C.units = "ug/L";
  C.forecastDay = "57"; C.waitHours = String(SAMPLE_WAIT_DEFAULT); C.budget = "3"; C.objective = "qoi_var"; C.threshold = 5;
  C.wallUnc = false; C.sigmaEst = false; C.largeEns = false; C.flowUnc = false; C.flowRamp = false; C.sample = false;
  const text = await (await fetch("/api/custom/template.csv")).text();
  if (await importCsvText(text)) {
    C.example = true;
    C.notes = ["Example loaded: a measured ¾″ HDPE A pipe (SI Table S1) and four placeholder rows from the CSV template. These values are not real data. Next: tick “I confirm the sampling and flushing history” below, then press Run analysis. The example also triggers prior-edge warnings, which show how the tool flags histories near the edge of its modelled range.", ...C.notes.slice(1)];
    renderCh2(); renderGlance(); toast("Example loaded (placeholder values). Tick the confirmation, then Run analysis.");
    const cb = $("#cu-flushlog"); cb?.scrollIntoView({ block: "center", behavior: "smooth" }); cb?.closest(".cu-confirm")?.classList.add("nudge"); cb?.focus({ preventScroll: true });
  }
}
async function loadEpaFig2bExample() {
  const C = S.custom;
  if (C.obs.length && !confirm(`Replace the ${C.obs.length} row(s) in the table with the EPA Fig2b lab data?`)) return;
  let p;
  try { p = await api("/api/custom/epa_fig2b"); }
  catch (e) { const msg = "Could not load EPA Fig2b: " + e.message; announce(msg); toast(msg, true); return; }
  C.material = p.material; C.ra = String(p.inner_radius_cm); C.wall = String(p.wall_cm); C.units = p.units;
  C.forecastDay = String(p.forecast_day); C.waitHours = String(p.forecast_stagnation_hours ?? SAMPLE_WAIT_DEFAULT);
  C.budget = String(p.budget); C.objective = p.objective; C.threshold = p.threshold;
  C.wallUnc = false; C.sigmaEst = false; C.largeEns = false; C.flowUnc = false; C.flowRamp = false; C.sample = false; C.example = false;
  C.obs = p.observations.map((o) => ({ t_start: o.t_start, hours: +(o.tau * 24).toFixed(4), sampled: o.sampled !== false,
    result: o.sampled === false ? "" : (o.value == null ? "ND" : String(o.value)), dl: o.dl ?? "" }));
  C.notes = [p.note]; C.flushLogOk = false; C.err = null; setupRestored = false; C.dataFile = null; S.caseFileName = null;
  if (C.res && !C.stale) { C.stale = true; renderCh4(); renderCh5(); }
  renderCh2(); toast("EPA Fig2b lab data loaded (real measurements). Tick the confirmation, then Run.");
  const cb = $("#cu-flushlog"); cb?.scrollIntoView({ block: "center", behavior: "smooth" }); cb?.closest(".cu-confirm")?.classList.add("nudge"); cb?.focus({ preventScroll: true });
}
async function importCsvText(text, fileName = "") {
  const C = S.custom;
  let p;
  try { p = await api("/api/custom/parse_csv", { text }); }
  catch (e) { C.err = "CSV not imported: " + e.message; renderCh2(); resultChart?.refresh(); announce("Import failed. " + C.err); toast(C.err, true); return false; }
  C.obs = p.observations.map((o) => ({ t_start: o.t_start, hours: +(o.tau * 24).toFixed(4), sampled: o.sampled, result: o.sampled ? (o.value == null ? "ND" : String(o.value)) : "", dl: o.dl ?? "" }));
  C.notes = [`Imported ${p.n_rows} rows. Check that the units below (${UNIT_LABEL(C.units)}) match the file, then confirm the history.`, ...p.notes];
  C.flushLogOk = false; C.err = null; C.sample = false; C.example = false; C.dataFile = fileName || null; setupRestored = false; S.caseFileName = null;
  if (C.res && !C.stale) { C.stale = true; renderCh4(); }
  renderCh2(); toast(`Imported ${p.n_rows} rows from CSV`);
  return true;
}
function addPlannedTest(key) {
  const [a, b] = key.split("|").map(Number), C = S.custom;
  const lastDl = [...C.obs].reverse().find((o) => o.sampled && o.dl !== "")?.dl ?? "";
  C.obs.push({ t_start: a, hours: +(b * 24).toFixed(4), sampled: true, result: "", dl: lastDl, planned: true });
  C.obs.sort((x, y) => +x.t_start - +y.t_start);
  markStale(true); renderCh2(); scrollCh(2);
  const i = C.obs.findIndex((o) => o.planned && +o.t_start === a && o.result === "");
  setTimeout(() => document.querySelector(`#cu-table [data-i="${i}"][data-k="result"]`)?.focus({ preventScroll: true }), 500);
  toast(`Row added for day ${a}. Enter its lab result (a number or ND) when it arrives, confirm the history, then run again.`);
}
function renderEmptyCustom() {
  renderGlance();
  pause(); S.frames = null;
  const ld = $("#pipe-loading"); ld.style.display = ""; ld.textContent = "Run the analysis in chapter 02 to compute your pipe's wall profile."; $("#pipe").style.opacity = ".2";
  $("#stage-title").textContent = "Custom investigation"; $("#stage-sub").textContent = "Your pipe and measurements have not been analysed yet."; $("#chips").innerHTML = "";
  $("#readouts").innerHTML = ""; $("#segs").innerHTML = ""; $("#ticks").innerHTML = ""; $("#tl-meta").textContent = "";
  d3.select("#ev-svg").selectAll("*").remove(); EV = null;
  $("#ev-title").textContent = "Stagnation tests · your measurements"; $("#ev-sub").textContent = "nothing analysed yet"; $("#ev-key").innerHTML = "";
  $("#ch3-diag").innerHTML = `<p class="small">Run the analysis in chapter 02 to see which contamination histories fit your measurements.</p>`; $("#hist-list").innerHTML = ""; $("#marg").innerHTML = ""; applyHistFilter();
  $("#ch4-intro").innerHTML = "Run the analysis in chapter 02 to get a budgeted sampling plan for your line."; d3.select("#cand-svg").attr("height", 0).selectAll("*").remove(); $("#plan").innerHTML = "";
  $("#ch5-intro").innerHTML = ""; $("#strat").innerHTML = ""; $("#bench").innerHTML = "";
  sampleWaitCheck?.refresh();
  methodsNote?.refresh();
  resultChart?.refresh();
}

// ------------------------------------------------------------------ chapter 3: histories
function ringCanvas(cv, Cp, fr, scaleMax, size = 58) {
  const dpr = 2, s = size; cv.width = s * dpr; cv.height = s * dpr; cv.style.width = s + "px"; cv.style.height = s + "px";
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const ro = fr.outer_radius_cm, k = (s / 2 - 1) / ro;
  g.clearRect(0, 0, s, s);
  for (let j = Cp.length - 1; j >= 0; j--) {
    const v = Cp[j], t = v > 0 ? Math.max(0, Math.min(1, (Math.log10(v / scaleMax) + 3) / 3)) : 0;
    const [r, gg, b] = contaminationColor(t);
    g.beginPath(); g.arc(s / 2, s / 2, fr.r_faces[j + 1] * k, 0, Math.PI * 2); g.fillStyle = `rgb(${r * 255},${gg * 255},${b * 255})`; g.fill();
  }
  g.beginPath(); g.arc(s / 2, s / 2, fr.inner_radius_cm * k, 0, Math.PI * 2); g.fillStyle = document.body.classList.contains("cinema") ? "#171B19" : "#FBFAF6"; g.fill();
  g.strokeStyle = "rgba(27,31,28,.3)"; g.lineWidth = 0.6; g.stroke();
}
function startFrame(fr) { return fr.frames.find((x) => x.t >= -fr.t_offset - 1e-9 && x.phase !== "start") || fr.frames.at(-1); }
function roText(t) { return esc(String(t ?? "").replace(/ug\/L/g, "µg/L")); }
function pm3(v) { const x = +v; if (!isFinite(x)) return "–"; let s = x.toFixed(3); s = s.replace(/0+$/, "").replace(/\.$/, ""); return s || "0"; }
function plainMeaning(r, rangeCheck) {
  const q = r?.qoi?.quantiles || {};
  const mode = r?.mode;
  const day = mode === "epa" ? (r?.qoi?.day ?? 27) : (r?.forecast_day ?? r?.qoi?.t_start ?? 57);
  const units = r?.units || "";
  const unit = units === "ug/L" ? "µg/L" : units;
  const p = r?.qoi?.p_exceed;
  let chance = "unknown";
  if (p != null && isFinite(p)) {
    if (p <= 0.01) chance = "under 1 in 100";
    else if (p >= 0.99) chance = "over 99 in 100";
    else chance = "about " + Math.round(100 * p) + " in 100";
  }
  const plan = r?.plan || [];
  const wait = plan.length ? (plan[0].t_start ?? plan[0].day) : null;
  const parts = [
    `On day ${pm3(day)} the middle estimate is ${pm3(q.q50)} ${unit}.`,
    `The true value is likely between ${pm3(q.q05)} and ${pm3(q.q95)} ${unit}.`,
    `The chance of going above the limit is ${chance}.`,
  ];
  if (wait != null) parts.push(`The plan's first check is on day ${pm3(wait)}.`);
  let para = parts.join(" ");
  const rows = rangeCheck?.rows;
  if (Array.isArray(rows) && rows.length) {
    const first = rows[0] || {};
    const low = first.low ?? first.q05;
    const high = first.high ?? first.q95;
    para += ` If the settings change, the range moves to ${pm3(low)} to ${pm3(high)} ${unit} on the first setting.`;
  }
  return para;
}
function restsOnHtml(r) {
  const ro = r?.answer_rests_on; if (!ro) return "";
  const sens = ro.sensitivity || {};
  return `<section class="rests-on" aria-label="What this answer rests on">
    <div class="ro-head"><h3>${esc(ro.title || "What this answer rests on")}</h3><span class="ro-acts"><button class="btn ro-print" id="btn-print-report" type="button">PRINT REPORT</button><button class="btn ro-print" id="btn-save-report-file" type="button">${esc("SAVE REPORT FILE")}</button></span></div>
    <section class="what-this-means" aria-label="WHAT THIS MEANS"><h3>WHAT THIS MEANS</h3><p>${esc(plainMeaning(r, S.field.rangeCheck))}</p></section>
    <p><b>Forecast:</b> ${roText(ro.forecast_line)}${resultHelp("forecast")}</p>
    <p>${roText(ro.options_used_line)}</p>
    <p>${roText(ro.options_blocked_line)}</p>
    <p>${roText(ro.warnings_line)}</p>
    <p class="ro-sens">${roText(sens.line || ro.sensitivity_line || "")}</p>
    ${reportFileFallbackHtml()}
  </section>`;
}
function visibleHistRows() {
  return [...($("#hist-list")?.querySelectorAll(".hist") || [])].filter((row) => !row.hidden);
}
function applyHistFilter() {
  const input = $("#hist-search");
  if (!input) return;
  const rows = [...$("#hist-list").querySelectorAll(".hist")];
  const result = filterHistories(rows.map((row) => row.dataset.historySearch || ""), input.value);
  rows.forEach((row, i) => { row.hidden = !result.matched[i]; });
  const count = $("#hist-count");
  if (count) count.textContent = result.countText;
  const empty = $("#hist-empty");
  if (empty) { empty.textContent = HIST_EMPTY_TEXT; empty.hidden = !result.empty; }
}
async function renderHistList(seq = viewSeq) {
  const m = S.mode, r = R();
  if (!liveLoad(seq, m, r) || !r) return false;
  const box = $("#hist-list"); box.innerHTML = "";
  const d = r.diagnostics;
  const planSigma = d.plan_sigma ?? d.sigma;
  const wallDiag = S.mode === "custom" && r.geometry?.wall_uncertain && !r.wall_blocked
    ? ` · wall drawn 0.8×–1.25× entered (${fmt(0.8 * r.geometry.wall_cm, 3)}–${fmt(1.25 * r.geometry.wall_cm, 3)} cm)` : "";
  const wallBlockedDiag = S.mode === "custom" && r.wall_blocked ? " · wall option not used (entered wall too far from measured range); entered wall fixed" : "";
  const otherBlockedDiag = S.mode === "custom"
    ? `${r.adaptive_sigma_blocked ? " · noise option not used (fewer than 3 detected results); sigma fixed" : ""}${r.large_ensemble_blocked ? " · larger ensemble option not used (fewer than 3 tests with results); 300×90 ensemble used" : ""}` : "";
  const flowDiag = S.mode === "custom" && d.structures ? ` · Structures: ${Object.entries(d.structures).map(([k, v]) => `${k}: ${fmt(v, 2)}`).join("; ")} · Mean flow fraction: ${fmt(d.mean_flow_fraction, 2)}${d.mean_flow_slope != null ? ` · Mean flow slope: ${fmt(d.mean_flow_slope, 2)} per gap` : ""}` : "";
  const flowBlockedDiag = S.mode === "custom" && r.flow_blocked ? " · flow option blocked (stagnant soak protocol); stagnant answer used" : "";
  const howto = S.mode === "custom" ? "" : howToReadLine();
  $("#ch3-diag").innerHTML = `${howto}${restsOnHtml(r)}<p class="plain"><b>What this means:</b> ${d.mismatch ? "none of the simulated pasts matches the measurements within lab error. The model may not describe this pipe, so treat every forecast below with caution." : "at least one simulated past explains the measurements within lab error. Often several quite different ones do; where they disagree about the future, that disagreement is the uncertainty in the forecast."}</p>
    <div class="result-help-row"><span class="help-tag">Fit quality</span>${resultHelp("fit")}</div>
    <div class="stat-row"><div><div class="v">${d.n_scenarios.toLocaleString()}</div><div class="l">possible pasts simulated</div></div>
    <div><div class="v">${fmt(d.ess, 3)}</div><div class="l">effective sample size (higher = weight spread over more pasts)</div></div>
    <div><div class="v">${d.mismatch ? "found" : "none found"}</div><div class="l">model mismatch (a check on the model, not on the water)</div></div></div>
    <p class="small cu-diag-meta"><b>Diagnostics:</b> ensemble ${String(d.ensemble).replace("x", "×")} = ${d.n_scenarios.toLocaleString()} scenarios · plan sigma ${fmt(planSigma, 3)}${wallDiag}${wallBlockedDiag}${otherBlockedDiag}${flowDiag}${flowBlockedDiag}</p>
    ${S.mode === "custom" && r.geometry?.wall_uncertain && !r.wall_blocked ? `<div class="cu-wall-check"><p class="small">${esc((d.wall_check || {}).line || "WALL CHECK: checking the three wall answers...")}</p><div class="result-help-row"><span class="help-tag">Wall check</span>${resultHelp("wall")}</div></div>` : ""}
    <details class="more"><summary>Statistical detail</summary><p class="small">Mismatch test${S.mode === "custom" && r.adaptive_sigma && !r.adaptive_sigma_blocked ? " (uses the starting noise level, not the fitted noise estimate)" : ""}: largest point miss ${fmt(d.best_chi2, 2)} vs threshold ${fmt(d.chi2_threshold, 3)}. Error model: log-normal, sigma used = ${d.sigma}${S.mode === "custom" && r.adaptive_sigma && !r.adaptive_sigma_blocked ? " (estimated from leave-one-out residuals of your results, option on)" : (d.sigma > 0.15 + 1e-9 || d.sigma < 0.15 - 1e-9 ? " (floor from EPA Fig. 1 measured-vs-model scatter)" : "")}; plan sigma = ${fmt(planSigma, 3)}; non-detects are censored at DL ${d.dl} ${U()}. History ensemble: ${String(d.ensemble).replace("x", "×")} = ${d.n_scenarios.toLocaleString()} scenarios${S.mode === "custom" && r.large_ensemble && !r.large_ensemble_blocked ? " (larger ensemble option on)" : ""}${S.mode === "custom" && r.flow_ramp && !r.flow_blocked ? " (steady rising ramp mixture option on; replaces the flowing-use option)" : (S.mode === "custom" && r.flow_uncertain && !r.flow_blocked ? " (flowing-use mixture option on)" : "")}. Effective sample size = 1/Σw² over physics draws: it measures how concentrated the weights are, not how many histories fit the data.${S.mode === "custom" && (r.flow_ramp || r.flow_uncertain) && d.structures ? ` Flow mixture: ${r.flow_ramp ? "mean starting flow fraction" : "mean estimated flow fraction"} ${fmt(d.mean_flow_fraction, 2)}${r.flow_ramp && d.mean_flow_slope != null ? `, mean flow slope ${fmt(d.mean_flow_slope, 2)} per gap` : ""}; structure list ${Object.entries(d.structures).map(([k, v]) => `${k}: ${fmt(v, 2)}`).join("; ")}.` : ""}</p></details>
    ${d.warnings.map((w) => (S.mode === "custom" && w === sampleWaitWarning(QHOURS()) && !S.custom.largeEns)
      ? `<div class="callout warn wait-warn-row"><span>${esc(w)}</span><button type="button" class="btn" data-wait-big>Use a larger history ensemble</button></div>`
      : `<div class="callout warn">${esc(w)}</div>`).join("")}`;
  $("#ch3-diag").querySelectorAll("[data-wait-big]").forEach((b) => (b.onclick = useLargerEnsemble));
  for (const [i, h] of r.histories.entries()) {
    const row = document.createElement("div"); row.className = "hist" + (i === S.hist ? " sel" : "");
    row.innerHTML = `<canvas></canvas><div><div class="t"><span style="color:${HIST_COLORS[i]}">●</span> History ${i + 1}: ${fmt(h.C_exp)} ${U()} for ${fmt(h.T_exp_days, 2)} days</div>
      <div class="m">fits ${Math.round(100 * h.rel_weight)}% as well as the best match · D ${fmtD(h.D_cm2_s)} cm²/s · K ${fmt(h.K, 3)}</div></div>`;
    row.dataset.historySearch = normalizeHistoryQuery(row.textContent);
    row.tabIndex = 0; row.setAttribute("role", "button"); row.onclick = () => selectHist(i);
    row.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectHist(i); return; }
      if (!["ArrowUp", "ArrowDown", "Home", "End"].includes(e.key)) return;
      const rows = visibleHistRows(); if (!rows.length) return;
      e.preventDefault();
      const pos = rows.indexOf(row);
      const next = e.key === "Home" ? 0 : e.key === "End" ? rows.length - 1
        : (pos + (e.key === "ArrowDown" ? 1 : -1) + rows.length) % rows.length;
      rows[next]?.focus();
    };
    box.appendChild(row);
  }
  applyHistFilter();
  await Promise.all(r.histories.map(async (h, i) => {
    if (!liveLoad(seq, m, r)) return;
    try {
      const fr = await fetchFrames(h);
      if (!liveLoad(seq, m, r)) return;
      const cv = box.children[i]?.querySelector("canvas"); if (cv) ringCanvas(cv, startFrame(fr).Cp, fr, scaleMaxFor(h));
    } catch {}
  }));
  if (!liveLoad(seq, m, r)) return false;
  const mh = r.marginal_hists, names = { C_exp: `exposure conc. (${U()})`, T_exp_days: "exposure duration (d)", D_cm2_s: "diffusivity D (cm²/s)", K: "partition K" };
  const truth = m === "epa" ? { C_exp: r.truth_protocol.C0_mgL_fitted, T_exp_days: r.truth_protocol.soak_days, D_cm2_s: r.truth_protocol.D_cm2_s, K: r.truth_protocol.K } : null;
  const mg = $("#marg"); mg.innerHTML = "";
  for (const k of ["C_exp", "T_exp_days", "D_cm2_s", "K"]) {
    const h = mh[k], q = r.marginals[k];
    const div = document.createElement("div");
    div.innerHTML = `<div class="mt"><span>${names[k]}</span><span class="mono">${k === "D_cm2_s" ? fmtD(q[1]) : fmt(q[1])}</span></div>`;
    const W = 190, H = 46, svg = d3.select(div).append("svg").attr("width", W).attr("height", H);
    const n = h.post.length, x = d3.scaleLinear([0, n], [0, W]), ym = Math.max(d3.max(h.post), d3.max(h.prior));
    const y = d3.scaleLinear([0, ym], [H - 12, 2]);
    svg.selectAll(".p").data(h.prior).join("rect").attr("x", (d, i) => x(i)).attr("width", W / n - 1).attr("y", (d) => y(d)).attr("height", (d) => H - 12 - y(d)).attr("fill", "rgba(27,31,28,.12)");
    svg.selectAll(".q").data(h.post).join("rect").attr("x", (d, i) => x(i) + 1).attr("width", W / n - 3).attr("y", (d) => y(d)).attr("height", (d) => H - 12 - y(d)).attr("fill", "rgba(240,176,76,.75)");
    svg.append("line").attr("x1", 0).attr("x2", W).attr("y1", H - 12).attr("y2", H - 12).attr("stroke", "var(--rule-2)");
    const lo = h.edges[0], hi = h.edges.at(-1);
    const lab = (v) => (k === "D_cm2_s" ? fmtD(v) : fmt(v, 2));
    svg.append("text").attr("x", 0).attr("y", H - 1).attr("fill", "var(--ink-3)").style("font-size", "var(--fs-xs)").style("font-family", "var(--mono)").text(lab(lo));
    svg.append("text").attr("x", W).attr("y", H - 1).attr("text-anchor", "end").attr("fill", "var(--ink-3)").style("font-size", "var(--fs-xs)").style("font-family", "var(--mono)").text(lab(hi));
    if (truth) { const tv = truth[k]; const pos = h.log ? (Math.log(tv) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)) : (tv - lo) / (hi - lo);
      svg.append("line").attr("x1", pos * W).attr("x2", pos * W).attr("y1", 0).attr("y2", H - 12).attr("stroke", "var(--teal)").attr("stroke-dasharray", "2 2").append("title").text(`Lab protocol / Table 1: ${lab(tv)} (C0 and D are the paper's fitted values)`); }
    mg.appendChild(div);
  }
  mg.insertAdjacentHTML("beforeend", truth
    ? `<p class="small" style="grid-column:1/-1">Amber shows what is still possible after the measurements (posterior); grey shows what was possible before (prior). The dashed green line is the lab's actual protocol (Table 1), which the model never sees. The amber stays wide on exposure duration: <em>the data alone do not determine the history.</em></p>`
    : S.mode === "custom"
    ? `<p class="small" style="grid-column:1/-1">Amber shows what is still possible after your measurements (posterior); grey shows what was possible before (prior). Wide amber means your data do not pin that quantity down.</p>`
    : `<p class="small" style="grid-column:1/-1">Amber shows what is still possible after the measurements (posterior); grey shows what was possible before (prior). The simulated site's hidden truth is not shown, so nothing is tuned to it.</p>`);
  sampleWaitCheck?.refresh();
  methodsNote?.refresh();
  resultChart?.refresh();
  return true;
}

// Filter existing rows in place so typing keeps focus in the search box.
const histSearchInput = $("#hist-search");
if (histSearchInput) {
  histSearchInput.addEventListener("input", applyHistFilter);
  histSearchInput.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      if (histSearchInput.value) { histSearchInput.value = ""; applyHistFilter(); }
      return;
    }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const rows = visibleHistRows();
      if (!rows.length) return;
      e.preventDefault();
      rows[e.key === "ArrowDown" ? 0 : rows.length - 1].focus();
    }
  });
}
$("#hist-clear")?.addEventListener("click", () => {
  if (!histSearchInput) return;
  histSearchInput.value = "";
  applyHistFilter();
  histSearchInput.focus();
});

// ------------------------------------------------------------------ chapter 4: optimizer
function drawCandidates() {
  const r = R(); if (!r) return; const svg = d3.select("#cand-svg"); svg.selectAll("*").remove();
  const W = Math.max(280, $("#ch-4").clientWidth - 92);
  if (!r.candidates.length) { svg.attr("height", 0); return; }
  if (S.mode === "epa") {
    const H = 170, m = { l: 48, r: 6, t: 16, b: 30 };
    svg.attr("width", W).attr("height", H);
    const c = r.candidates, x = d3.scaleBand(c.map((d) => d.day), [m.l, W - m.r]).padding(0.25);
    const y = d3.scaleLinear([0, d3.max(c, (d) => d.reduction) * 1.15 || 1], [H - m.b, m.t]);
    svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).tickSizeOuter(0));
    svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(3, "~g").tickSizeOuter(0));
    svg.append("text").attr("class", "axlabel").attr("x", m.l).attr("y", 10).text("taller = more useful if analysed alone (expected, relative score)");
    svg.append("text").attr("class", "axlabel").attr("x", W - m.r).attr("y", H - 2).attr("text-anchor", "end").text("extraction day");
    const rank = Object.fromEntries(r.plan.map((p) => [p.day, p.rank]));
    svg.selectAll("rect.b").data(c).join("rect").attr("x", (d) => x(d.day)).attr("width", x.bandwidth()).attr("y", (d) => y(Math.max(0, d.reduction))).attr("height", (d) => y(0) - y(Math.max(0, d.reduction)))
      .attr("fill", (d) => (rank[d.day] ? "var(--teal)" : "rgba(27,31,28,.18)"))
      .on("mousemove", (e, d) => showTip(e, `<b>Day ${d.day}</b>${rank[d.day] ? ` · plan pick ${rank[d.day]}` : ""}<br>information value ${fmt(d.reduction)} (relative)<br>information ${fmt(d.eig_bits)} bits<br>predicted median ${fmt(d.pred_median)} mg/L (simulated)`)).on("mouseleave", hideTip);
    svg.selectAll("text.r").data(c.filter((d) => rank[d.day])).join("text").attr("class", "plan-num").attr("x", (d) => x(d.day) + x.bandwidth() / 2).attr("y", (d) => y(Math.max(0, d.reduction)) - 4).attr("text-anchor", "middle").text((d) => rank[d.day]);
  } else {
    const starts = [...new Set(r.candidates.map((c) => c.t_start))].sort((a, b) => a - b), taus = [...new Set(r.candidates.map((c) => c.tau))].sort((a, b) => a - b);
    const H = 56 + taus.length * 24, m = { l: 48, r: 6, t: 32, b: 22 };
    svg.attr("width", W).attr("height", H);
    const x = d3.scaleBand(starts, [m.l, W - m.r]).padding(0.08), y = d3.scaleBand(taus, [m.t, H - m.b]).padding(0.1);
    const mx = d3.max(r.candidates, (d) => d.reduction) || 1, col = d3.scaleLinear([0, mx], ["rgba(67,198,182,0.05)", "rgba(67,198,182,0.85)"]);
    const chosen = Object.fromEntries(r.plan.map((p) => [`${p.t_start}|${p.tau}`, p.rank]));
    const every = Math.max(1, Math.ceil(22 / x.bandwidth())); // thin the day labels when cells are narrow (phones)
    svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).tickValues(starts.filter((_, i) => i % every === 0)).tickSizeOuter(0));
    svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).tickFormat(TAU_LABEL).tickSizeOuter(0));
    svg.append("text").attr("class", "axlabel").attr("x", m.l).attr("y", 10).text("darker = more useful (expected)");
    svg.append("text").attr("class", "axlabel").attr("x", m.l).attr("y", 21).text("across: flush day · down: standing");
    svg.selectAll("rect.c").data(r.candidates).join("rect").attr("x", (d) => x(d.t_start)).attr("y", (d) => y(d.tau)).attr("width", x.bandwidth()).attr("height", y.bandwidth())
      .attr("fill", (d) => col(Math.max(0, d.reduction))).attr("stroke", (d) => (chosen[`${d.t_start}|${d.tau}`] ? "var(--teal)" : "none")).attr("stroke-width", 1.5)
      .on("mousemove", (e, d) => showTip(e, `<b>Flush day ${d.t_start}, ${TAU_LABEL(d.tau)} stagnation</b><br>information value ${fmt(d.reduction)} (relative)<br>information ${fmt(d.eig_bits)} bits`)).on("mouseleave", hideTip);
    svg.selectAll("text.r").data(r.candidates.filter((d) => chosen[`${d.t_start}|${d.tau}`])).join("text").attr("class", "plan-num").attr("fill", "var(--ink)")
      .attr("x", (d) => x(d.t_start) + x.bandwidth() / 2).attr("y", (d) => y(d.tau) + y.bandwidth() / 2 + 3.5).attr("text-anchor", "middle").text((d) => chosen[`${d.t_start}|${d.tau}`]);
  }
}
function plainWhy(rank) {
  const o = S.mode === "epa" ? "qoi_var" : LS().objective;
  const goal = ({ qoi_var: "narrow the forecast", exceed: "settle whether the forecast exceeds the threshold",
    history_var: "pin down how much benzene got in and for how long", eig: "tell the competing histories apart" })[o];
  return "In plain words: " + (rank === 1 ? `of all the candidate tests, its result is expected to do most to ${goal}.`
    : `if the test${rank > 2 ? "s" : ""} ranked above ${rank > 2 ? "are" : "is"} also done, this one is expected to add the most of what is left to ${goal}.`) + " (Model estimate.)";
}
function savedCasesForCompare() {
  const local = readSavedCases(customSetupStorage());
  if (local.length) return local;
  try { return importCases && typeof importCases.saved === "function" ? importCases.saved() : local; }
  catch { return local; }
}
function compareLastSavedLine(r) {
  if (!r) return "";
  if (S.mode === "field" && exampleBlocksCaseFiles()) return "";
  if (S.mode === "custom" && S.custom && (S.custom.sample || S.custom.example)) return "";
  const name = typeof S.caseFileName === "string" ? S.caseFileName.trim() : "";
  if (!name) return "";
  const q = r.qoi && r.qoi.quantiles;
  if (!q) return "";
  return runCompareLine({ name, cases: savedCasesForCompare(), currentLow: q.q05, currentHigh: q.q95, unit: U() });
}
function renderGlance() {
  const g = $("#glance"); if (!g) return; const r = R(), epa = S.mode === "epa";
  const flow = `<ol class="g-flow"><li><b>Enter results</b></li><li><b>Forecast the rebound</b></li><li><b>Pick the next test</b></li></ol>`;
  if (!r) { g.innerHTML = `${flow}<p class="g-now">Custom investigation: enter your pipe and results in <a href="#ch-2" data-go="ch-2">chapter 02</a>, or load the example there, then run.</p>`; resultChart?.refresh(); return; }
  const q = r.qoi.quantiles, p = r.plan[0];
  const noRoom = !epa && (r.diagnostics?.warnings || []).some((w) => w.startsWith("NO ROOM FOR NEW TESTS"));
  const fc = epa ? `day-27 forecast <b>${fmtR(q.q05, q.q95)} ${U()}</b> (lab-soak scale: 1 mg/L = 1,000 µg/L)` : `day-${r.qoi.t_start} forecast (${SAMPLE_WAIT_LABEL}: ${QHOURS()} hours) <b>${fmtR(q.q05, q.q95)} ${U()}</b>`;
  const nx = p ? (epa ? `analyse the <b>day-${p.day}</b> extraction` : `flush on <b>day ${p.t_start}</b>, ${TAU_LABEL(p.tau)} stagnation`) : (noRoom ? "no test fits before the forecast day" : "no test adds information");
  const src = epa ? "real EPA lab data" : S.mode === "custom" ? (S.custom.sample ? "the sample case" : "your measurements") : "a simulated site";
  const dbg = r.debug_timing ? `<p class="debug-timing" id="debug-timing">${esc(r.debug_timing)}</p>` : "";
  const cmpText = compareLastSavedLine(r);
  const cmp = cmpText ? `<p class="run-compare" id="run-compare">${esc(cmpText)}</p>` : "";
  g.innerHTML = `${flow}<p class="g-now">Now, from ${src}: ${fc} (90% interval, simulated) · next test: ${nx}. <a href="#ch-4" data-go="ch-4">Why this test ↓</a></p><div class="send-result-wrap"><button class="btn" id="send-result-btn" type="button">SEND THIS RESULT</button><textarea class="send-result-box" id="send-result-box" readonly hidden rows="6" spellcheck="false"></textarea></div>${cmp}${dbg}`;
  resultChart?.refresh();
}
function renderCh4() {
  renderGlance();
  renderRangeCheck();
  const r = R(), epa = S.mode === "epa";
  $("#budget").value = epa ? S.epa.budget : LS().budget; $("#budget-v").textContent = $("#budget").value;
  const q = r.qoi.quantiles;
  $("#ch4-intro").innerHTML = epa
    ? `<b>In short:</b> lab analyses cost money, so the model ranks the tests you could run next by how much each result is likely to shrink the uncertainty in the forecast. The most useful come first. <br><span class="small">How: which archived extractions should go to the lab next? For each candidate the optimizer simulates the result under every plausible history, plus lab noise. It then asks how much that result would narrow the <em>day-27 rebound forecast</em>, now ${fmtR(q.q05, q.q95)} mg/L (the model's 90% range: a forecast, not a measurement).</span>`
    : customAlert() + `<b>In short:</b> lab tests cost money, so the model ranks the tests you could run next by how much each result is likely to shrink the uncertainty in the forecast. The most useful come first. <br><span class="small">How: every test flushes the pipe, so each one changes all later results; the optimizer accounts for that exactly. It credits a test only for what its <em>measurement</em> teaches, not for the flush itself. Target: the first draw after standing water; ${SAMPLE_WAIT_LABEL}: ${QHOURS()} hours, starting day ${QDAY()}, now ${fmtR(q.q05, q.q95)} µg/L (the model's 90% range: a forecast, not a measurement). If the model is right, the chance of exceeding ${LS().threshold} µg/L is ${(() => { const v = r.qoi.p_exceed; return v == null || !isFinite(v) ? "unknown" : v < 0.01 ? "below 1%" : v > 0.99 ? "above 99%" : "about " + Math.round(100 * v) + "%"; })()}.</span>`;
  const introHelp = `<div class="result-help-row"><span class="help-tag">Forecast range</span>${resultHelp("forecast")}${epa ? "" : `<span class="help-tag">Sample wait</span>${resultHelp("wait")}`}</div>`;
  $("#ch4-intro").insertAdjacentHTML("beforeend", introHelp);
  drawCandidates();
  const B = +(epa ? S.epa.budget : LS().budget), n = r.plan.length, un = r.plan_meta?.unspent ?? Math.max(0, B - n);
  const noRoom = !epa && (r.diagnostics?.warnings || []).some((w) => w.startsWith("NO ROOM FOR NEW TESTS"));
  const reason = r.plan_meta?.stop_reason || (noRoom ? "no candidate test fits before the forecast day" : "no further test is expected to reduce uncertainty");
  const early = n < B
    ? (noRoom && !r.plan_meta?.stop_reason
      ? "<b>No new test fits:</b> no candidate test fits before the forecast day (a test must finish 3 days before it). Move the forecast day later to get a plan."
      : `<b>Why it stopped early:</b> ${reason}. Stopping early is a result, not an error: spending the rest is not expected to narrow the ${epa ? "day-27 forecast" : "decision"}.`)
    : B === 0 ? "The lab budget is 0, so no test is recommended. Raise the budget to see a plan." : "The full budget is used; each test is expected to add information.";
  const unit = epa ? "analyses" : "tests";
  const sum = `<div class="plan-sum ${n < B ? "short" : ""}" role="status" aria-label="Plan summary">
      <div class="ps-k"><span class="ps-v">${n}</span><span class="ps-l">of ${B} ${unit} recommended</span></div>
      <div class="ps-k"><span class="ps-v">${fmt(un, 2)}</span><span class="ps-l">budget unspent</span></div>
      <div class="ps-r">${early}</div></div>
      <div class="result-help-row ps-help"><span class="help-tag">Test plan count</span>${resultHelp("plan")}</div>`;
  const byDate = epa ? [] : [...r.plan].sort((x, y) => x.t_start - y.t_start);
  const orderNote = !epa && byDate.some((p, i) => p !== r.plan[i]) ? `<p class="small"><b>Numbers show usefulness, not the order to do them.</b> Every test flushes the pipe, so carry them out by date: ${byDate.map((p) => "day " + p.t_start).join(", ")}.</p>` : "";
  $("#plan").innerHTML = sum + orderNote + r.plan.map((p) => `<div class="step"><div class="n">${p.rank}</div><div>
      <div class="w">${epa ? `Analyse the day-${p.day} extraction` : `Day ${p.t_start}: flush, ${TAU_LABEL(p.tau)} stagnation, first draw`}</div>
      <div class="plain">${plainWhy(p.rank)}</div>
      <details class="more"><summary>The model's reasoning and scores</summary><div class="why">${p.why}</div></details>
      ${p.rank === 1 ? (S.mode === "custom" ? `<div class="acts"><button class="btn primary" data-addplan="${p.t_start}|${p.tau}" ${S.custom.stale ? "disabled" : ""}>Add this test to my table</button> <span class="note">Enter the lab result when it arrives, then run again.</span></div>`
        : `<div class="acts"><button class="btn primary" data-reveal="${epa ? p.day : p.t_start + "|" + p.tau}">${epa ? `Reveal the measured day-${p.day} EPA value and update` : "Run this test (simulated result) and update"}</button></div>`) : ""}
    </div></div>`).join("");
  $("#plan").querySelectorAll("[data-reveal]").forEach((b) => (b.onclick = () => reveal(b.dataset.reveal)));
  $("#plan").querySelectorAll("[data-addplan]").forEach((b) => (b.onclick = () => addPlannedTest(b.dataset.addplan)));
}
$("#budget").oninput = (e) => ($("#budget-v").textContent = e.target.value);
$("#budget").onchange = (e) => { if (S.mode === "epa") S.epa.budget = +e.target.value; else LS().budget = +e.target.value; refresh(); };

async function reveal(key) {
  if (activeRun) { activeRun.status.repeat(); return null; }
  const m = S.mode, before = R(); if (!before) return;
  const seq = ++viewSeq;
  const q0 = before.qoi.quantiles, firstBefore = before.plan[0];
  if (m === "epa") { const d = +key; S.epa.observed.push(d); S.epa.revealed.push(d); }
  else {
    const [a, b] = key.split("|").map(Number);
    let res;
    try { res = await api("/api/field/reveal", { t_start: a, tau: b, observations: S.field.obs, geometry: before.geometry.name }); }
    catch (e) { if (seq === viewSeq && S.mode === m) { announce(e.message); toast(e.message, true); } return; }
    if (!liveLoad(seq, m, before)) return;
    S.field.obs.push({ t_start: a, tau: b, value: res.value, dl: res.dl, source: "simulated" });
  }
  if (!(await refresh(seq)) || !liveLoad(seq, m)) return;
  const r = R(), q1 = r.qoi.quantiles, nxt = r.plan[0];
  const got = m === "epa" ? r.points.find((p) => p.day === +key) : S.field.obs.at(-1);
  const w0 = q0.q95 / q0.q05, w1 = q1.q95 / q1.q05;
  const lab = (p) => (p ? (m === "epa" ? "day " + p.day : "day " + p.t_start + " · " + TAU_LABEL(p.tau)) : "none left");
  const out = { key, value: got.value, q0, q1, w0, w1, before: lab(firstBefore), after: lab(nxt) };
  $("#reveal-out").innerHTML = `<div class="callout ok"><b>${m === "epa" ? `MEASURED (EPA): day ${key} = ${fmt(got.value)} mg/L.` : `SIMULATED result: ${got.value == null ? "non-detect (< " + got.dl + ")" : fmt(got.value) + " µg/L"}.`}</b> The histories were re-weighted.<br>
    <span class="change">90% forecast: <span class="from">${fmtR(q0.q05, q0.q95)}</span> → <span class="to">${fmtR(q1.q05, q1.q95)}</span> ${U()} (before, the top of the range was ${fmt(w0, 2)}× the bottom; now ${fmt(w1, 2)}×)</span><br>
    ${w1 < w0 ? "The forecast range got narrower after this result." : "The forecast range did not narrow. A surprising result can widen it, which can mean the earlier forecast was too confident."}<br><span class="change">Top-ranked next test: <span class="from">${out.before}</span> → <span class="to">${out.after}</span></span></div>`;
  toast("New observation added · histories re-weighted · plan recomputed");
  window.dispatchEvent(new CustomEvent("pm:reveal", { detail: out }));
  return out;
}

// ------------------------------------------------------------------ chapter 5: baselines + benchmark
function renderCh5() {
  const r = R(), epa = S.mode === "epa";
  const key = epa ? "expected_var" : "expected_objective";
  const st = r.strategies; if (!st.length) { $("#strat").innerHTML = ""; $("#bench").innerHTML = ""; return; }
  const lo = Math.min(0, d3.min(st, (s) => s[key])), mx = (d3.max(st, (s) => s[key]) - lo) || 1;
  $("#ch5-intro").innerHTML = epa
    ? `<b>What you are looking at:</b> several ways of choosing the same ${r.budget} extra analyses. Each bar is the model's <b>prediction</b> of how much uncertainty in the day-27 forecast would be left afterwards: <b>a shorter bar is better</b>. These are expectations, not results. The check against real measurements is the table below.
      <details class="more"><summary>How the predicted scores are computed</summary><p class="small">Preposterior Monte Carlo: the model simulates possible lab results for each strategy and averages the remaining forecast uncertainty. Treat it as a <em>relative</em> ranking, not a calibrated error: in simulated tests drawn from the model's own prior, the realised error was 1.3–1.5× the expected value, and it is larger when the model is wrong. All strategies start from the same data and choose from the same candidates.</p></details>`
    : `<b>What you are looking at:</b> several ways of choosing the same ${r.budget} tests. Each bar compares the model's <b>predicted</b> uncertainty left after that strategy's tests (a relative score that can be negative): <b>a shorter bar is better</b>. Bar length shows the gap from the lowest score, not an amount of uncertainty. It is an expectation from the model, not a measured result.${(() => { const o = st.find((s) => s.key === "optimizer"), b = st.filter((s) => s.key !== "optimizer" && s[key] < o?.[key]); return o && b.length ? ` <b>Here ${b.map((s) => s.name).join(" and ")} score${b.length > 1 ? "" : "s"} better than the optimizer:</b> it picks tests one at a time (greedy), which is not guaranteed to find the best set. By the model's own score, the recommended plan is not the best here: consider the higher-scoring plan too, and have any choice checked by a qualified engineer.` : ""; })()}
      <details class="more"><summary>How the predicted scores are computed</summary><p class="small">Each score is the model's expected objective after the strategy's tests, counting only what the measurements teach (not the flushing), so negative values are possible. Treat it as a <em>relative</em> ranking, not a calibrated uncertainty. All strategies start from the same data and follow the same feasibility rules and budget.</p></details>`;
  $("#strat").innerHTML = `<div class="subhead">${epa ? "Predicted: uncertainty left after testing (model expectation; shorter is better)" : "Predicted score (model expectation, relative; shorter is better)"} · ${epa ? "EPA case" : S.mode === "custom" ? "your line (model-based)" : "simulated site"}</div>` + st.map((s) => `<div class="sbar ${s.key === "optimizer" ? "opt" : s.key === "conventional" ? "conv" : ""}" title="${s.desc}">
      <span class="nm">${s.name.replace(" strawman", " rule (weak comparison)")}</span><span class="track2"><span class="fill" style="width:${Math.max(1, (100 * (s[key] - lo)) / mx)}%"></span></span><span class="val">${s[key].toFixed(3)}</span>
      <span class="days">${epa ? "days " + s.days.join(", ") : s.tests.map((t) => `d${t.t_start}·${TAU_LABEL(t.tau)}`).join("  ")}${s.key === "random" ? " (one random draw)" : ""}</span></div>`).join("");
  if (epa) renderBench(); else if (S.mode === "custom") $("#bench").innerHTML = `<p class="small">These scores are the model's own expectations for <b>your</b> line, not measured performance. Measured performance against real held-out data is shown in <b>EPA lab evidence</b> mode; under model mismatch the expectations can be badly wrong.</p>`; else $("#bench").innerHTML = `<p class="small">This comparison scores each plan against the model's own simulated futures. To score strategies against real measurements, switch to <b>EPA lab evidence</b>. There, every strategy is checked against the measured day-27 value it never saw.</p>`;
}
async function loadBench(b) {
  if (!S.epa.bench || S.epa.bench.budget !== b) S.epa.bench = await api(`/api/epa/benchmark?budget=${b}`);
  return S.epa.bench;
}
async function renderBench(seq = viewSeq) {
  const m = S.mode, r = R();
  if (m !== "epa" || !liveLoad(seq, m, r)) return;
  const b = Math.min(Math.max(S.epa.budget, 1), 6), box = $("#bench");
  if (!S.epa.bench || S.epa.bench.budget !== b) box.innerHTML = `<p class="small">Running the real-data benchmark (4 EPA pipes × 6 strategies)…</p>`;
  let B; try { B = await loadBench(b); }
  catch (e) { if (liveLoad(seq, m, r)) box.innerHTML = `<div class="callout warn">${e.message}</div>`; return; }
  if (!liveLoad(seq, m, r)) return;
  const best = d3.min(B.pooled, (p) => p.mean_log_width90);
  const pct = (le) => `${fmt(100 * (Math.exp(le) - 1), 2)}%`;
  box.innerHTML = `<div class="subhead">Measured: tested against real EPA data · 4 pipes · ${B.budget} extra analyses each</div>
    <p class="small">Here the comparison uses real measurements. Each strategy starts with days 0–3, picks ${B.budget} more, gets their measured values, then forecasts day 27, a value it never saw. <b>Median error</b>: how far the middle of the forecast was from the real value (lower is better). <b>90% width</b>: how wide the forecast range was, as top ÷ bottom (narrower is better, as long as it still contains the real value). <b>Coverage</b>: how often the range contained the real value (it should be near 90%).</p>
    <table class="data" aria-label="EPA benchmark comparison"><thead><tr><th>strategy</th><th>median error</th><th>90% width</th><th>coverage</th></tr></thead><tbody>
    <tr><td class="txt">No extra analyses</td><td>${pct(B.no_extra.mean_abs_log_err)}</td><td>×${fmt(Math.exp(B.no_extra.mean_log_width90), 3)}</td><td>${fmt(B.no_extra.coverage90 * 100, 3)}%</td></tr>
    ${B.pooled.map((p) => `<tr class="${p.strategy === "optimizer" ? "is-obs" : ""}"><td class="txt">${p.name}</td><td>${pct(p.mean_abs_log_err)}</td><td>×${fmt(Math.exp(p.mean_log_width90), 3)}${p.mean_log_width90 === best ? " ◂ narrowest" : ""}</td><td>${fmt(p.coverage90 * 100, 3)}%</td></tr>`).join("")}
    </tbody></table>
    <div class="callout">${honestRead(B)} <span style="color:var(--ink-3)">${B.caveat}</span></div>`;
}
function honestRead(B) {
  const o = B.pooled.find((p) => p.strategy === "optimizer"), c = B.pooled.find((p) => p.strategy === "conventional");
  const narrower = o.mean_log_width90 < c.mean_log_width90, moreAcc = o.mean_abs_log_err < c.mean_abs_log_err;
  return `<b>Honest read:</b> ${narrower ? "the optimizer's forecast ranges are narrower than the conventional 72-h choice's" : "the conventional choice's forecast ranges are at least as narrow as the optimizer's"}${moreAcc ? ", and its median error is smaller." : ", <b>but the conventional choice has the smaller median error here</b>."} Coverage: optimizer ${fmt(o.coverage90 * 100, 3)}%, conventional ${fmt(c.coverage90 * 100, 3)}%.`;
}

// ------------------------------------------------------------------ chapter 7 + export
function renderStatic() {
  $("#lim").innerHTML = S.meta.limitations.map((l) => `<li>${l}</li>`).join("");
  $("#refs").innerHTML = S.meta.references.map((r) => `<div>${r.replace(/doi:(\S+)/, (m, d) => `<a href="https://doi.org/${d.replace(/[.,]$/, "")}" target="_blank" rel="noopener">doi:${d}</a>`)}</div>`).join("") +
    `<div>Field context: OHA 2020; ASCE 2021 (Santa Rosa / Paradise); Solomon et al. 2021. See research/ in the repository.</div>` +
    `<div class="callout warn"><b>Independent test:</b> on an independent lab dataset (Huang 2018, Purdue; crude-oil-contaminated water) the EPA physics did <b>not</b> reproduce the measurements. The tool flags model mismatch from the 3rd sample and marks 1–2-sample forecasts provisional. See results/independent_huang2018.md and submission/limitations_register.md in the repository.</div>`;
}
async function printReport() {
  const r = R(); if (!r) return toast("Load a file first.", true);
  if (S.mode === "custom" && S.custom.stale) return toast("Your inputs changed since the last analysis. Run the analysis again before printing.", true);
  if (S.mode === "custom" && S.custom.res?.answer_rests_on?.sensitivity?.status === "checking")
    return toast("The option check is still running. Try printing again in a moment.", true);
  const w = window.open("", "_blank");
  if (!w) return toast("Allow pop-ups to open the print report.", true);
  const payload = { state: r };
  const noteSrc = methodsNoteSource();
  if (noteSrc) {
    if (noteSrc.data_file) payload.data_file = noteSrc.data_file;
    if (noteSrc.sample) payload.sample = true;
    if (noteSrc.limit_unit) payload.limit_unit = noteSrc.limit_unit;
    if (noteSrc.rows_read != null) payload.rows_read = noteSrc.rows_read;
    if (noteSrc.read_seconds != null) payload.read_seconds = noteSrc.read_seconds;
    if (noteSrc.rows_in_file != null) payload.rows_in_file = noteSrc.rows_in_file;
    if (noteSrc.truncated) payload.truncated = true;
  }
  if (S.caseBuild) { payload.case_build = S.caseBuild.saved; payload.case_note = S.caseBuild.note; }
  if (S.field.rangeCheck) payload.range_check = S.field.rangeCheck;
  busy(true);
  try {
    const res = await fetch("/api/report", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    const html = await res.text();
    w.document.open(); w.document.write(html); w.document.close(); w.focus();
    toast("Print report opened");
  } catch (e) { try { w.close(); } catch {} const detail = String(e && e.message ? e.message : "unknown error").trim().replace(/[.\s]+$/, ""); toast(`Report failed: ${detail}. Try again.`, true); } finally { busy(false); }
}
async function printLimits() {
  const w = window.open("", "_blank");
  if (!w) return toast("Allow pop-ups to open the limits print page.", true);
  busy(true);
  try {
    const res = await fetch(LIMITS_PRINT_URL, { headers: { Accept: "text/html" } });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    const html = await res.text();
    w.document.open(); w.document.write(html); w.document.close(); w.focus();
    toast("Limits print page opened");
  } catch (e) { try { w.close(); } catch {} const detail = String(e && e.message ? e.message : "unknown error").trim().replace(/[.\s]+$/, ""); toast(`Limits print failed: ${detail}. Try again.`, true); } finally { busy(false); }
}
$("#btn-report").onclick = printReport;
$("#ch3-diag").addEventListener("click", (e) => { if (e.target.closest("#btn-print-report")) printReport(); });

async function exportPlan() {
  const r = R(); if (!r) return toast(S.mode === "custom" ? "Run the analysis first: there is no plan to export yet." : "Nothing to export yet.", true);
  if (S.mode === "custom" && S.custom.stale) return toast("Your inputs changed since the last analysis. Run the analysis again before exporting.", true);
  if (S.mode === "custom" && S.custom.res?.geometry?.wall_uncertain && !S.custom.res?.wall_blocked && S.custom.res.diagnostics?.wall_check?.status === "checking")
    return toast("The wall check is still running. Try exporting again in a moment.", true);
  if (S.mode === "custom" && S.custom.res?.answer_rests_on?.sensitivity?.status === "checking")
    return toast("The option check is still running. Try exporting again in a moment.", true);
  busy(true);
  try {
    const res = await fetch("/api/export", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ state: r }) });
    if (!res.ok) throw new Error((await res.json()).detail);
    download(await res.blob(), `pipememory_${S.mode === "custom" ? "custom_investigation" : S.mode === "field" ? "field_scenario" : "epa_example"}_plan.md`);
    toast("Investigation plan exported");
  } catch (e) { const detail = String(e && e.message ? e.message : "unknown error").trim().replace(/[.\s]+$/, ""); toast(`Export failed: ${detail}. Try again.`, true); } finally { busy(false); }
}
function download(blob, name) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
function downloadReportFile(html, name) {
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const a = document.createElement("a");
  const url = URL.createObjectURL(blob);
  try {
    a.href = url; a.download = name; a.style.display = "none"; document.body.appendChild(a); a.click();
  } finally {
    try { a.remove?.(); } catch {}
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }
  return true;
}
$("#btn-export").onclick = exportPlan; $("#btn-export-2").onclick = exportPlan;
$("#btn-export-json").onclick = () => !R() ? toast("Nothing to export yet.", true) : download(new Blob([JSON.stringify(R(), null, 1)], { type: "application/json" }), "pipememory_state.json");

// ------------------------------------------------------------------ case files (save / open)
function caseFilename(scenario, raw) {
  let name = String(raw ?? "").trim().replace(/[\\/:*?"<>|\u0000-\u001f]+/g, "-").replace(/\s+/g, " ");
  name = name.replace(/^\.+/, "").replace(/[. ]+$/, "").slice(0, 80).trim();
  if (!name) name = `pipememory-${scenario}-case.json`;
  else if (!/\.[A-Za-z0-9]{1,8}$/.test(name)) name += ".json";
  return name;
}
function caseNote(text, err = false) {
  const el = $("#case-note"); if (!el) return;
  el.textContent = text || "";
  el.hidden = !text;
  el.classList.toggle("warn", !!err && !!text);
}
function casePayload() {
  const r = R(); if (!r) return null;
  const slow_path = !!S.slowPath;
  if (S.mode === "epa") {
    return { scenario: "epa",
      inputs: { sheet: S.epa.sheet, observed_days: [...S.epa.observed].map(Number).sort((a, b) => a - b), budget: +S.epa.budget },
      options: { reveal_target: !!S.epa.revealTarget, show_holdout: !!S.epa.showHoldout, slow_path }, results: r };
  }
  if (S.mode === "field") {
    const observations = S.field.obs.map((o) => ({
      t_start: +o.t_start, tau: +o.tau,
      value: o.value === "" || o.value == null ? null : +o.value,
      dl: o.dl === "" || o.dl == null ? null : +o.dl,
      sampled: o.sampled !== false, source: o.source || "user",
    }));
    return { scenario: "field",
      inputs: { observations, geometry: S.field.geometry, budget: +S.field.budget, objective: S.field.objective,
        threshold: +S.field.threshold, forecast_stagnation_hours: +S.field.waitHours,
        forecast_day: +S.field.forecastDay, limit_unit: S.field.limitUnit === "mg/L" ? "mg/L" : "ug/L", data_unit: S.field.dataUnit === "mg/L" ? "mg/L" : "ug/L" },
      options: { flush_log_ok: !!S.field.flushLogOk, slow_path }, results: r,
      range_check: S.field.rangeCheck || null };
  }
  const C = S.custom;
  const observations = C.obs.map((o) => {
    if (o.sampled === false) return { t_start: +o.t_start, tau: +o.hours / 24, value: null, dl: null, sampled: false, source: "user" };
    const pr = parseResult(o.result), dl = o.dl === "" || o.dl == null ? pr.lt : +o.dl;
    return { t_start: +o.t_start, tau: +o.hours / 24, value: pr.value ?? null, dl, sampled: true, source: "user" };
  });
  return { scenario: "custom",
    inputs: { units: C.units, material: C.material, inner_radius_cm: +C.ra, wall_cm: +C.wall,
      forecast_day: +C.forecastDay, forecast_stagnation_hours: +C.waitHours, budget: +C.budget,
      objective: C.objective, threshold: +C.threshold, observations },
    options: { flush_log_confirmed: !!C.flushLogOk, wall_uncertain: !!C.wallUnc, adaptive_sigma: !!C.sigmaEst,
      large_ensemble: !!C.largeEns, flow_uncertain: !!C.flowUnc, flow_ramp: !!C.flowRamp, wide_range: !!C.wideRange, slow_path }, results: r };
}
function rememberWaitCase(result, scenario, inputs, options) {
  if (result && scenario !== "epa") WAIT_CASES.set(result, { scenario, inputs, options });
}
function rememberNoteContext(result, scenario, ctxOverride = null, note = null) {
  if (!result) return;
  if (ctxOverride) {
    NOTE_CONTEXT.set(result, {
      data_file: ctxOverride.data_file || null, sample: !!ctxOverride.sample, example: !!ctxOverride.example, note: note || null,
      rows_read: ctxOverride.rows_read ?? null, read_seconds: ctxOverride.read_seconds ?? null,
      rows_in_file: ctxOverride.rows_in_file ?? null, truncated: !!ctxOverride.truncated,
    });
    return;
  }
  let data_file = null, sample = false, example = false, rows_read = null, read_seconds = null, rows_in_file = null, truncated = false;
  if (scenario === "field") {
    data_file = S.field.file && !S.field.file.error && S.field.file.name ? String(S.field.file.name) : null;
    example = !!(S.field.file && S.field.file.example === true);
    const chk = S.field.file?.check;
    if (data_file && chk && chk.ok === true) {
      rows_read = Number.isInteger(chk.rows_read) ? chk.rows_read : null;
      read_seconds = Number.isFinite(chk.seconds) ? chk.seconds : null;
      rows_in_file = Number.isInteger(chk.rows_in_file) ? chk.rows_in_file : null;
      truncated = chk.cut === true;
    }
  } else if (scenario === "custom") {
    data_file = S.custom.dataFile ? String(S.custom.dataFile) : null;
    sample = !!S.custom.sample;
  }
  NOTE_CONTEXT.set(result, { data_file, sample, example, note: null, rows_read, read_seconds, rows_in_file, truncated });
}
function noteContextFor(result) {
  return NOTE_CONTEXT.get(result) || { data_file: null, sample: false, example: false, note: null,
    rows_read: null, read_seconds: null, rows_in_file: null, truncated: false };
}
function noteKeyFor(result) {
  if (!result) return 0;
  if (!NOTE_KEYS.has(result)) NOTE_KEYS.set(result, ++noteKeySeq);
  return NOTE_KEYS.get(result);
}
function methodsNoteSource() {
  const r = R();
  if (!r) return null;
  if (S.mode === "custom" && (S.custom.stale || S.custom.err)) return null;
  const ctx = noteContextFor(r);
  const restored = RESTORED_RESULTS.has(r);
  const limitUnit = S.mode === "field" ? (S.field.limitUnit === "mg/L" ? "mg/L" : "ug/L") : null;
  const dataUnit = S.mode === "field" ? (S.field.dataUnit === "mg/L" ? "mg/L" : "ug/L") : null;
  return {
    key: `${noteKeyFor(r)}|${ctx.data_file || ""}|${ctx.sample ? 1 : 0}|${ctx.example ? 1 : 0}|${ctx.rows_read ?? ""}|${ctx.read_seconds ?? ""}|${ctx.rows_in_file ?? ""}|${ctx.truncated ? 1 : 0}|${limitUnit || ""}|${dataUnit || ""}`,
    state: r, data_file: ctx.data_file, sample: ctx.sample, limit_unit: limitUnit, data_unit: dataUnit,
    rows_read: ctx.rows_read ?? null, read_seconds: ctx.read_seconds ?? null,
    rows_in_file: ctx.rows_in_file ?? null, truncated: !!ctx.truncated,
    note: restored ? ctx.note || null : null,
    quiet: restored,
  };
}
function reportFileCaseName(noteSrc) {
  if (typeof S.caseFileName === "string" && S.caseFileName.trim()) return S.caseFileName;
  if (noteSrc && noteSrc.data_file) return String(noteSrc.data_file);
  return "";
}
function reportFileSource() {
  const noteSrc = methodsNoteSource();
  if (!noteSrc) return null;
  return {
    state: noteSrc.state, data_file: noteSrc.data_file, sample: noteSrc.sample, limit_unit: noteSrc.limit_unit || null,
    rows_read: noteSrc.rows_read ?? null, read_seconds: noteSrc.read_seconds ?? null,
    rows_in_file: noteSrc.rows_in_file ?? null, truncated: !!noteSrc.truncated,
    caseName: reportFileCaseName(noteSrc),
    case_build: S.caseBuild?.saved || null,
    case_note: S.caseBuild?.note || null,
  };
}
function waitCheckSource() {
  const r = R();
  if (!r || S.mode === "epa") return null;
  if (S.mode === "custom" && (S.custom.stale || S.custom.err)) return null;
  const snap = WAIT_CASES.get(r);
  if (!snap) return null;
  const ctx = noteContextFor(r);
  const payload = ctx.rows_in_file && (ctx.rows_in_file > 40 || ctx.truncated)
    ? { ...snap, rows_in_file: ctx.rows_in_file, truncated: !!ctx.truncated }
    : snap;
  return { result: r, payload, quiet: RESTORED_RESULTS.has(r) };
}
function resultChartSource() {
  const r = R();
  if (!r) return null;
  if (S.mode === "custom" && (S.custom.stale || S.custom.err)) return null;
  return { result: r, mode: S.mode, quiet: RESTORED_RESULTS.has(r) };
}

// Save the finished run in this browser only after its methods note is ready.
// A stale, failed or replaced run never overwrites the stored good run.
async function saveLastRunIfFinished(seq, m, res) {
  if (!res || seq !== viewSeq || S.mode !== m || R() !== res) return null;
  if (m === "field" && exampleBlocksCaseFiles()) return null;
  if (m === "custom" && (S.custom.stale || S.custom.err)) return null;
  const noteP = methodsNote?.refresh();
  const note = await Promise.resolve(noteP);
  if (!note || seq !== viewSeq || S.mode !== m || R() !== res) return null;
  if (m === "custom" && (S.custom.stale || S.custom.err)) return null;
  const payload = casePayload();
  if (!payload || payload.results !== res) return null;
  const ctx = noteContextFor(res);
  const record = lastRunRecord({
    scenario: payload.scenario, inputs: payload.inputs, options: payload.options, results: res,
    data_file: ctx.data_file, sample: ctx.sample, methods_note: note,
  });
  if (!record) return null;
  const saved = writeLastRun(lastRunStorage(), record);
  clearDataCheck(lastRunStorage());
  if (saved) lastRunBar?.hide();
  return saved;
}

// A chosen Field file stays as a read-only Data check across a refresh while no run has finished.
// It is restored before the default run so showing it never starts an analysis.
function restorePendingDataCheck() {
  let rec = null;
  try { rec = readDataCheck(lastRunStorage()); } catch { rec = null; }
  if (!rec) return false;
  const check = { ...rec.check, name: rec.name };
  S.mode = "field"; S.hist = 0; S.caseBuild = null; S.frames = null;
  document.querySelector(".intro")?.remove();
  $("#mode-epa").setAttribute("aria-pressed", "false");
  $("#mode-field").setAttribute("aria-pressed", "true");
  $("#mode-custom").setAttribute("aria-pressed", "false");
  document.body.dataset.mode = "field";
  if (Array.isArray(rec.observations) && rec.observations.length) S.field.obs = structuredClone(rec.observations);
  if (rec.forecast_day != null) S.field.forecastDay = String(rec.forecast_day);
  S.field.limitUnit = rec.limit_unit === "mg/L" ? "mg/L" : "ug/L";
  S.field.dataUnit = rec.data_unit === "mg/L" ? "mg/L" : "ug/L";
  S.field.file = { name: rec.name, check, warnings: Array.isArray(rec.warnings) ? rec.warnings : [], columns: rec.columns || { day: "day", value: "value" } };
  S.field.file.has_own_limits = !!(rec.has_own_limits || check.has_own_limits);
  S.field.file.own_limit_min = rec.own_limit_min != null ? rec.own_limit_min : check.own_limit_min;
  S.field.file.own_limit_max = rec.own_limit_max != null ? rec.own_limit_max : check.own_limit_max;
  if (rec.error) S.field.file.error = rec.error;
  if (!rec.error) S.field.file.startLine = warningAnnouncement(rec.name, S.field.file.warnings);
  resetFieldRowUndo();
  S.field.res = null; S.field.pending = false; S.field.dataChanged = false; S.field.userRan = false;
  renderCh2();
  const ld = $("#pipe-loading");
  if (ld) { ld.style.display = ""; ld.textContent = "Check the data file below, then press Run analysis to run the analysis."; }
  const st = $("#stage-title"); if (st) st.textContent = "Field scenario";
  const ss = $("#stage-sub"); if (ss) ss.textContent = "Data file chosen. No run has started yet.";
  const line = S.field.file.warnings.length ? warningAnnouncement(rec.name, S.field.file.warnings) : "";
  const checkLine = dataCheckAnnouncement(check);
  announce(line ? `${checkLine} ${line}` : checkLine);
  announceCutCheck(check);
  return true;
}

// On page load, show the stored run the same way as a finished run, with the line at the top.
// Damage or an unknown version reads as null and the page starts clean with no error shown.
async function restoreLastRun() {
  const record = readLastRun(lastRunStorage());
  if (!record) return false;
  const c = lastRunCase(record);
  if (!c) return false;
  const seq = ++viewSeq;
  lastRunBar?.show();
  try {
    const ok = await applyOpenedCase(c, seq, { lastRun: true });
    if (!ok) { lastRunBar?.hide(); return false; }
    return true;
  } catch {
    lastRunBar?.hide();
    methodsNote?.clear();
    sampleWaitCheck?.clear();
    S.mode = "epa"; S.epa.res = null; S.field.res = null; S.custom.res = null;
    S.epa.pending = false; S.field.pending = false;
    const me = $("#mode-epa"), mf = $("#mode-field"), mc = $("#mode-custom");
    me?.setAttribute("aria-pressed", "true"); mf?.setAttribute("aria-pressed", "false"); mc?.setAttribute("aria-pressed", "false");
    document.body.dataset.mode = "epa";
    caseNote("", false);
    return false;
  }
}
async function downloadCase(payload, rawName, rawNote = "") {
  if (S.mode === "field" && exampleBlocksCaseFiles()) {
    toast(EXAMPLE_SAVE_REASON, true);
    announce(EXAMPLE_SAVE_REASON);
    return false;
  }
  const name = caseFilename(payload.scenario, rawName);
  const note = cleanSavedNote(rawNote);
  try {
    const body = note ? { ...payload, note } : payload;
    const res = await api("/api/case/save", body);
    download(new Blob([res.text], { type: "application/json" }), name);
    let savedAt = "";
    try { savedAt = String(JSON.parse(res.text).saved_at ?? ""); } catch {}
    const row = res.saved_case && typeof res.saved_case === "object" ? res.saved_case : {};
    const record = {
      ...row,
      case_name: name,
      saved_at: String(row.saved_at ?? savedAt).trim(),
      note,
      case_text: typeof res.text === "string" ? res.text : "",
    };
    let stored = true;
    if (importCases && typeof importCases.addSavedCase === "function") {
      stored = !!importCases.addSavedCase(record);
    } else {
      const list = readSavedCases(customSetupStorage());
      const at = list.findIndex((c) => String(c?.case_name ?? "").trim() === record.case_name
        && String(c?.saved_at ?? "").trim() === record.saved_at);
      if (at >= 0 && list[at].note === record.note && list[at].case_text === record.case_text) list[at] = record;
      else list.push(record);
      stored = writeSavedCases(customSetupStorage(), list.slice(-500));
      if (!stored) { toast(SAVED_CASES_STORE_FAIL, true); announce(SAVED_CASES_STORE_FAIL); }
    }
    if (!stored) return false;
    S.caseFileName = name;
    toast(`Case saved: ${name}`);
    return true;
  } catch (e) {
    caseNote(e.message, true); toast(e.message, true);
    return false;
  }
}
let saveOpener = null;
function openSaveDialog() {
  if (exampleBlocksCaseFiles()) {
    toast(EXAMPLE_SAVE_REASON, true);
    announce(EXAMPLE_SAVE_REASON);
    return;
  }
  const payload = casePayload();
  if (!payload) { toast(`Run the ${S.mode === "custom" ? "analysis" : "forecast"} first: there is no case to save yet.`, true); return; }
  if (S.mode === "custom" && S.custom.stale) { toast("Your inputs changed since the last analysis. Run the analysis again before saving.", true); return; }
  const dlg = $("#case-save-dlg"), inp = $("#case-filename"), noteInp = $("#case-note-input");
  saveOpener = document.activeElement && document.activeElement !== document.body ? document.activeElement : $("#btn-save-case");
  dlg._payload = payload;
  inp.value = `pipememory-${S.mode}-case.json`;
  if (noteInp) noteInp.value = "";
  if (typeof dlg.showModal === "function") { dlg.showModal(); inp.focus(); inp.select(); }
  else { const name = prompt("File name", inp.value); if (name != null) downloadCase(payload, name, noteInp?.value ?? ""); }
}
$("#btn-save-case").onclick = openSaveDialog;
$("#case-save-form").onsubmit = async (e) => {
  e.preventDefault();
  const dlg = $("#case-save-dlg"), payload = dlg._payload;
  if (!payload) return;
  const ok = await downloadCase(payload, $("#case-filename").value, $("#case-note-input")?.value ?? "");
  if (ok) dlg.close();
};
$("#case-save-cancel").onclick = () => $("#case-save-dlg").close();
$("#case-save-dlg").addEventListener("close", () => {
  $("#case-save-dlg")._payload = null;
  const noteInp = $("#case-note-input"); if (noteInp) noteInp.value = "";
  const target = saveOpener || $("#btn-save-case"); saveOpener = null;
  if (target && typeof target.focus === "function") target.focus();
});

let compareOpener = null;
function openCompareDialog() {
  const dlg = $("#compare-dlg");
  if (!dlg || typeof dlg.showModal !== "function") { toast("Compare needs a modern browser.", true); return; }
  $("#compare-form").reset();
  const msg = $("#compare-msg"); if (msg) msg.textContent = "";
  compareOpener = document.activeElement && document.activeElement !== document.body ? document.activeElement : $("#btn-compare");
  dlg.showModal();
}
$("#btn-compare").onclick = openCompareDialog;
$("#compare-cancel").onclick = () => $("#compare-dlg").close();
$("#compare-dlg").addEventListener("close", () => { $("#compare-form").reset(); const m = $("#compare-msg"); if (m) m.textContent = ""; const target = compareOpener || $("#btn-compare"); compareOpener = null; if (target && typeof target.focus === "function") target.focus(); });
$("#compare-form").onsubmit = async (e) => {
  e.preventDefault();
  const fa = $("#compare-file-a").files[0], fb = $("#compare-file-b").files[0];
  const msg = $("#compare-msg");
  if (!fa || !fb) {
    const text = "Choose both case files: one for Case A and one for Case B.";
    if (msg) msg.textContent = text;
    toast(text, true); return;
  }
  const w = window.open("", "_blank");
  if (!w) { const text = "Allow pop-ups to open the comparison page."; if (msg) msg.textContent = text; toast(text, true); return; }
  busy(true);
  try {
    let ta = "", tb = "";
    try { ta = await fa.text(); } catch {}
    try { tb = await fb.text(); } catch {}
    const res = await fetch("/api/compare", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ a: { name: fa.name, text: ta }, b: { name: fb.name, text: tb } }),
    });
    if (!res.ok) { let m = res.statusText; try { m = (await res.json()).detail || m; } catch {} throw new Error(m); }
    const html = await res.text();
    w.document.open(); w.document.write(html); w.document.close(); w.focus();
    $("#compare-dlg").close();
    toast("Comparison opened");
  } catch (err) {
    try { w.close(); } catch {}
    const detail = String(err && err.message ? err.message : "unknown error").trim().replace(/[.\s]+$/, "");
    const text = `Compare failed: ${detail}. Try again.`;
    if (msg) msg.textContent = text;
    toast(text, true);
  } finally { busy(false); }
};

let helpOpener = null;
function helpOpenerTarget(trigger = null) {
  return trigger || (document.activeElement && document.activeElement !== document.body ? document.activeElement : $("#btn-help"));
}
function helpReturnFocus() {
  const target = helpOpener;
  helpOpener = null;
  if (target && (typeof document.contains !== "function" || document.contains(target)) && typeof target.focus === "function") target.focus();
  else $("#btn-help")?.focus();
}
function closeHelp() {
  const dlg = $("#help-dlg"); if (!dlg) return;
  if (typeof dlg.close === "function") {
    if (dlg.open) { dlg.close(); return; }
  } else { dlg.removeAttribute("open"); }
  helpReturnFocus();
}
function openHelp(trigger = null) {
  const dlg = $("#help-dlg"); if (!dlg) return;
  if (!dlg.open) helpOpener = helpOpenerTarget(trigger);
  if (typeof dlg.showModal === "function") { if (!dlg.open) dlg.showModal(); }
  else dlg.setAttribute("open", "");
  $("#help-close")?.focus();
}
$("#btn-help").onclick = (e) => { e.preventDefault(); openHelp(e.currentTarget || $("#btn-help")); };
$("#help-close").onclick = closeHelp;
$("#help-dlg").addEventListener("close", helpReturnFocus);
$("#help-dlg").addEventListener("cancel", (e) => { e.preventDefault(); closeHelp(); });
$("#help-dlg").addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); closeHelp(); } });
$("#help-dlg").addEventListener("click", (e) => { if (e.target === $("#help-dlg")) closeHelp(); });
$("#help-sample")?.addEventListener("click", () => {
  closeHelp();
  trySampleCase();
});

// Words used here: open Help at the glossary word for a Field label question mark.
function openGlossaryTerm(targetId) {
  const trigger = arguments[1] || null;
  const dlg = $("#help-dlg"); if (!dlg) return;
  if (!dlg.open) helpOpener = helpOpenerTarget(trigger);
  if (typeof dlg.showModal === "function") { if (!dlg.open) dlg.showModal(); }
  else dlg.setAttribute("open", "");
  const put = () => {
    const target = document.getElementById(targetId);
    if (!target) { $("#help-close")?.focus(); return; }
    try { target.scrollIntoView({ block: "center" }); } catch {}
    try { target.focus({ preventScroll: true }); } catch { try { target.focus(); } catch {} }
  };
  put();
  if (typeof setTimeout === "function") setTimeout(() => { if (dlg.open) put(); }, 0);
}
wireGlossary({ doc: document, openAt: openGlossaryTerm });

// "Check this copy" panel: runs the same four local cases as /selfcheck, one after another.
wireCheckCopy({
  dialog: $("#check-copy-dlg"), rows: $("#check-copy-rows"), summary: $("#check-copy-summary"),
  openButton: $("#btn-check-copy"), closeButton: $("#check-copy-close"),
  announce,
  runCase: async (key) => {
    const res = await fetch(CHECK_CASE_URL + encodeURIComponent(key), {
      cache: "no-store", headers: { Accept: "application/json" },
    });
    if (!res.ok) throw new Error("Case could not run");
    return res.json();
  },
});

// Plain-English help on the result parts: one open at a time, Escape closes to the button.
wireResultHelp(document);

// "What is new" panel: reads the top of the app's own CHANGELOG.md from this server.
wireWhatsNew({
  dialog: $("#whats-new-dlg"), body: $("#whats-new-body"),
  openButton: $("#btn-whats-new"), closeButton: $("#whats-new-close"),
  announce,
  load: async () => {
    const res = await fetch(WHATS_NEW_URL, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error("No change list");
    return res.json();
  },
});

// TREND view: show how one saved case changed over its saved runs.
const trendDialog = $("#trend-dlg");
const trendClose = $("#trend-close");
const trendButton = $("#btn-trend");
if (trendButton && trendDialog && typeof trendDialog.showModal === "function") {
  trendButton.addEventListener("click", (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    trendDialog.showModal();
  });
}
if (trendClose && trendDialog) {
  trendClose.addEventListener("click", () => trendDialog.close());
}
window.PM = window.PM || {};
window.PM.trend = Trend;

// Limits panel: fixed text in the page, no case read and no computed number.
wireLimits({
  dialog: $("#limits-dlg"),
  openers: [$("#limits-link-footer"), $("#limits-link-help")],
  closeButton: $("#limits-close"), copyButton: $("#limits-copy"), printButton: $("#limits-print"),
  fallback: $("#limits-fallback"), box: $("#limits-copy-box"),
  announce,
  notify: (line, isError) => toast(line, isError),
  copyText: copyPlainText,
  printPage: printLimits,
});

async function applyOpenedCase(c, seq = null, opts = {}) {
  if (activeRun) abortActiveRunSilently();
  if (typeof seq !== "number") seq = ++viewSeq;
  if (seq !== viewSeq) return false;
  const fromLastRun = !!opts.lastRun;
  const sc = c.scenario, inp = c.inputs, opt = c.options;
  pause();
  S.slowPath = !!opt.slow_path;
  const sp = $("#slow-path"); if (sp) sp.checked = S.slowPath;
  S.mode = sc; S.hist = 0; S.frames = null;
  if (sc === "epa") {
    S.epa.sheet = inp.sheet; S.epa.observed = [...inp.observed_days]; S.epa.budget = inp.budget;
    S.epa.revealTarget = !!opt.reveal_target; S.epa.showHoldout = !!opt.show_holdout;
    S.epa.revealed = []; S.epa.res = c.results; S.epa.bench = null; S.epa.pending = false;
  } else if (sc === "field") {
    S.field.obs = inp.observations.map((o) => ({ ...o }));
    S.field.geometry = inp.geometry; S.field.budget = inp.budget; S.field.objective = inp.objective;
    S.field.threshold = inp.threshold; S.field.waitHours = String(inp.forecast_stagnation_hours);
    S.field.forecastDay = String(inp.forecast_day ?? c.results?.qoi?.t_start ?? FIELD_FORECAST_DEFAULT);
    S.field.limitUnit = inp.limit_unit === "mg/L" ? "mg/L" : "ug/L";
    S.field.dataUnit = inp.data_unit === "mg/L" ? "mg/L" : "ug/L";
    S.field.file = null; S.field.flushLogOk = !!opt.flush_log_ok; S.field.res = c.results; S.field.pending = false; S.field.dataChanged = false; S.field.userRan = true;
    resetFieldRowUndo();
    S.field.rangeCheck = c.range_check || null;
    S.field.rangeRows = (c.range_check && Array.isArray(c.range_check.rows)) ? c.range_check.rows.map((x) => ({ label: x.label, q: { q05: x.low, q95: x.high } })) : [];
    renderRangeCheck();
  } else {
    const C = S.custom;
    C.obs = inp.observations.map((o) => ({
      t_start: o.t_start, hours: String(+(o.tau * 24).toPrecision(12)),
      sampled: o.sampled !== false,
      result: o.sampled === false ? "" : (o.value == null ? "ND" : String(o.value)),
      dl: o.sampled === false || o.dl == null ? "" : String(o.dl),
      source: "user",
    }));
    C.units = inp.units; C.material = inp.material; C.ra = String(inp.inner_radius_cm); C.wall = String(inp.wall_cm);
    C.forecastDay = String(inp.forecast_day); C.waitHours = String(inp.forecast_stagnation_hours);
    C.budget = String(inp.budget); C.objective = inp.objective; C.threshold = String(inp.threshold);
    C.flushLogOk = !!opt.flush_log_confirmed; C.wallUnc = !!opt.wall_uncertain; C.sigmaEst = !!opt.adaptive_sigma;
    C.largeEns = !!opt.large_ensemble; C.flowUnc = !!opt.flow_uncertain; C.flowRamp = !!opt.flow_ramp; C.wideRange = !!opt.wide_range;
    C.res = c.results; C.stale = false; C.err = null; C.notes = []; C.sample = fromLastRun ? !!c.sample : false; C.example = false;
    C.dataFile = fromLastRun && c.data_file ? String(c.data_file) : null; C.wallCheckSeq = (C.wallCheckSeq || 0) + 1;
  }
  S.caseBuild = { saved: c.saved_build || null, note: c.build_note || null };
  S.caseFileName = c.file_name ? String(c.file_name) : null;
  if (sc !== "epa") rememberWaitCase(c.results, sc, c.inputs, c.options);
  if (fromLastRun) {
    RESTORED_RESULTS.add(c.results);
    rememberNoteContext(c.results, sc, { data_file: c.data_file || null, sample: sc === "custom" ? !!c.sample : false }, c.methods_note || null);
  } else {
    rememberNoteContext(c.results, sc);
  }
  setupRestored = false;
  $("#mode-epa").setAttribute("aria-pressed", S.mode === "epa");
  $("#mode-field").setAttribute("aria-pressed", S.mode === "field");
  $("#mode-custom").setAttribute("aria-pressed", S.mode === "custom");
  $("#reveal-out").innerHTML = "";
  document.body.dataset.mode = S.mode;
  syncExampleUi();
  syncFirstRun();
  try { const u = new URL(location.href); if (S.mode === "custom") u.searchParams.set("custom", ""); else u.searchParams.delete("custom"); history.replaceState(null, "", u.toString().replace("custom=", "custom")); } catch {}
  if (fromLastRun) caseNote("", false);
  else {
    caseNote(c.build_note || "", false);
    if (!c.build_note) caseNote(`Case opened: ${c.file_name || "case file"}. The forecast was rerun.`, false);
  }
  renderCh2(); renderCh4(); renderCh5(); drawEvidence();
  await renderHistList(seq); if (seq !== viewSeq || S.mode !== sc) return false;
  try { await loadFrames(true, seq); } catch {} if (seq !== viewSeq || S.mode !== sc) return false;
  if (fromLastRun) {
    announce(LAST_RUN_ANNOUNCE);
    return true;
  }
  const g = $("#glance"); if (g) g.scrollIntoView({ block: "center" });
  announce(`Case opened: ${c.file_name || "case file"}.`);
  toast("Case opened. The forecast was rerun.");
  await saveLastRunIfFinished(seq, sc, c.results);
  return true;
}
// Open a saved case from the All cases table through the normal Open case path.
async function openStoredCase(record) {
  if (importCases && typeof importCases.close === "function") importCases.close();
  const text = typeof record?.case_text === "string" ? record.case_text : "";
  if (!text.trim()) {
    announce(CASE_FILE_NO_TEXT);
    toast(CASE_FILE_NO_TEXT, true);
    return false;
  }
  try {
    const c = await api("/api/case/open", { text });
    c.file_name = String(record?.case_name ?? "").trim() || "case file";
    return await applyOpenedCase(c);
  } catch (error) {
    const detail = String(error && error.message ? error.message : "unknown error").trim().replace(/[.\s]+$/, "");
    const line = `Case failed to open: ${detail}. Try again.`;
    announce(line);
    toast(line, true);
    return false;
  }
}

// Build one saved case's report exactly as SAVE REPORT FILE does after that case is opened.
async function savedCaseReportHtml(record) {
  const text = typeof record?.case_text === "string" ? record.case_text : "";
  if (!text.trim()) throw new Error(CASE_FILE_NO_TEXT);
  const c = await api("/api/case/open", { text });
  const payload = {
    state: c.results, data_file: null, sample: false,
    case_build: c.saved_build || null, case_note: c.build_note || null,
  };
  if (c.scenario === "field" && c.inputs?.limit_unit === "mg/L") payload.limit_unit = "mg/L";
  if (c.scenario === "field" && c.inputs?.data_unit === "mg/L") payload.data_unit = "mg/L";
  const res = await fetch(REPORT_FILE_URL, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
  if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
  return res.text();
}

function casesExportLine(exported, skipped) {
  return `${exported} case${exported === 1 ? "" : "s"} exported, ${skipped} skipped`;
}
function showCasesExportStatus(text) {
  const el = $("#cases-export-status");
  if (!el) return;
  el.textContent = text || "";
  el.hidden = !text;
}
$("#btn-export-cases").onclick = () => { $("#cases-files").value = ""; $("#cases-files").click(); };
$("#cases-files").onchange = async (e) => {
  const files = [...(e.target.files || [])];
  e.target.value = "";
  if (!files.length) return;
  showCasesExportStatus("");
  busy(true);
  try {
    const cases = [];
    const localSaved = importCases?.saved?.() ?? [];
    for (const f of files) {
      let text = "";
      try { text = await f.text(); } catch {}
      const entry = { name: f.name, text, saved_at: new Date(f.lastModified || Date.now()).toISOString() };
      const local = [...localSaved].reverse().find((c) => String(c?.case_name ?? "").trim() === f.name
        && (typeof c?.case_text === "string" || Object.prototype.hasOwnProperty.call(c, "note")));
      if (local) entry.note = savedCaseNote(local);
      cases.push(entry);
    }
    const res = await fetch("/api/cases/export", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ cases }),
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    const csv = await res.text();
    const exported = Number(res.headers.get("X-Cases-Exported") || 0);
    const skipped = Number(res.headers.get("X-Cases-Skipped") || 0);
    download(new Blob([csv], { type: "text/csv;charset=utf-8" }), "pipememory_saved_cases.csv");
    const line = casesExportLine(exported, skipped);
    showCasesExportStatus(line);
    toast(line, skipped > 0);
  } catch (err) {
    const detail = String(err && err.message ? err.message : "unknown error").trim().replace(/[.\s]+$/, "");
    const msg = `Export failed: ${detail}. Try again.`;
    showCasesExportStatus(msg);
    toast(msg, true);
  } finally { busy(false); }
};

// Import cases: read an Export all cases CSV back into the saved-case list on this device.
importCases = wireImportCases({
  dialog: $("#cases-import-dlg"), summary: $("#cases-import-summary"), note: $("#cases-import-note"),
  filled: $("#cases-import-filled"), skipped: $("#cases-import-skipped"), skippedWrap: $("#cases-import-skipped-wrap"),
  savedList: $("#cases-saved-list"), savedCount: $("#cases-import-count"), emptyNote: $("#cases-import-empty"),
  searchInput: $("#cases-search"), searchCount: $("#cases-search-count"),
  clearButton: $("#cases-search-clear"), noMatch: $("#cases-search-empty"),
  closeButton: $("#cases-import-close"), openButton: $("#btn-import-cases"), savedButton: $("#btn-saved-cases"), fileInput: $("#cases-import-file"),
  storage: customSetupStorage(),
  announce,
  notify: (line, isError) => toast(line, isError),
  requestImport: async (text, existing) => {
    const res = await fetch(IMPORT_URL, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, existing }),
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    return res.json();
  },
  fileMessage: $("#cases-file-msg"),
  openCaseFileButton: $("#btn-open-case-file"),
  caseFileInput: $("#cases-open-case-file"),
  requestCaseFileSave: async (payload) => {
    const res = await fetch(CASE_FILE_SAVE_URL, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    return res.json();
  },
  requestCaseFileOpen: async (payload) => {
    const res = await fetch(CASE_FILE_OPEN_URL, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    return res.json();
  },
  saveFile: (text, filename) => download(new Blob([text], { type: "application/json" }), filename),
});

// All cases: one table of every saved case on this device, with a row click to open
// that case and one CSV export with the same columns plus the full note column.
allCases = wireAllCases({
  dialog: $("#all-cases-dlg"), tbody: $("#all-cases-rows"), emptyNote: $("#all-cases-empty"),
  exportButton: $("#all-cases-export"), openButton: $("#btn-all-cases"), closeButton: $("#all-cases-close"),
  selectAll: $("#all-cases-select-all"), packButton: $("#all-cases-pack"),
  filterInput: $("#all-cases-filter-name"), onlyNeed: $("#all-cases-filter-need"),
  countLine: $("#all-cases-count"),
  renameLine: $("#all-cases-rename-line"), renameUndoButton: $("#all-cases-rename-undo"),
  sortButtons: Array.from(document.querySelectorAll("#all-cases-table thead .all-cases-sort")),
  getCases: () => (importCases ? importCases.saved() : readSavedCases(customSetupStorage())),
  onOpen: (record) => openStoredCase(record),
  buildCaseReport: (record) => savedCaseReportHtml(record),
  saveHtml: (html, filename) => downloadReportFile(html, filename),
  getPackBlockReason: () => (exampleBlocksCaseFiles() ? EXAMPLE_PACK_REASON : ""),
  renameCase: (index, newName) => {
    if (importCases && typeof importCases.renameCase === "function") return importCases.renameCase(index, newName);
    const list = readSavedCases(customSetupStorage());
    const current = list[index];
    if (!current) return { ok: false, error: "The case could not be renamed." };
    const next = list.slice();
    next[index] = { ...current, case_name: newName };
    if (!writeSavedCases(customSetupStorage(), next)) return { ok: false, error: "The case could not be renamed." };
    return { ok: true, record: next[index] };
  },
  announce,
  notify: (line, isError) => toast(line, isError),
  saveCsv: (csv, filename) => download(new Blob([csv], { type: "text/csv;charset=utf-8" }), filename),
});

// Backup: save every saved case, and restore them from one file.
const backupFileInput = $("#backup-file");
const saveBackupButton = $("#btn-save-backup");
const restoreBackupButton = $("#btn-restore-backup");
function backupCases() { return importCases ? importCases.saved() : readSavedCases(customSetupStorage()); }
if (saveBackupButton) saveBackupButton.onclick = () => {
  const cases = backupCases();
  const payload = Backup.backupPayload(cases, {
    display: displayOptions ? displayOptions.prefs() : readDisplayPrefs(displayStorage()),
    setup: readSavedSetup(customSetupStorage()),
  });
  download(new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" }), Backup.backupFileName());
  toast(`Backup saved: ${Backup.backupFileName()}.`, false);
};
if (restoreBackupButton && backupFileInput) restoreBackupButton.onclick = () => { backupFileInput.value = ""; backupFileInput.click(); };
if (backupFileInput) backupFileInput.onchange = async (e) => {
  const file = (e.target.files || [])[0];
  e.target.value = "";
  if (!file) return;
  let data = null;
  try { data = JSON.parse(await file.text()); } catch { data = null; }
  if (!Backup.isBackupFile(data)) { toast(Backup.BACKUP_NOT_BACKUP_MESSAGE, true); return; }
  if (Backup.backupIsNewer(data, "0.2")) { toast(Backup.BACKUP_NEWER_VERSION_MESSAGE, true); return; }
  const incoming = Backup.backupCaseCount(data);
  const existing = backupCases().length;
  const prompt = Backup.backupRestorePrompt(incoming, existing);
  const choice = window.confirm(prompt + "\n\nPress OK for Add, Cancel for Replace? ");
  // Simplified: OK = Add
  if (choice) {
    const merged = Backup.backupMergeCases(backupCases(), data.cases || []);
    if (writeSavedCases(customSetupStorage(), merged)) toast(Backup.backupAddedLine(incoming), false);
    else toast("Browser storage failed. Try again.", true);
  } else {
    const sure = window.confirm(Backup.backupReplaceConfirm(existing));
    if (!sure) return;
    if (writeSavedCases(customSetupStorage(), (data.cases || []).slice())) toast(Backup.backupReplacedLine(existing, incoming), false);
    else toast("Browser storage failed. Try again.", true);
  }
};

// Run all saved cases: choose saved .json case files, rerun each with the normal calculation,
// and show one table row per case (first 20 only) with a CSV download of the same rows.
wireRunAllCases({
  dialog: $("#cases-run-dlg"), summary: $("#cases-run-summary"), tbody: $("#cases-run-rows"),
  openButton: $("#btn-run-all-cases"), closeButton: $("#cases-run-close"),
  fileInput: $("#cases-run-files"), downloadButton: $("#cases-run-download"),
  getFilteredCases: () => (importCases ? importCases.runEntries() : null),
  announce,
  notify: (line, isError) => toast(line, isError),
  requestRun: async (cases, total, filtered) => {
    const body = filtered ? { cases, total, filtered: true } : { cases, total };
    const res = await fetch(RUN_ALL_URL, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    return res.json();
  },
  saveCsv: (csv) => download(new Blob([csv], { type: "text/csv;charset=utf-8" }), RUN_ALL_CSV_NAME),
});

// Sample wait check: rerun a finished Field or Custom case at longer sample waits.
// The main forecast is not changed and the check has its own CSV download.
sampleWaitCheck = wireSampleWaitCheck({
  host: $("#sample-wait-check-host"),
  getSource: waitCheckSource,
  announce,
  notify: (line, isError) => toast(line, isError),
  requestCheck: async (payload, opts = {}) => {
    const res = await fetch(WAIT_CHECK_URL, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
      signal: opts.signal,
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    return res.json();
  },
  saveCsv: (csv) => download(new Blob([csv], { type: "text/csv;charset=utf-8" }), WAIT_CHECK_CSV_NAME),
});

// Methods note: one plain paragraph from the finished case, with a copy button.
methodsNote = wireMethodsNote({
  host: $("#methods-note-host"),
  getSource: methodsNoteSource,
  announce,
  notify: (line, isError) => toast(line, isError),
  requestNote: async (payload) => {
    if (payload.note) return { text: payload.note };
    const body = { state: payload.state, data_file: payload.data_file || null, sample: !!payload.sample };
    if (payload.limit_unit) body.limit_unit = payload.limit_unit;
    if (payload.data_unit) body.data_unit = payload.data_unit;
    if (payload.rows_read != null) body.rows_read = payload.rows_read;
    if (payload.read_seconds != null) body.read_seconds = payload.read_seconds;
    if (payload.rows_in_file != null) body.rows_in_file = payload.rows_in_file;
    if (payload.truncated) body.truncated = true;
    const res = await fetch(METHODS_NOTE_URL, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    return res.json();
  },
  copyText: copyPlainText,
});

// Last run from this browser: one line at the top with a Tab-reachable clear button.
lastRunBar = wireLastRun({
  host: $("#last-run-host"),
  clear: () => clearLastRun(lastRunStorage()),
  announce,
});

// Saved report file: one self-contained HTML file with inline SVG chart.
reportFile = wireReportFile({
  root: $("#ch3-diag"),
  getSource: reportFileSource,
  requestFile: async (payload) => {
    const res = await fetch(REPORT_FILE_URL, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    if (!res.ok) { let msg = res.statusText; try { msg = (await res.json()).detail || msg; } catch {} throw new Error(msg); }
    return res.text();
  },
  downloadFile: downloadReportFile,
  announce,
  notify: (line, isError) => toast(line, isError),
});

// Your first run: local self-ticking Field guide, hidden on request and separate from display options.
firstRun = wireFirstRun({
  section: $("#first-run"),
  countLine: $("#first-run-count"),
  doneLine: $("#first-run-done"),
  hideButton: $("#first-run-hide"),
  toggleButton: $("#first-run-toggle"),
  showLink: $("#first-run-show"),
  dialog: $("#help-dlg"),
  storage: firstRunStorage(),
  hasSavedCases: readSavedCases(firstRunStorage()).length > 0,
  getState: firstRunFieldState,
  getMode: () => S.mode,
  onGo: goToFirstRunStep,
  onReveal: async () => { if (S.mode !== "field") await setMode("field"); },
  closeHelp: () => closeHelp(),
  onHide: () => {
    const el = $("#field-file-load") || $("#ch-2");
    try { el?.focus?.({ preventScroll: true }); } catch {}
  },
  announce,
});

// TRY A SAMPLE: load the built-in sample file and run it (not saved as a real case).
const trySampleBtn = $("#try-sample");
if (trySampleBtn && typeof trySampleBtn.addEventListener === "function") {
  trySampleBtn.addEventListener("click", async (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    await goToFirstRunStep("load", "sample");
  });
}

// Display options: screen-only larger text and high contrast, remembered locally.
displayOptions = wireDisplayOptions({
  root: $("#display-prefs"),
  storage: displayStorage(),
  announce,
  onChange: () => resultChart?.redraw?.(),
  document,
});

// Result chart: small local canvas under the result numbers, with a remembered toggle.
resultChart = wireResultChart({
  host: $("#result-chart-host"),
  getSource: resultChartSource,
  announce,
  storage: resultChartStorage(),
  highContrast: () => displayOptions?.highContrast?.() === true,
});
// Send result: copy a short plain-English summary to the clipboard (box fallback).
$("#glance")?.addEventListener("click", async (e) => {
  const btn = e.target && e.target.closest ? e.target.closest("#send-result-btn") : null;
  if (!btn) return;
  const box = $("#send-result-box");
  if (!box) return;
  const src = resultChartSource();
  const sample = !!(S.mode === "custom" && S.custom && S.custom.sample);
  const text = buildSendResultMessage(src && src.result, src && src.mode, { sample });
  box.value = text;
  box.hidden = false;
  box.removeAttribute("hidden");
  try {
    if (!navigator || !navigator.clipboard || typeof navigator.clipboard.writeText !== "function") throw new Error("blocked");
    await navigator.clipboard.writeText(text);
    btn.textContent = "COPIED";
    setTimeout(() => { btn.textContent = "SEND THIS RESULT"; }, 1600);
    announce("Result summary copied.");
  } catch (err) {
    btn.textContent = "SEND THIS RESULT";
    try { box.focus(); } catch (e2) {}
    try { box.select(); } catch (e2) {}
    try { box.setSelectionRange(0, text.length); } catch (e2) {}
    toast("Clipboard blocked: the summary is selected below.", true);
  }
});
$("#btn-open-case").onclick = () => { $("#case-file").value = ""; $("#case-file").click(); };
$("#case-file").onchange = async (e) => {
  const f = e.target.files && e.target.files[0]; if (!f) return;
  const startSeq = viewSeq;
  try {
    let text;
    try { text = await f.text(); } catch { throw new Error("Case not opened. The file could not be read. Try again."); }
    const opened = await api("/api/case/open", { text });
    if (startSeq !== viewSeq) return;
    opened.file_name = f.name;
    await applyOpenedCase(opened);
  } catch (err) {
    if (startSeq !== viewSeq) return;
    const msg = err && err.message ? err.message : "Case not opened. The file is damaged.";
    caseNote(msg, true); announce(msg); toast(msg, true);
    $("#case-note")?.scrollIntoView({ block: "center" });
  } finally { e.target.value = ""; }
};

// ------------------------------------------------------------------ mode + refresh
async function refresh(seq = null, opts = {}) {
  if (typeof navigator !== "undefined" && navigator.onLine === false) { return false; }
  if (activeRun) { activeRun.status.repeat(); return false; }
  if (typeof seq !== "number") seq = ++viewSeq;
  const m = S.mode;
  if (seq !== viewSeq) return false;
  if (m === "custom") return runCustom(seq);
  if (m === "field") {
    const p = sampleWaitProblem(S.field.waitHours);
    if (p) { if (seq === viewSeq && S.mode === m) { announce(p); toast(p, true); } return false; }
  }
  announce(opts.startLine || "Run started");
  let run = null;
  if (m === "field") {
    run = beginRun("field");
    if (!run) return false;
  }
  try {
    let res;
    if (m === "epa") {
      S.epa.pending = true;
      res = await api("/api/epa/analyze", { sheet: S.epa.sheet, observed_days: S.epa.observed, budget: S.epa.budget, reveal_target: S.epa.revealTarget, slow_path: !!S.slowPath });
    } else {
      S.field.pending = true;
      syncFirstRun();
      res = await api("/api/field/analyze", { observations: S.field.obs, budget: S.field.budget, objective: S.field.objective, threshold: S.field.threshold, geometry: S.field.geometry, forecast_stagnation_hours: +S.field.waitHours, forecast_day: +S.field.forecastDay, slow_path: !!S.slowPath }, { signal: run.controller.signal });
      if (run.cancelled) return false;
    }
    if (seq !== viewSeq || S.mode !== m) { if (run) finishRun(run); return false; }
    if (run) finishRun(run);
    if (m === "epa") { S.epa.res = res; S.epa.pending = false; } else { S.field.res = res; S.field.pending = false; S.field.dataChanged = false; if (!(opts && opts.auto)) S.field.userRan = true; clearDataCheck(lastRunStorage()); }
  } catch (e) {
    if (run && run.cancelled) return false;
    if (run) finishRun(run);
    if (seq === viewSeq && S.mode === m) {
      if (m === "epa") S.epa.pending = false; else S.field.pending = false;
      if (m === "field") syncFirstRun();
      announce(e.message);
      toast(e.message, true);
    }
    return false;
  }
  if (seq !== viewSeq || S.mode !== m) return false;
  S.caseBuild = null;
  if (m === "field") {
    const wcCase = casePayload();
    if (wcCase) rememberWaitCase(S.field.res, wcCase.scenario, wcCase.inputs, wcCase.options);
    rememberNoteContext(S.field.res, "field");
  }
  const r = R(); S.hist = Math.min(S.hist, r.histories.length - 1);
  renderCh2(); renderCh4(); renderCh5(); drawEvidence();
  if (m === "field" && (!document.activeElement || document.activeElement === document.body)) $("#rerun")?.focus({ preventScroll: true });
  await renderHistList(seq);
  if (seq !== viewSeq || S.mode !== m) return false;
  await loadFrames(true, seq);
  if (seq !== viewSeq || S.mode !== m) return false;
  announce(runFinishedLine(R(), m, fmtR));
  await saveLastRunIfFinished(seq, m, R());
  return true;
}
async function setMode(m) {
  if (activeRun) abortActiveRunSilently();
  document.querySelector(".intro")?.remove();
  if (S.mode === m && R()) return;
  const seq = ++viewSeq;
  S.mode = m; S.hist = 0; S.caseBuild = null; S.caseFileName = null; pause(); S.frames = null;
  $("#mode-epa").setAttribute("aria-pressed", m === "epa"); $("#mode-field").setAttribute("aria-pressed", m === "field"); $("#mode-custom").setAttribute("aria-pressed", m === "custom");
  $("#reveal-out").innerHTML = "";
  sampleWaitCheck?.refresh();
  methodsNote?.refresh();
  resultChart?.refresh();
  document.body.dataset.mode = m;
  syncExampleUi();
  syncFirstRun();
  try { const u = new URL(location.href); if (m === "custom") u.searchParams.set("custom", ""); else u.searchParams.delete("custom"); history.replaceState(null, "", u.toString().replace("custom=", "custom")); } catch {}
  if (m === "custom" && !R()) {
    const restored = restoreSavedSetupOnce();
    renderCh2(); renderEmptyCustom();
    if (restored) announce(SETUP_RESTORED_TEXT);
    return;
  }
  const cached = R() && !(m !== "custom" && S[m].pending);
  if (cached) {
    renderCh2(); renderCh4(); renderCh5(); drawEvidence();
    await renderHistList(seq); if (seq !== viewSeq || S.mode !== m) return;
    await loadFrames(false, seq);
  } else {
    if (m === "field" && S.field.dataChanged && !S.field.res) {
      renderCh2(); renderFieldDataChangedState();
      const ld = $("#pipe-loading"); if (ld) ld.textContent = "Press Run analysis to run all rows.";
      announce(ROW_CHANGED_LINE);
      return;
    }
    if (!(await refresh(seq, m === "field" ? { auto: true } : {})) || seq !== viewSeq || S.mode !== m) return;
    await loadFrames(false, seq);
  }
}
$("#mode-epa").onclick = () => setMode("epa"); $("#mode-field").onclick = () => setMode("field"); $("#mode-custom").onclick = () => setMode("custom");
document.querySelectorAll(".seg").forEach((seg) => {
  const btns = [...seg.querySelectorAll("button")];
  seg.addEventListener("keydown", (e) => {
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
    const i = btns.indexOf(document.activeElement); if (i < 0) return;
    e.preventDefault();
    const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
    const next = btns[(i + step + btns.length) % btns.length];
    next.focus(); next.click();
  });
});
$("#slow-path").onchange = (e) => {
  S.slowPath = e.target.checked;
  toast(S.slowPath ? "Old slow path on. Run the forecast again to compare." : "Fast path on.");
};

const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && document.querySelectorAll(".chapter").forEach((c) => c.classList.toggle("active", c === e.target))), { rootMargin: "-40% 0px -55% 0px" });
document.querySelectorAll(".chapter").forEach((c) => io.observe(c));

// ------------------------------------------------------------------ guided demo (follows the 2-minute script)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function scrollCh(n) { document.getElementById("ch-" + n).scrollIntoView({ behavior: "smooth", block: "start" }); }
const TOUR = [
  { k: "01 · after the headlines", h: "The wildfire is gone, but the pipes remember.", p: "Flushing replaces the water, but benzene stays stored in the plastic wall. This cutaway is our solver's computed concentration across the wall for one plausible history. Watch the soak, the flushes, and the rebound during each stagnation.",
    go: async () => { await setMode("epa"); scrollCh(1); setFrame(0); play(); } },
  { k: "02 · real evidence", h: "Four real EPA measurements.", p: "A ¾″ HDPE pipe from the EPA study. The model sees days 0–3 only. Everything later stays hidden, including the day-27 rebound we will forecast.",
    go: async () => { pause(); scrollCh(2); } },
  { k: "03 · competing histories", h: "Different pasts, same data.", p: "A short, intense exposure and a long, mild one both reproduce the first four days. But they leave different amounts of benzene in the wall, so they predict different rebounds.",
    go: async () => { scrollCh(3); for (const i of [0, R().histories.length - 1]) { await selectHist(i); await sleep(900); } } },
  { k: "04 · the optimizer", h: "Which analysis is worth the lab's time?", p: "For every candidate day the optimizer simulates the possible lab results under all plausible histories. It picks the analysis expected to narrow the day-27 forecast the most. The green bars are the plan.",
    go: async () => { scrollCh(4); } },
  { k: "05 · reveal & update", h: "A real measurement changes the plan.", p: "We reveal the measured EPA value for the top pick. The histories are re-weighted, the forecast narrows, and the next recommendation is recomputed.",
    go: async () => { scrollCh(4); const b = document.querySelector("[data-reveal]"); if (b) await reveal(b.dataset.reveal); } },
  { k: "06 · against convention", h: "Same budget, compared two ways.", p: "The bars rank each strategy by the model's expected remaining uncertainty. Below them, each strategy's forecast is checked against the measured day-27 value it never saw. Where the conventional schedule does as well or better, we say so.",
    go: async () => { scrollCh(5); } },
  { k: "07 · scope", h: "Decision support, honestly scoped.", p: "It covers benzene in polyethylene only, uses stagnant-pipe physics, and rests on lab-scale evidence. It does not certify water as safe. It answers one neglected question: what to measure next.",
    go: async () => { scrollCh(7); } },
];
let tourI = 0;
async function tourGo(i) {
  tourI = Math.max(0, Math.min(TOUR.length - 1, i)); const t = TOUR[tourI];
  $("#tour-k").textContent = t.k; $("#tour-h").textContent = t.h; $("#tour-p").textContent = t.p;
  $("#tour-dots").innerHTML = TOUR.map((_, j) => `<i class="${j === tourI ? "on" : ""}"></i>`).join("");
  $("#tour-prev").disabled = tourI === 0; $("#tour-next").textContent = tourI === TOUR.length - 1 ? "Finish" : "Next";
  $("#tour").classList.add("on");
  try { await t.go(); } catch (e) { toast(e.message, true); }
}
$("#btn-tour").onclick = () => { try { localStorage.setItem("pm-tour-seen", "1"); } catch {} $("#btn-tour").classList.remove("cue"); tourGo(0); };
try { if (localStorage.getItem("pm-tour-seen") !== "1" && !new URLSearchParams(location.search).has("cinema")) $("#btn-tour").classList.add("cue"); } catch {}
document.addEventListener("click", (e) => { const a = e.target.closest("[data-go]"); if (!a) return; e.preventDefault(); document.getElementById(a.dataset.go)?.scrollIntoView({ block: "start", behavior: "smooth" }); });
$("#tour-next").onclick = () => (tourI === TOUR.length - 1 ? $("#tour").classList.remove("on") : tourGo(tourI + 1));
$("#tour-prev").onclick = () => tourGo(tourI - 1);
$("#tour-close").onclick = () => $("#tour").classList.remove("on");
addEventListener("keydown", (e) => { if (e.key === "Escape") $("#tour").classList.remove("on"); });

// Skip link: move keyboard focus to the main form chapter, not just scroll to it.
document.querySelector(".skip-link")?.addEventListener("click", (e) => {
  const href = e.currentTarget.getAttribute("href") || "";
  const target = href.startsWith("#") ? document.getElementById(href.slice(1)) : null;
  if (!target) return;
  e.preventDefault();
  target.focus({ preventScroll: true });
  target.scrollIntoView({ block: "start", behavior: "smooth" });
});

// Programmatic handle for the cinematic demo mode (web/js/cinema.js) and for tests.
window.PM = { loadCustomExample, loadEpaFig2bExample, S, R, U, runCustom, importCsvText, fmt, fmtR, fmtD, TAU_LABEL, HIST_COLORS, api, pipe, setMode, refresh, reveal, selectHist, setFrame, play, pause, loadBench, fetchFrames, startFrame, ringCanvas, scaleMaxFor, idxAtT, drawEvidence, sleep, printReport, printLimits, casePayload, applyOpenedCase, openCompareDialog };


// First visit: a short orientation over the instrument (once; remembered locally). Not in cinema or ?tour.
function showIntro() {
  const el = document.createElement("div");
  el.className = "intro"; el.setAttribute("role", "dialog"); el.setAttribute("aria-labelledby", "intro-h");
  el.innerHTML = `<div class="intro-card">
    <div class="kicker">PIPEMEMORY · research prototype</div>
    <h2 id="intro-h">After a wildfire, which water sample should the lab analyse next?</h2>
    <p class="intro-lede">Plastic pipe walls soak up benzene and release it again after flushing. The contamination history is unknown, so the same results fit several pasts. This tool ranks the possible next measurements by how much each is expected to tell you.</p>
    <div class="intro-acts"><button class="btn primary" data-intro="tour">Take the guided demo · 7 steps</button><button class="btn" data-intro="custom">Use my own data</button><button class="btn" data-intro="explore">Explore the EPA example</button></div>
    <ol class="intro-steps">
      <li><b>The pipe</b><span>Benzene stored in the wall, computed by our solver for one plausible history. Simulated.</span></li>
      <li><b>The chart</b><span>Green dots are real EPA lab measurements. The amber band is the simulated forecast and its uncertainty.</span></li>
      <li><b>The reading panel</b><span>Competing histories, the recommended next analysis and why, and how it compares with the usual 72-hour schedule.</span></li>
    </ol>
    <p class="intro-foot">Decision support only. It does not certify water as safe or replace required sampling.</p></div>`;
  document.body.appendChild(el);
  const close = (go) => { try { localStorage.setItem("pm-intro-seen", "1"); } catch {} el.classList.add("out"); setTimeout(() => el.remove(), 260); if (go) tourGo(0); };
  el.querySelector('[data-intro="tour"]').onclick = () => { try { localStorage.setItem("pm-tour-seen", "1"); } catch {} $("#btn-tour").classList.remove("cue"); close(true); };
  el.querySelector('[data-intro="explore"]').onclick = () => close(false);
  el.querySelector('[data-intro="custom"]').onclick = async () => { close(false); await setMode("custom"); document.getElementById("ch-2")?.scrollIntoView({ block: "start" }); };
  el.addEventListener("click", (e) => { if (e.target === el) close(false); });
  el.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...el.querySelectorAll("button, a[href], input, select, textarea, [tabindex]:not([tabindex='-1'])")].filter((x) => !x.disabled);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });
  addEventListener("keydown", function k(e) { if (e.key === "Escape" && document.body.contains(el)) { close(false); removeEventListener("keydown", k); } });
  requestAnimationFrame(() => el.classList.add("on"));
  el.querySelector('[data-intro="tour"]').focus();
}
addEventListener("pm:ready", () => {
  const q = BOOT_Q;
  let seen = false; try { seen = localStorage.getItem("pm-intro-seen") === "1"; } catch {}
  if (!q.has("cinema") && !q.has("tour") && !q.has("custom") && (!seen || q.has("intro"))) showIntro();
});
const BOOT_Q = new URLSearchParams(location.search); // read once: setMode later rewrites ?custom
// Offline support: store this app's own files on the device after one normal visit.
if (isOfflineSupported()) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
const offlineLineEl = $("#offline-line");
function syncOfflineLine() {
  if (!offlineLineEl) return;
  const offline = typeof navigator !== "undefined" && navigator.onLine === false;
  offlineLineEl.hidden = !offline;
  if (offline) offlineLineEl.textContent = OFFLINE_LINE_TEXT;
}
if (offlineLineEl) {
  window.addEventListener("online", syncOfflineLine);
  window.addEventListener("offline", syncOfflineLine);
  syncOfflineLine();
}
const CINEMA = BOOT_Q.has("cinema");
if (CINEMA) document.body.classList.add("cinema");
(async function boot() {
  try {
    try { S.meta = await api("/api/meta"); } catch (e) {
      if (typeof navigator !== "undefined" && navigator.onLine === false) S.meta = null;
      else throw e;
    }
    if (S.meta) {
      S.field.obs = structuredClone(S.meta.field_default_observations);
      renderStatic();
    }
    const restoredCheck = restorePendingDataCheck();
    if (!restoredCheck) {
      const restoredLast = await restoreLastRun();
      if (!restoredLast) await refresh();
    }
    window.dispatchEvent(new Event("pm:ready"));
    if (CINEMA) await import("./cinema.js");
    if (BOOT_Q.has("tour")) tourGo(0);
    else if (BOOT_Q.has("custom") && S.mode !== "custom") { await setMode("custom"); document.getElementById("ch-2")?.scrollIntoView({ block: "start" }); }
  } catch (e) { const msg = "Backend unavailable: " + e.message; $("#pipe-loading").textContent = msg; announce(msg); toast(e.message, true); }
})();

function renderRangeCheck() {
  const host = $("#range-check-host"); if (!host) return;
  const r = R();
  if (S.mode !== "field" || !r) { host.innerHTML = ""; return; }
  const q = r.qoi.quantiles;
  const threshold = +S.field.threshold;
  let rows = S.field.rangeRows || [];
  const rc = S.field.rangeCheck;
  if (!rows.length && rc && Array.isArray(rc.rows)) {
    rows = rc.rows.map((x) => ({ label: x.label, q: { q05: x.low, q95: x.high } }));
  }
  const running = !!S.field.rangeRunning;
  const settingsChanged = !!rc && rc.settings &&
    (Number(rc.settings.waitHours) !== +S.field.waitHours ||
     Number(rc.settings.threshold) !== +S.field.threshold ||
     rc.settings.geometry !== S.field.geometry ||
     Number(rc.settings.forecastDay) !== +S.field.forecastDay ||
     rc.settings.limitUnit !== S.field.limitUnit);
  let html = `<div class="range-check" id="range-check"><h3 id="range-check-h">How solid is this range?</h3>`;
  html += `<p><button class="btn" id="range-check-btn" type="button" ${running ? "disabled" : ""}>HOW SOLID IS THIS RANGE?</button>`;
  if (running) html += ` <button class="btn" id="range-check-cancel" type="button">CANCEL</button>`;
  html += `</p>`;
  if (running) {
    const prog = S.field.rangeProgress || 1;
    html += `<p class="small" id="range-check-progress">Working. ${prog} of 3.</p>`;
  }
  if (S.field.rangeLine && !running) html += `<p class="small" id="range-check-pre">${esc(S.field.rangeLine)}</p>`;
  if (S.field.rangeError) html += `<p class="callout warn" role="alert">${esc(S.field.rangeError)}</p>`;
  if (rc && rc.madeOn && !running) html += `<p class="small" id="range-check-day">Range check on ${esc(rc.madeOn)}.</p>`;
  if (rc) rc.settingsChanged = settingsChanged;
  if (rc && settingsChanged && !running) html += `<p class="small" id="range-check-changed">Settings changed since this check.</p>`;
  if (rows.length) {
    html += `<table class="data" id="range-check-table" aria-label="Range check"><thead><tr><th>case</th><th>low µg/L</th><th>high µg/L</th></tr></thead><tbody>`;
    for (const row of rows) {
      const cross = row.q.q95 >= threshold;
      html += `<tr ${cross ? 'class="range-cross"' : ""}><td>${esc(row.label)}${cross ? " (crosses)" : ""}</td><td>${fmt(row.q.q05)}</td><td>${fmt(row.q.q95)}</td></tr>`;
    }
    html += `</tbody></table>`;
    const lows = rows.map((x) => x.q.q05);
    const highs = rows.map((x) => x.q.q95);
    const minLow = Math.min(...lows);
    const maxHigh = Math.max(...highs);
    html += `<p id="range-check-line">The range moves from ${fmt(minLow)} to ${fmt(maxHigh)} µg/L when these change.</p>`;
    const allUnder = rows.every((x) => x.q.q95 < threshold);
    html += `<p id="range-check-verdict">${allUnder ? "All three stay under the test limit." : "One of these crosses the test limit."}</p>`;
    const copyText = rows.map((x) => `${x.label}: ${fmt(x.q.q05)}–${fmt(x.q.q95)} µg/L`).join("; ") + `; moves from ${fmt(minLow)} to ${fmt(maxHigh)} µg/L.`;
    html += `<p><button class="btn" id="range-check-copy" type="button" data-copy="${esc(copyText)}">COPY THIS CHECK</button></p>`;
  }
  html += `</div>`;
  host.innerHTML = html;
  const btn = $("#range-check-btn");
  if (btn) btn.onclick = () => runRangeCheck();
  const cancel = $("#range-check-cancel");
  if (cancel) cancel.onclick = () => { if (S.field.rangeCtrl) S.field.rangeCtrl.abort(); };
  const copy = $("#range-check-copy");
  if (copy) copy.onclick = () => {
    const t = copy.getAttribute("data-copy") || "";
    if (navigator.clipboard) navigator.clipboard.writeText(t);
    announce("Copied.");
  };
}

async function runRangeCheck() {
  if (S.field.rangeRunning) return;
  const r = R(); if (!r || S.mode !== "field") return;
  const big = (S.field.obs?.length || 0) > 5000;
  S.field.rangeRunning = true;
  S.field.rangeProgress = 0;
  S.field.rangeRows = [];
  S.field.rangeLine = big ? "This check runs the file three times and takes about 30 s." : "";
  S.field.rangeError = null;
  const ctrl = new AbortController();
  S.field.rangeCtrl = ctrl;
  renderRangeCheck();
  const baseWait = +S.field.waitHours;
  const threshold = +S.field.threshold;
  const common = { observations: S.field.obs, budget: S.field.budget, objective: S.field.objective, threshold: S.field.threshold, geometry: S.field.geometry, forecast_day: 300, slow_path: false };
  const rows = [];
  try {
    S.field.rangeProgress = 1;
    renderRangeCheck();
    let res = await api("/api/field/analyze", { ...common, forecast_stagnation_hours: baseWait, dl_multiplier: 1.0 }, { signal: ctrl.signal });
    rows.push({ label: "As set", q: res.qoi.quantiles });
    if (baseWait + 24 >= 1 && baseWait + 24 <= 2000) {
      S.field.rangeProgress = 2;
      renderRangeCheck();
      res = await api("/api/field/analyze", { ...common, forecast_stagnation_hours: baseWait + 24, dl_multiplier: 1.0 }, { signal: ctrl.signal });
      rows.push({ label: "Sample wait 24 h more", q: res.qoi.quantiles });
    }
    S.field.rangeProgress = 3;
    renderRangeCheck();
    res = await api("/api/field/analyze", { ...common, forecast_stagnation_hours: baseWait, dl_multiplier: 2.0 }, { signal: ctrl.signal });
    rows.push({ label: "Detection limit doubled", q: res.qoi.quantiles });
  } catch (e) {
    if (e && e.name === "AbortError") { S.field.rangeError = "Run cancelled."; }
    else { S.field.rangeError = e && e.message ? e.message : "Run failed."; }
  }
  S.field.rangeRunning = false;
  S.field.rangeProgress = 0;
  S.field.rangeCtrl = null;
  S.field.rangeRows = rows;
  S.field.rangeLine = "";
  if (rows.length) {
    S.field.rangeCheck = {
      madeOn: new Date().toISOString().slice(0, 10),
      settings: { waitHours: baseWait, threshold: threshold, geometry: S.field.geometry, forecastDay: +S.field.forecastDay, limitUnit: S.field.limitUnit },
      rows: rows.map((x) => ({ label: x.label, low: x.q.q05, high: x.q.q95 })),
    };
  }
  renderRangeCheck();
}



// Close the phone top menu after a button is chosen or when clicking outside.
document.addEventListener("click", (e) => {
  const menu = document.getElementById("top-menu");
  if (!menu || !menu.open) return;
  const item = e.target.closest(".top-menu-list a, .top-menu-list button");
  if (item) { menu.open = false; return; }
  if (!menu.contains(e.target)) menu.open = false;
});

// ------------------------------------------------------------------ run many files
let manyAbortController = null;
let manySortKey = null;
let manySortDir = "asc";
let manyLastDone = 0;
let manyRows = null;
let manyRender = null;
function manyRangeLow(row) {
  const m = String((row && row.range) || "").match(/[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?/);
  return m ? Number(m[0]) : null;
}
function manyShownRows() {
  const list = (manyRows || []).slice();
  if (!manySortKey) return list;
  return list
    .map((r, i) => ({ r, i }))
    .sort((a, b) => {
      const av = manyRangeLow(a.r);
      const bv = manyRangeLow(b.r);
      if (av === null && bv === null) return a.i - b.i;
      if (av === null) return 1;
      if (bv === null) return -1;
      let cmp = av < bv ? -1 : av > bv ? 1 : 0;
      if (manySortDir === "desc") cmp = -cmp;
      return cmp !== 0 ? cmp : a.i - b.i;
    })
    .map((x) => x.r);
}
function toggleManySort() {
  if (manySortKey) manySortDir = manySortDir === "asc" ? "desc" : "asc";
  else { manySortKey = "range"; manySortDir = "asc"; }
  if (manyRender) manyRender(manyLastDone);
}
async function runManyFieldFiles(files) {
  const list = Array.from(files || []).slice(0, 20);
  if (!list.length) return;
  manyAbortController = new AbortController();
  const signal = manyAbortController.signal;
  let cancelled = false;
  const rows = [];
  const host = document.querySelector("#field-many-host");
  manyRows = rows;
  manySortKey = null;
  manySortDir = "asc";
  manyLastDone = 0;
  manyRender = null;
  function render(done) {
    if (!host) return;
    manyLastDone = done;
    const progress = done < list.length ? `<p>Working. ${done} of ${list.length}.</p>` : "";
    const cancelBtn = done < list.length ? `<button class="btn" id="field-many-cancel" type="button">CANCEL</button> ` : "";
    const exportBtn = rows.length ? `<button class="btn" id="field-many-export" type="button">EXPORT THIS TABLE</button>` : "";
    const cleanN = rows.filter((r) => r.ok && !r.mismatch).length;
    const warnN = rows.filter((r) => r.ok && r.mismatch).length;
    const failN = rows.filter((r) => !r.ok).length;
    const summaryLine = `<p>${done} files read. ${cleanN} clean, ${warnN} with a warning, ${failN} would not load.</p>`;
    let table = "";
    const shown = manyShownRows();
    if (rows.length) {
      const sortActive = !!manySortKey;
      const arrow = sortActive ? (manySortDir === "asc" ? " ↑" : " ↓") : "";
      const ariaSort = sortActive ? (manySortDir === "asc" ? "ascending" : "descending") : "none";
      table = `<div class="x-scroll"><table class="data many-files" aria-label="Many files"><thead><tr><th>file</th><th>rows read</th><th aria-sort="${ariaSort}"><button type="button" class="many-sort" data-sort="range">day-${S.field.forecastDay} range<span class="many-sort-arrow" aria-hidden="true">${arrow}</span></button></th><th>wait answer</th><th>warning</th></tr></thead><tbody>` +
        shown.map((r) => {
          const idx = rows.indexOf(r);
          return `<tr data-many="${idx}" tabindex="0" role="button" aria-label="Open ${esc(r.name)}" style="cursor:pointer"><td data-label="file">${esc(r.name)}</td><td data-label="rows read">${r.rows ?? "-"}</td><td data-label="day-${S.field.forecastDay} range">${esc(r.range || "-")}</td><td class="many-wait" data-label="wait answer">${esc(r.wait || "-")}</td><td data-label="warning">${esc(r.reason || (r.mismatch ? "Model mismatch" : ""))}</td></tr>`;
        }).join("") +
        `</tbody></table></div>`;
    }
    const summary = done >= list.length ? `<p>${rows.filter((r) => r.ok).length} of ${list.length} ran. ${rows.filter((r) => !r.ok).length} failed.</p>` : "";
    host.innerHTML = progress + summaryLine + summary + table + `<div style="margin-top:6px">${cancelBtn}${exportBtn}</div>`;
    const cb = host.querySelector("#field-many-cancel");
    if (cb) cb.onclick = () => { cancelled = true; try { manyAbortController.abort(); } catch {} };
    const eb = host.querySelector("#field-many-export");
    if (eb) eb.onclick = () => exportManyTable(manyShownRows());
    const sb = host.querySelector(".many-sort");
    if (sb) sb.onclick = () => { toggleManySort(); };
    host.querySelectorAll("tr[data-many]").forEach((tr) => {
      tr.onclick = () => {
        const idx = Number(tr.dataset.many);
        const r = rows[idx];
        if (r && r.ok) openManyFieldFile(r);
      };
      tr.onkeydown = (e) => {
        if (e.key !== "Enter" && e.key !== " ") return;
        e.preventDefault();
        const idx = Number(tr.dataset.many);
        const r = rows[idx];
        if (r && r.ok) openManyFieldFile(r);
      };
    });
  }
  manyRender = render;
  render(0);
  for (let i = 0; i < list.length; i++) {
    if (cancelled) break;
    const f = list[i];
    const row = { name: f.name, ok: false, rows: null, range: "-", wait: "-", mismatch: false, reason: "" };
    rows.push(row);
    try {
      let parsed, columns;
      if (/\.xlsx$/i.test(f.name || "")) {
        const bytes = await f.arrayBuffer();
        const resp = await fetch(FIELD_XLSX_URL, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: bytes, signal });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The file could not be read.");
        parsed = data;
        columns = parsed.columns && typeof parsed.columns === "object" ? { day: String(parsed.columns.day || "day"), value: String(parsed.columns.value || "value") } : { day: "day", value: "value" };
      } else {
        const text = await f.text();
        const resp = await fetch(FIELD_FILE_URL, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, date_order: S.field.dateOrder }), signal });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The file could not be read.");
        parsed = data;
        columns = fieldColumnNames(text);
      }
      const factor = S.field.dataUnit === "mg/L" ? 1000 : 1;
      const obs = (parsed.observations || []).map((o) => {
        if (factor === 1) return { ...o };
        const own = !!(parsed.has_own_limits);
        return {
          ...o,
          value: o.value == null ? null : Number((+o.value * factor).toPrecision(12)),
          dl: (own || o.value != null) ? o.dl : (o.dl == null ? null : Number((+o.dl * factor).toPrecision(12))),
        };
      });
      const res = await api("/api/field/analyze", {
        observations: obs, budget: +S.field.budget, objective: S.field.objective, threshold: +S.field.threshold,
        geometry: S.field.geometry, forecast_stagnation_hours: +S.field.waitHours, forecast_day: +S.field.forecastDay, slow_path: !!S.slowPath,
      }, { signal });
      const q = res.qoi && res.qoi.quantiles ? res.qoi.quantiles : {};
      row.ok = true;
      row.rows = parsed.n_used ?? obs.length;
      row.range = `${fmt(q.q05)}–${fmt(q.q95)} µg/L`;
      row.wait = (res.plan && res.plan.length) ? `flush on day ${res.plan[0].t_start}, ${Math.round(res.plan[0].tau * 24)} h stagnation` : "no plan";
      row.mismatch = !!(res.diagnostics && res.diagnostics.mismatch);
      row.reason = row.mismatch ? "Model mismatch" : "";
      row.obs = obs;
      row.parsed = parsed;
      row.columns = columns;
      row.warnings = Array.isArray(parsed.warnings) ? parsed.warnings : [];
      row.check = dataCheckFromParse(f.name, parsed, 0);
      row.res = res;
    } catch (err) {
      row.ok = false;
      row.reason = err && err.message ? err.message : "The file could not be read.";
    }
    render(i + 1);
  }
  if (cancelled) {
    const h = document.querySelector("#field-many-host");
    if (h) h.insertAdjacentHTML("afterbegin", `<p>Cancelled. ${rows.filter((r) => r.ok).length} of ${list.length} ran.</p>`);
  }
  manyAbortController = null;
}

function openManyFieldFile(r) {
  if (!r || !r.ok) return;
  resetFieldRowUndo();
  S.field.obs = structuredClone(r.obs);
  S.field.forecastDay = String(r.parsed.forecast_day ?? FIELD_FORECAST_DEFAULT);
  S.field.file = { name: r.name, warnings: r.warnings, check: r.check, columns: r.columns || { day: "day", value: "value" } };
  S.field.file.has_own_limits = !!(r.parsed.has_own_limits || (r.check && r.check.has_own_limits));
  S.field.file.own_limit_min = r.parsed.own_limit_min != null ? r.parsed.own_limit_min : (r.check && r.check.own_limit_min);
  S.field.file.own_limit_max = r.parsed.own_limit_max != null ? r.parsed.own_limit_max : (r.check && r.check.own_limit_max);
  storePendingFieldCheck(r.name, r.check, { ...r.parsed, warnings: r.warnings }, null, r.columns);
  renderCh2();
  announce(`Opened ${r.name}.`);
}

function exportManyTable(rows) {
  const lines = [`file,rows read,day-${S.field.forecastDay} range,wait answer,warning`];
  (rows || []).forEach((r) => {
    const cells = [r.name, r.rows ?? "", r.range || "", r.wait || "", r.reason || (r.mismatch ? "Model mismatch" : "")];
    lines.push(cells.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(","));
  });
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" });
  download(blob, "pipememory-many-files.csv");
  toast("Table exported.");
}

