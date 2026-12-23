// Your first run: a local, self-ticking guide for the Field workflow.
// It only reads existing state and moves focus to existing controls.
export const FIRST_RUN_KEY = "pm-first-run";
export const FIRST_RUN_TITLE = "Your first run";
export const FIRST_RUN_HIDE_TEXT = "HIDE THIS";
export const FIRST_RUN_SHOW_LINK_TEXT = "SHOW YOUR FIRST RUN";
export const FIRST_RUN_SHOW_STEPS_TEXT = "SHOW STEPS";
export const FIRST_RUN_HIDE_STEPS_TEXT = "HIDE STEPS";
export const FIRST_RUN_DONE_TEXT = "Your first run is done.";
export const FIRST_RUN_STEP_LABELS = [
  "Load a data file",
  "Check the data",
  "Set the detection limit",
  "Run the check",
];
export const FIRST_RUN_BUTTON_LABELS = [
  "LOAD A FILE",
  "CHECK THE DATA",
  "SET THE LIMIT",
  "RUN THE CHECK",
];
export const FIRST_RUN_HIDDEN_ANNOUNCE = "Your first run hidden. Use Help to show it again.";
export const FIRST_RUN_SHOWN_ANNOUNCE = "Your first run shown.";
const DL_FALLBACK_RANGE = [1e-6, 1790000];

function cleanRange(range) {
  const lo = Number(Array.isArray(range) ? range[0] : NaN);
  const hi = Number(Array.isArray(range) ? range[1] : NaN);
  if (Number.isFinite(lo) && Number.isFinite(hi) && lo > 0 && hi >= lo) return [lo, hi];
  return DL_FALLBACK_RANGE.slice();
}

export function firstRunStepDone(state = {}) {
  const s = state && typeof state === "object" ? state : {};
  const file = s.file && typeof s.file === "object" ? s.file : null;
  const check = file && file.check && typeof file.check === "object" ? file.check : null;
  const obs = Array.isArray(s.obs) ? s.obs : [];
  const rowsRead = Number(check && check.rows_read);

  // 1. A data file is loaded and its rows are read.
  const loadDone = !!(check && check.ok === true && !file.error && Number.isFinite(rowsRead) && rowsRead > 0 && obs.length > 0);

  // 2. The data check passes.
  const checkDone = !!(check && check.ok === true);

  // 3. A valid limit is in place on every row.
  const range = cleanRange(s.dlRange);
  const limitDone = obs.length > 0 && obs.every((o) => {
    if (!o || typeof o !== "object") return false;
    const dl = Number(o.dl);
    return Number.isFinite(dl) && dl > 0 && dl >= range[0] && dl <= range[1];
  });

  // 4. A run finished for the current Field inputs and is not pending or stale.
  const runDone = !!(s.res && s.pending !== true && s.runCurrent !== false && s.dataChanged !== true);

  return [loadDone, checkDone, limitDone, runDone];
}

function asDoneArray(done) {
  if (Array.isArray(done)) return done.slice(0, 4).map((v) => v === true);
  return firstRunStepDone(done);
}

export function firstRunDoneCount(done) {
  return asDoneArray(done).filter(Boolean).length;
}

export function firstRunCountLine(done) {
  return `${firstRunDoneCount(done)} of 4 done`;
}

export function firstRunAllDone(done) {
  return firstRunDoneCount(done) === 4;
}

export function defaultFirstRunHidden(hasSavedCases) {
  return hasSavedCases === true;
}

export function readFirstRunPrefs(storage) {
  if (!storage || typeof storage.getItem !== "function") return null;
  let raw;
  try { raw = storage.getItem(FIRST_RUN_KEY); } catch { return null; }
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed) || typeof parsed.hidden !== "boolean") return null;
    return { hidden: parsed.hidden };
  } catch {
    return null;
  }
}

export function writeFirstRunPrefs(storage, prefs) {
  if (!storage || typeof storage.setItem !== "function") return false;
  const hidden = !!(prefs && prefs.hidden === true);
  try {
    storage.setItem(FIRST_RUN_KEY, JSON.stringify({ hidden }));
    return true;
  } catch {
    return false;
  }
}

export function initialFirstRunHidden(storage, hasSavedCases) {
  const saved = readFirstRunPrefs(storage);
  return saved ? saved.hidden === true : defaultFirstRunHidden(hasSavedCases);
}

function focusFirstRun(section) {
  if (!section) return;
  const heading = typeof section.querySelector === "function" ? section.querySelector("#first-run-h") : null;
  const target = heading || section;
  if (target && typeof target.setAttribute === "function" && !target.hasAttribute?.("tabindex")) target.setAttribute("tabindex", "-1");
  if (section && typeof section.scrollIntoView === "function") {
    try { section.scrollIntoView({ block: "start" }); } catch {}
  }
  if (target && typeof target.focus === "function") {
    try { target.focus({ preventScroll: true }); } catch { try { target.focus(); } catch {} }
  }
}

