// Display options: screen-only larger text and high contrast toggles.
// Local only, no dependency, no request. Choices are remembered in local
// storage like the result chart toggle. The print report and saved report file
// are built by the server and are never changed by these screen options.
export const DISPLAY_KEY = "pm-display";
export const DISPLAY_TITLE = "Display";
export const DISPLAY_LARGE_TEXT = "LARGER TEXT";
export const DISPLAY_HIGH_CONTRAST = "HIGH CONTRAST";
export const DISPLAY_RESET_TEXT = "RESET DISPLAY";
export const DISPLAY_LARGE_ON = "Larger text on.";
export const DISPLAY_LARGE_OFF = "Larger text off.";
export const DISPLAY_CONTRAST_ON = "High contrast on.";
export const DISPLAY_CONTRAST_OFF = "High contrast off.";
export const DISPLAY_RESET_ANNOUNCE = "Display reset: larger text off, high contrast off.";
export const DISPLAY_SCALE = 1.25;

export function defaultDisplayPrefs() {
  return { largeText: false, highContrast: false };
}

export function normalizeDisplayPrefs(raw) {
  const o = raw && typeof raw === "object" ? raw : {};
  return { largeText: o.largeText === true, highContrast: o.highContrast === true };
}

export function readDisplayPrefs(storage) {
  if (!storage || typeof storage.getItem !== "function") return null;
  let raw;
  try { raw = storage.getItem(DISPLAY_KEY); } catch { return null; }
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return null;
    if (parsed.largeText !== true && parsed.largeText !== false) return null;
    if (parsed.highContrast !== true && parsed.highContrast !== false) return null;
    return normalizeDisplayPrefs(parsed);
  } catch {
    return null;
  }
}

export function writeDisplayPrefs(storage, prefs) {
  if (!storage || typeof storage.setItem !== "function") return false;
  const clean = normalizeDisplayPrefs(prefs);
  try {
    storage.setItem(DISPLAY_KEY, JSON.stringify(clean));
    return true;
  } catch {
    return false;
  }
}

export function displayClasses(prefs) {
  const p = normalizeDisplayPrefs(prefs);
  return { largeText: "display-large-text", highContrast: "display-high-contrast" };
}

export function wireDisplayOptions({ root, storage, announce, onChange, document: doc } = {}) {
  if (!root || typeof root.addEventListener !== "function") return null;
  const d = doc || (typeof document !== "undefined" ? document : null);
  const store = storage !== undefined
    ? storage
    : (() => { try { return typeof window !== "undefined" ? window.localStorage : null; } catch { return null; } })();
  let prefs = readDisplayPrefs(store) || defaultDisplayPrefs();
  const pick = (sel) => (typeof root.querySelector === "function" ? root.querySelector(sel) : null);
  const classes = displayClasses(prefs);

  function setClass(el, name, on) {
    if (!el || !el.classList) return;
    if (typeof el.classList.toggle === "function") el.classList.toggle(name, on);
    else if (on && typeof el.classList.add === "function") el.classList.add(name);
    else if (!on && typeof el.classList.remove === "function") el.classList.remove(name);
  }

  function apply(next) {
    prefs = normalizeDisplayPrefs(next);
    const html = d && d.documentElement;
    const body = d && d.body;
    for (const el of [html, body]) {
      setClass(el, classes.largeText, prefs.largeText);
      setClass(el, classes.highContrast, prefs.highContrast);
    }
    const largeBox = pick("#display-large-text");
    const contrastBox = pick("#display-high-contrast");
    if (largeBox) largeBox.checked = prefs.largeText;
    if (contrastBox) contrastBox.checked = prefs.highContrast;
  }

  function commit(next, changed) {
    prefs = normalizeDisplayPrefs(next);
    writeDisplayPrefs(store, prefs);
    apply(prefs);
    if (typeof onChange === "function") onChange({ ...prefs }, changed || null);
  }

  function setLargeText(on) {
    const next = { ...prefs, largeText: on === true };
    commit(next, "largeText");
    if (typeof announce === "function") announce(next.largeText ? DISPLAY_LARGE_ON : DISPLAY_LARGE_OFF);
    return next.largeText;
  }

  function setHighContrast(on) {
    const next = { ...prefs, highContrast: on === true };
    commit(next, "highContrast");
    if (typeof announce === "function") announce(next.highContrast ? DISPLAY_CONTRAST_ON : DISPLAY_CONTRAST_OFF);
    return next.highContrast;
  }

  function reset() {
    prefs = defaultDisplayPrefs();
    writeDisplayPrefs(store, prefs);
    apply(prefs);
    if (typeof onChange === "function") onChange({ ...prefs }, "reset");
    if (typeof announce === "function") announce(DISPLAY_RESET_ANNOUNCE);
    return { ...prefs };
  }

  apply(prefs);

  root.addEventListener("change", (e) => {
    const target = e && e.target;
    if (!target || !target.id) return;
    if (target.id === "display-large-text") setLargeText(target.checked === true);
    else if (target.id === "display-high-contrast") setHighContrast(target.checked === true);
  });

  root.addEventListener("click", (e) => {
    const target = e && e.target;
    const btn = target && typeof target.closest === "function" ? target.closest("#display-reset") : null;
    if (!btn) return;
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    reset();
  });

  return {
    prefs: () => ({ ...prefs }),
    largeText: () => prefs.largeText,
    highContrast: () => prefs.highContrast,
    setLargeText,
    setHighContrast,
    reset,
    apply: () => apply(prefs),
  };
}
