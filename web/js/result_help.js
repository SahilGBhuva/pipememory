// Plain-English explanations for the result numbers. Local only, no dependency.
export const HELP_BUTTON_TEXT = "What does this mean?";
export const HOW_TO_READ_TEXT = "How to read this";
export const HOW_TO_READ_NOTE = "Opens the first explanation: the day forecast range.";

export const RESULT_HELP = {
  forecast: {
    name: "Day forecast range",
    text: "This range is the model's forecast of the benzene level in the first draw on the forecast day, after the water stands for the wait you set. It is a 90% range: if the model is right, about 9 out of 10 forecasts like this contain the true value. The range can narrow with more lab results, and it changes with the forecast day, the wait, the pipe size and how well the model matches your measurements.",
  },
  plan: {
    name: "Test plan count",
    text: "This is the number of extra lab tests the model recommends, out of the budget you set. The model picks the tests expected to cut the forecast range the most, so the count can be lower than the budget when more tests are not expected to help. A larger budget, a later forecast day or different lab results can change the plan.",
  },
  wait: {
    name: "Sample wait",
    text: "This is how long the water stands in the pipe before the first draw is taken on the forecast day. A longer wait gives the pipe wall more time to release benzene into still water, so the forecast can rise. The same wait is used for the forecast and for the test plan.",
  },
  wall: {
    name: "Wall check line",
    text: "This line shows the forecast with the pipe wall 20% thinner, as entered, and 25% thicker. A small spread means a small error in the wall thickness changes the forecast only a little. A large spread means the wall thickness matters, so measure the wall or treat the range with more caution.",
  },
  fit: {
    name: "Fit quality",
    text: "This line says how well the possible pasts (simulated contamination histories) match your measurements. A good fit means at least one possible past explains the results within lab error; model mismatch means none does, so do not rely on the forecast. More lab results, or a test on a day that separates the possible pasts, can show whether the fit is reliable.",
  },
};

let helpSeq = 0;

// One small button and one hidden panel. The sr-only suffix gives each button a clear name.
export function resultHelp(key) {
  const help = RESULT_HELP[key];
  if (!help) return "";
  const n = ++helpSeq;
  const btnId = `rh-btn-${key}-${n}`;
  const panelId = `rh-text-${key}-${n}`;
  return `<span class="help-wrap"><button type="button" class="help-q" id="${btnId}" data-help="${key}" aria-expanded="false" aria-controls="${panelId}">${HELP_BUTTON_TEXT}<span class="sr-only">: ${help.name}</span></button><span class="help-text" id="${panelId}" role="region" aria-labelledby="${btnId}" tabindex="-1" hidden>${help.text}</span></span>`;
}

export function howToRead() {
  return `<button type="button" class="help-howto" data-help-open="forecast">${HOW_TO_READ_TEXT}</button>`;
}

export function howToReadLine() {
  return `<div class="result-howto">${howToRead()}<span class="help-note">${HOW_TO_READ_NOTE}</span></div>`;
}

// One open explanation at a time. Escape closes it and returns focus to its button.
export function wireResultHelp(doc, root = doc) {
  if (!doc || typeof doc.addEventListener !== "function") return null;
  let open = null;

  function panelFor(btn) {
    const id = btn && typeof btn.getAttribute === "function" ? btn.getAttribute("aria-controls") : "";
    if (id && typeof doc.getElementById === "function") {
      const byId = doc.getElementById(id);
      if (byId) return byId;
    }
    const wrap = btn && typeof btn.closest === "function" ? btn.closest(".help-wrap") : null;
    return wrap && typeof wrap.querySelector === "function" ? wrap.querySelector(".help-text") : null;
  }

  function close(refocus = false) {
    if (!open) return;
    const { btn, panel } = open;
    open = null;
    if (btn) btn.setAttribute("aria-expanded", "false");
    if (panel) panel.hidden = true;
    if (refocus && btn && typeof btn.focus === "function") btn.focus();
  }

  function show(btn) {
    if (!btn || typeof btn.setAttribute !== "function") return false;
    const panel = panelFor(btn);
    if (!panel) return false;
    if (open && open.btn === btn) { close(true); return false; }
    close(false);
    btn.setAttribute("aria-expanded", "true");
    panel.hidden = false;
    open = { btn, panel };
    if (typeof panel.focus === "function") panel.focus();
    return true;
  }

  function openKey(key, scope = null) {
    const base = scope || root || doc;
    let btn = base && typeof base.querySelector === "function" ? base.querySelector(`.help-q[data-help="${key}"]`) : null;
    if (!btn && typeof doc.querySelector === "function") btn = doc.querySelector(`.help-q[data-help="${key}"]`);
    return show(btn);
  }

  doc.addEventListener("click", (e) => {
    const target = e && e.target;
    if (!target || typeof target.closest !== "function") return;
    const btn = target.closest(".help-q");
    if (btn && (!root || root === doc || typeof root.contains !== "function" || root.contains(btn))) {
      if (typeof e.preventDefault === "function") e.preventDefault();
      show(btn);
      return;
    }
    const opener = target.closest("[data-help-open]");
    if (opener) {
      if (typeof e.preventDefault === "function") e.preventDefault();
      const key = typeof opener.getAttribute === "function" ? opener.getAttribute("data-help-open") : "forecast";
      const scope = (opener.closest && (opener.closest(".cu-result") || opener.closest("#ch3-diag"))) || root || doc;
      openKey(key, scope);
    }
  });

  doc.addEventListener("keydown", (e) => {
    if (!e || e.key !== "Escape" || !open) return;
    const target = e.target;
    if (target && typeof target.closest === "function" && target.closest("dialog[open]")) return;
    if (typeof e.preventDefault === "function") e.preventDefault();
    close(true);
  });

  return { open: openKey, show, close, current: () => open };
}