export function wireFirstRun({
  section, countLine, doneLine, hideButton, toggleButton, showLink, dialog,
  storage, hasSavedCases = false, getState, getMode, onGo, onReveal, onHide, closeHelp, announce,
} = {}) {
  let hidden = initialFirstRunHidden(storage, hasSavedCases);
  let stepsOpen = false;
  const stepEls = section && typeof section.querySelectorAll === "function"
    ? Array.from(section.querySelectorAll("[data-first-step]")) : [];

  function applyOpen() {
    if (!section) return;
    if (section.classList && typeof section.classList.toggle === "function") section.classList.toggle("steps-open", stepsOpen);
    if (toggleButton) {
      toggleButton.setAttribute("aria-expanded", stepsOpen ? "true" : "false");
      toggleButton.textContent = stepsOpen ? FIRST_RUN_HIDE_STEPS_TEXT : FIRST_RUN_SHOW_STEPS_TEXT;
    }
  }

  function sync() {
    if (!section) return;
    let state = {};
    try { state = typeof getState === "function" ? getState() : {}; } catch { state = {}; }
    const done = firstRunStepDone(state);
    const n = firstRunDoneCount(done);
    const allDone = n === 4;
    if (countLine) {
      countLine.textContent = firstRunCountLine(done);
      if (countLine.classList && typeof countLine.classList.toggle === "function") countLine.classList.toggle("is-complete", allDone);
    }
    if (doneLine) doneLine.hidden = !allDone;
    if (hideButton) hideButton.hidden = !allDone;
    stepEls.forEach((el, i) => {
      const isDone = done[i] === true;
      if (el.classList && typeof el.classList.toggle === "function") el.classList.toggle("is-done", isDone);
      el.setAttribute("data-done", isDone ? "true" : "false");
      const tick = typeof el.querySelector === "function" ? el.querySelector(".first-run-tick") : null;
      if (tick) tick.textContent = isDone ? "✓" : "";
      const stateLine = typeof el.querySelector === "function" ? el.querySelector(".first-run-state") : null;
      if (stateLine) stateLine.textContent = isDone ? "Done" : "Not done";
    });
    let modeOk = true;
    try { modeOk = typeof getMode !== "function" || getMode() === "field"; } catch { modeOk = true; }
    const visible = !hidden && modeOk;
    section.hidden = !visible;
    if (typeof section.setAttribute === "function") section.setAttribute("hidden", visible ? null : "");
    if (visible && typeof section.removeAttribute === "function") section.removeAttribute("hidden");
    applyOpen();
  }

  function setHidden(next) {
    hidden = next === true;
    writeFirstRunPrefs(storage, { hidden });
    sync();
  }

  function hide() {
    setHidden(true);
    if (typeof onHide === "function") {
      try { onHide(); } catch {}
    }
    if (typeof announce === "function") announce(FIRST_RUN_HIDDEN_ANNOUNCE);
  }

  async function showFromHelp(event) {
    if (event && typeof event.preventDefault === "function") event.preventDefault();
    if (typeof closeHelp === "function") closeHelp();
    else if (dialog && typeof dialog.close === "function" && dialog.open) dialog.close();
    if (typeof onReveal === "function") {
      try { await onReveal(); } catch {}
    }
    setHidden(false);
    sync();
    focusFirstRun(section);
    // A native dialog close event can restore its opener after this handler; keep focus in the panel.
    if (typeof setTimeout === "function") setTimeout(() => focusFirstRun(section), 0);
    if (typeof announce === "function") announce(FIRST_RUN_SHOWN_ANNOUNCE);
  }

  stepEls.forEach((el) => {
    let buttons = [];
    if (typeof el.querySelectorAll === "function") {
      try { buttons = Array.from(el.querySelectorAll("[data-first-go]")); } catch { buttons = []; }
    }
    if (!buttons.length) {
      const one = typeof el.querySelector === "function" ? el.querySelector("[data-first-go]") : null;
      if (one) buttons = [one];
    }
    for (const btn of buttons) {
      if (!btn || typeof btn.addEventListener !== "function") continue;
      btn.addEventListener("click", (e) => {
        if (e && typeof e.preventDefault === "function") e.preventDefault();
        if (typeof onGo === "function") onGo(el.getAttribute("data-first-step"), btn.getAttribute("data-first-go"));
      });
    }
  });

  if (hideButton && typeof hideButton.addEventListener === "function") {
    hideButton.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      hide();
    });
  }

  if (toggleButton && typeof toggleButton.addEventListener === "function") {
    toggleButton.addEventListener("click", (e) => {
      if (e && typeof e.preventDefault === "function") e.preventDefault();
      stepsOpen = !stepsOpen;
      applyOpen();
    });
  }

  if (showLink && typeof showLink.addEventListener === "function") {
    showLink.addEventListener("click", showFromHelp);
  }

  sync();

  return {
    sync,
    hide,
    show: () => showFromHelp(),
    isHidden: () => hidden,
    stepsOpen: () => stepsOpen,
    toggleSteps: () => { stepsOpen = !stepsOpen; applyOpen(); return stepsOpen; },
  };
}
