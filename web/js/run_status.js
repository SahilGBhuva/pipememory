// Local run status: delayed working line, CANCEL, blocked second press and one cancel line.
// No dependency and no outside request. The run itself passes its own AbortController signal.
export const RUN_WORKING_DELAY_MS = 1000;
export const RUN_WORKING_TICK_MS = 200;
export const RUN_ALREADY_LINE = "A run is already going.";
export const RUN_CANCELLED_LINE = "Run cancelled.";
export const RUN_CANCEL_TEXT = "CANCEL";

export function workingLine(seconds) {
  const s = Math.max(1, Math.floor(Number(seconds) || 1));
  return `Working. ${s} s.`;
}

export function wireRunStatus({
  button = null,
  working = null,
  cancel = null,
  cancelled = null,
  reason = null,
  announce = () => {},
  onCancel = () => {},
  now = null,
  setIntervalFn = null,
  clearIntervalFn = null,
} = {}) {
  const clock = typeof now === "function"
    ? now
    : () => (globalThis.performance && typeof globalThis.performance.now === "function" ? globalThis.performance.now() : Date.now());
  const setInt = typeof setIntervalFn === "function"
    ? setIntervalFn
    : (globalThis.setInterval ? globalThis.setInterval.bind(globalThis) : () => null);
  const clearInt = typeof clearIntervalFn === "function"
    ? clearIntervalFn
    : (globalThis.clearInterval ? globalThis.clearInterval.bind(globalThis) : () => {});
  let state = "idle";
  let startedAt = 0;
  let timer = null;
  let lastSecond = 0;
  let shown = false;

  const hide = (el, yes = true) => { if (el) el.hidden = !!yes; };
  const setText = (el, text) => { if (el) el.textContent = text; };
  const cancelHasFocus = () => !!(cancel && cancel.ownerDocument && cancel.ownerDocument.activeElement === cancel);
  const restoreFocus = (hadFocus) => {
    if (!hadFocus || !button || typeof button.focus !== "function") return;
    try { button.focus(); } catch {}
  };

  function syncButton(busy) {
    if (!button) return;
    if (button.classList) {
      if (busy) button.classList.add("is-running");
      else button.classList.remove("is-running");
    }
    if (typeof button.setAttribute === "function") {
      if (busy) button.setAttribute("aria-busy", "true");
      else button.removeAttribute("aria-busy");
    }
  }

  function tick() {
    if (state !== "running") return;
    const elapsed = clock() - startedAt;
    if (elapsed < RUN_WORKING_DELAY_MS) return;
    const seconds = Math.max(1, Math.floor(elapsed / 1000));
    if (!shown) {
      shown = true;
      hide(working, false);
      hide(cancel, false);
    }
    if (seconds !== lastSecond) {
      lastSecond = seconds;
      setText(working, workingLine(seconds));
    }
  }

  function start() {
    if (state === "running") return false;
    state = "running";
    startedAt = clock();
    lastSecond = 0;
    shown = false;
    setText(working, "");
    hide(working, true);
    hide(cancel, true);
    hide(reason, true);
    hide(cancelled, true);
    syncButton(true);
    if (timer != null) clearInt(timer);
    timer = setInt(tick, RUN_WORKING_TICK_MS);
    return true;
  }

  function finish() {
    const hadFocus = cancelHasFocus();
    if (state === "running" && timer != null) clearInt(timer);
    timer = null;
    state = "idle";
    hide(working, true);
    hide(cancel, true);
    hide(reason, true);
    syncButton(false);
    restoreFocus(hadFocus);
  }

  function cancelRun() {
    if (state !== "running") return false;
    const hadFocus = cancelHasFocus();
    state = "cancelled";
    if (timer != null) clearInt(timer);
    timer = null;
    hide(working, true);
    hide(cancel, true);
    hide(reason, true);
    setText(cancelled, RUN_CANCELLED_LINE);
    hide(cancelled, false);
    syncButton(false);
    restoreFocus(hadFocus);
    try { onCancel(); } catch {}
    announce(RUN_CANCELLED_LINE);
    return true;
  }

  function repeat() {
    if (state !== "running") return false;
    setText(reason, RUN_ALREADY_LINE);
    hide(reason, false);
    announce(RUN_ALREADY_LINE);
    return true;
  }

  if (cancel) cancel.onclick = () => cancelRun();

  return {
    start,
    finish,
    cancel: cancelRun,
    repeat,
    tick,
    state: () => state,
    isRunning: () => state === "running",
  };
}
