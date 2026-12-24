// Shared keyboard and screen-reader helpers (no dependencies, local only).
// One live line per finished run, with the day forecast and the plan count.
export function nextLiveLine(current, text) {
  const line = String(text ?? "").replace(/\s+/g, " ").trim();
  if (!line || String(current ?? "").trim() === line) return null;
  return line;
}

export function runFinishedLine(r, mode, formatRange) {
  const q = r?.qoi?.quantiles;
  if (!q) return "Run finished.";
  const unit = mode === "epa" ? "mg/L" : "µg/L";
  const day = mode === "epa" ? 27 : r.qoi.t_start;
  const n = Array.isArray(r?.plan) ? r.plan.length : 0;
  const range = typeof formatRange === "function" ? formatRange(q.q05, q.q95) : `${q.q05}–${q.q95}`;
  const mismatchWarning = Array.isArray(r?.diagnostics?.warnings)
    ? r.diagnostics.warnings.find((w) => String(w).startsWith("Model mismatch:"))
    : null;
  const mismatchDay = mismatchWarning?.match(/day (\S+)/)?.[1]
    ?? (mode === "epa" ? 27 : r?.qoi?.t_start);
  const mismatch = r?.diagnostics?.mismatch
    ? ` Model mismatch: the measurement on day ${mismatchDay} is further from every modelled history than the model allows, so do not rely on the forecast.`
    : "";
  return `Run finished. Day-${day} forecast ${range} ${unit}. ${n} test${n === 1 ? "" : "s"} in the plan.${mismatch}`;
}
