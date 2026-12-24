// Built-in "Try a sample case" data for the Custom investigation.
// Pipe: measured 3/4-inch HDPE A (EPA SI Table S1). Rows: the four placeholder rows from the
// CSV template, the same values as the /selfcheck custom_example case.
// These are not real measurements. The case is marked SAMPLE CASE in the result panel.
export const SAMPLE_TAG = "SAMPLE CASE";
export const SAMPLE_NOTE_TEXT = "Built-in sample, not real measurements. Edit it or press Reset to clear it. It is not saved unless you press Save case.";
export const SAMPLE_RESET_TEXT = "Sample case cleared. Form reset to its starting values.";

export const SAMPLE_CASE = {
  material: "HDPE",
  ra: "1.028",
  wall: "0.308",
  units: "ug/L",
  forecastDay: "57",
  waitHours: "72",
  budget: "3",
  objective: "qoi_var",
  threshold: 5,
  obs: [
    { t_start: "0", hours: "72", sampled: true, result: "12.5", dl: "0.5" },
    { t_start: "4", hours: "24", sampled: true, result: "6.0", dl: "0.5" },
    { t_start: "6", hours: "24", sampled: false, result: "", dl: "" },
    { t_start: "8", hours: "72", sampled: true, result: "9.0", dl: "0.5" },
  ],
};

// Fresh copy of the sample in the same shape as the Custom form state.
export function sampleFields() {
  return {
    material: SAMPLE_CASE.material,
    ra: SAMPLE_CASE.ra,
    wall: SAMPLE_CASE.wall,
    units: SAMPLE_CASE.units,
    forecastDay: SAMPLE_CASE.forecastDay,
    waitHours: SAMPLE_CASE.waitHours,
    budget: SAMPLE_CASE.budget,
    objective: SAMPLE_CASE.objective,
    threshold: SAMPLE_CASE.threshold,
    wallUnc: false,
    sigmaEst: false,
    largeEns: false,
    wideRange: false,
    flowUnc: false,
    flowRamp: false,
    flushLogOk: true,
    obs: SAMPLE_CASE.obs.map((o) => ({ ...o, source: "sample" })),
  };
}

// Fill the normal Custom form state. Runs through the same validation and API path as any case.
export function fillSampleCase(C) {
  if (!C || typeof C !== "object") return C;
  Object.assign(C, sampleFields());
  C.sample = true;
  C.example = false;
  C.dataFile = null;
  C.res = null;
  C.stale = false;
  C.err = null;
  C.notes = [];
  C.wallCheckSeq = (C.wallCheckSeq || 0) + 1;
  return C;
}

// Clear the Custom form back to its starting values (the same fields as Start fresh),
// without touching saved cases or the saved setup on this device.
export function resetCustomFields(C) {
  if (!C || typeof C !== "object") return C;
  C.obs = [];
  C.units = "ug/L";
  C.material = "HDPE";
  C.ra = "";
  C.wall = "";
  C.forecastDay = 57;
  C.waitHours = "72";
  C.budget = 3;
  C.objective = "qoi_var";
  C.threshold = 5;
  C.flushLogOk = false;
  C.wallUnc = false;
  C.sigmaEst = false;
  C.largeEns = false;
  C.wideRange = false;
  C.flowUnc = false;
  C.flowRamp = false;
  C.sample = false;
  C.example = false;
  C.dataFile = null;
  C.res = null;
  C.stale = false;
  C.err = null;
  C.notes = [];
  C.wallCheckSeq = (C.wallCheckSeq || 0) + 1;
  return C;
}

// The sample is never written to the saved setup on this device; only Save case writes a case file.
export function shouldSaveSetup({ mode, caseBuild, sample }) {
  return mode === "custom" && !caseBuild && !sample;
}

// One short note with the SAMPLE CASE heading and a Reset button, shown above the Custom result.
// The note is a named group (region) whose heading names it for screen readers.
export const SAMPLE_NOTE_HEADING_ID = "cu-sample-heading";
export function sampleNoteHtml(esc = (v) => String(v)) {
  return `<section class="cu-sample-note" id="cu-sample-note" role="region" aria-labelledby="${SAMPLE_NOTE_HEADING_ID}"><h3 class="cu-sample-tag" id="${SAMPLE_NOTE_HEADING_ID}">${SAMPLE_TAG}</h3> <span class="cu-sample-text">${esc(SAMPLE_NOTE_TEXT)}</span> <button type="button" class="btn" id="cu-sample-reset">Reset</button></section>`;
}

// Fill the Custom form with the sample and run the normal calculation path.
// The caller supplies the app steps; this function does not touch storage or the network itself.
export async function startSampleCase({ C, replaceRows = null, switchToCustom = null, showFilled = null, run = null }) {
  if (replaceRows && !replaceRows()) return false;
  if (!C) return false;
  if (switchToCustom) await switchToCustom();
  fillSampleCase(C);
  if (showFilled) showFilled();
  return run ? await run() : true;
}
