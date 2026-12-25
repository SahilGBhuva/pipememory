// Short plain-English summary of a finished result, for sharing by clipboard.
// Local module only: no network, no dependency.

export const SEND_RESULT_BUTTON_TEXT = "SEND THIS RESULT";
export const SEND_RESULT_COPIED_TEXT = "COPIED";

function fmt(x) {
  if (x == null || !Number.isFinite(x)) return "—";
  const a = Math.abs(x);
  const d = a >= 100 ? 0 : a >= 10 ? 1 : a >= 1 ? 2 : 3;
  return Number(x).toFixed(d);
}

function tauLabel(tau) {
  return (tau * 24 < 48) ? `${Math.round(tau * 24)} h` : `${+Number(tau).toFixed(1)} d`;
}

export function buildSendResultMessage(result, mode, opts) {
  opts = opts || {};
  if (!result || !result.qoi) return "";
  const epa = mode === "epa";
  const q = result.qoi.quantiles || {};
  const day = epa ? 27 : (result.qoi.t_start != null ? result.qoi.t_start : result.qoi.day);
  const unit = epa ? "mg/L" : "µg/L";
  const range = `${fmt(q.q05)}–${fmt(q.q95)} ${unit}`;
  const src = epa ? "real EPA lab data"
    : (opts.sample ? "the sample case"
      : (mode === "custom" ? "your measurements" : "a simulated site"));
  const wait = (result.forecast_stagnation_hours != null) ? result.forecast_stagnation_hours
    : (result.qoi && result.qoi.stagnation_hours != null ? result.qoi.stagnation_hours : null);
  const dl = result.diagnostics ? result.diagnostics.dl : null;
  const warnings = (result.diagnostics && Array.isArray(result.diagnostics.warnings)) ? result.diagnostics.warnings : [];
  const mismatch = !!(result.diagnostics && result.diagnostics.mismatch)
    || warnings.some((w) => String(w).toLowerCase().startsWith("model mismatch"));
  const limitWarning = warnings.some((w) => /limit/i.test(String(w)));
  const plan = Array.isArray(result.plan) ? result.plan : [];
  const p = plan.length ? plan[0] : null;
  const noRoom = !epa && warnings.some((w) => String(w).startsWith("NO ROOM FOR NEW TESTS"));
  const fc = epa
    ? `day-27 forecast ${fmt(q.q05)}–${fmt(q.q95)} mg/L (lab-soak scale: 1 mg/L = 1,000 µg/L)`
    : `day-${day} forecast (sample wait: ${wait} hours) ${fmt(q.q05)}–${fmt(q.q95)} µg/L`;
  const nx = p
    ? (epa ? `analyse the day-${p.day} extraction` : `flush on day ${p.t_start}, ${tauLabel(p.tau)} stagnation`)
    : (noRoom ? "no test fits before the forecast day" : "no test adds information");
  const sentence = `Now, from ${src}: ${fc} (90% interval, simulated) · next test: ${nx}.`;
  const nextTest = p
    ? (epa ? `day ${p.day}` : `day ${p.t_start}`)
    : "no test adds information";
  const lines = [];
  lines.push("PipeMemory result summary (simulated; not a safety determination).");
  lines.push("");
  lines.push(sentence);
  lines.push("");
  const condParts = [`forecast day ${day}`];
  if (wait != null) condParts.push(`sample wait ${wait} hours`);
  else if (epa) condParts.push("3-day stagnation");
  condParts.push(`detection limit ${dl} ${unit}`);
  lines.push(`Test conditions: ${condParts.join("; ")}.`);
  lines.push(`Next test date: ${nextTest}.`);
  lines.push("What to do: share this summary with your client or landlord and keep the original lab results.");
  if (mismatch) lines.push("Model mismatch warning: do not rely on this forecast.");
  if (limitWarning) lines.push("Limit warning: a model limit applies; see the full warning list.");
  return lines.join("\n");
}

export function wireSendResult(opts) {
  opts = opts || {};
  const button = opts.button;
  const box = opts.box;
  const getSource = typeof opts.getSource === "function" ? opts.getSource : () => null;
  const announce = typeof opts.announce === "function" ? opts.announce : () => {};
  const notify = typeof opts.notify === "function" ? opts.notify : () => {};
  const copyText = typeof opts.copyText === "function" ? opts.copyText : async (t) => {
    if (navigator && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      return navigator.clipboard.writeText(t);
    }
    throw new Error("clipboard blocked");
  };
  const setTimeoutFn = typeof opts.setTimeoutFn === "function" ? opts.setTimeoutFn : (fn) => setTimeout(fn, 1600);
  const clearTimeoutFn = typeof opts.clearTimeoutFn === "function" ? opts.clearTimeoutFn : (id) => clearTimeout(id);
  if (!button || !box) return null;
  let timer = null;
  button.addEventListener("click", async () => {
    const src = getSource() || {};
    const text = buildSendResultMessage(src.result, src.mode, src);
    box.value = text;
    if ("hidden" in box) box.hidden = false;
    box.removeAttribute && box.removeAttribute("hidden");
    try {
      await copyText(text);
      button.textContent = SEND_RESULT_COPIED_TEXT;
      if (timer) clearTimeoutFn(timer);
      timer = setTimeoutFn(() => { button.textContent = SEND_RESULT_BUTTON_TEXT; });
      announce("Result summary copied.");
    } catch (e) {
      button.textContent = SEND_RESULT_BUTTON_TEXT;
      if (box.focus) box.focus();
      if (box.select) box.select();
      if (box.setSelectionRange) box.setSelectionRange(0, text.length);
      notify("Clipboard blocked: the summary is selected below.", true);
    }
  });
  return { button, box };
}
