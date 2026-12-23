// Screen-only comparison of the finished run with the latest saved run of the same case.
// Pure helpers: no DOM, no storage, no network. The shown range is the only input to the compare.

export const RUN_COMPARE_SAME = "This run is the same as the last saved one.";

const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const toNum = (v) => {
  if (typeof v === "number") return v;
  if (typeof v === "string" && v.trim() !== "") return Number(v);
  return NaN;
};

// Same precision rule as fmtR in app.js: the shown low figure sets the decimals, at most 3.
export function rangePrecision(low) {
  const d = Math.max(0, 2 - Math.floor(Math.log10(Math.max(Math.abs(low), 1e-9))));
  return Math.min(3, d);
}

export function formatRunRange(low, high) {
  if (!isNum(low) || !isNum(high)) return "–";
  const k = rangePrecision(low);
  return `${low.toFixed(k)}–${high.toFixed(k)}`;
}

function validRange(low, high) {
  const lo = toNum(low), hi = toNum(high);
  if (!isNum(lo) || !isNum(hi) || lo > hi) return null;
  return { low: lo, high: hi };
}

export function savedCaseDate(savedAt) {
  const raw = typeof savedAt === "string" ? savedAt.trim() : "";
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(raw);
  return m ? m[1] : "";
}

// Stored case text holds the exact saved range; summary columns are the fallback.
export function savedCaseRange(record) {
  if (!record || typeof record !== "object" || Array.isArray(record)) return null;
  if (typeof record.case_text === "string" && record.case_text.trim()) {
    try {
      const parsed = JSON.parse(record.case_text);
      const q = parsed && parsed.results && parsed.results.qoi && parsed.results.qoi.quantiles;
      const fromText = validRange(q && q.q05, q && q.q95);
      if (fromText) return fromText;
    } catch {
      // Fall through to the summary fields.
    }
  }
  return validRange(record.forecast_low, record.forecast_high);
}

// Latest same-name saved case by saved_at (the All cases order); a later row wins a tie.
export function latestSavedCase(cases, name) {
  const target = typeof name === "string" ? name.trim() : "";
  if (!target || !Array.isArray(cases)) return null;
  let best = null, bestDate = "";
  for (const record of cases) {
    if (!record || typeof record !== "object" || Array.isArray(record)) continue;
    if (String(record.case_name || "").trim() !== target) continue;
    const date = typeof record.saved_at === "string" ? record.saved_at.trim() : "";
    if (!best || date === bestDate || (date && (!bestDate || date > bestDate))) {
      best = record;
      bestDate = date || bestDate;
    }
  }
  return best;
}

function shownFigures(range) {
  const k = rangePrecision(range.low);
  return {
    low: Number(range.low.toFixed(k)),
    high: Number(range.high.toFixed(k)),
    k,
  };
}

// Compare only the rounded figures the answer shows.
export function compareRanges(savedRange, currentRange) {
  const s = shownFigures(savedRange), c = shownFigures(currentRange);
  const decimals = Math.max(s.k, c.k);
  if (s.low === c.low && s.high === c.high) return { kind: "same", amount: 0, decimals };
  const sMid = (s.low + s.high) / 2, cMid = (c.low + c.high) / 2;
  if (c.low > s.low && c.high > s.high) return { kind: "higher", amount: cMid - sMid, decimals };
  if (c.low < s.low && c.high < s.high) return { kind: "lower", amount: sMid - cMid, decimals };
  const sWidth = s.high - s.low, cWidth = c.high - c.low;
  if (cWidth > sWidth) return { kind: "wider", amount: cWidth - sWidth, decimals };
  if (cWidth < sWidth) return { kind: "narrower", amount: sWidth - cWidth, decimals };
  return { kind: "same", amount: 0, decimals };
}

export function runCompareLine({ name, cases, currentLow, currentHigh, unit = "µg/L" } = {}) {
  const saved = latestSavedCase(cases, name);
  if (!saved) return "";
  const date = savedCaseDate(saved.saved_at);
  if (!date) return "";
  const savedRange = savedCaseRange(saved);
  const currentRange = validRange(currentLow, currentHigh);
  if (!savedRange || !currentRange) return "";
  const u = typeof unit === "string" && unit.trim() ? unit.trim() : "µg/L";
  const head = `Last saved on ${date}: ${formatRunRange(savedRange.low, savedRange.high)} ${u}.`;
  const cmp = compareRanges(savedRange, currentRange);
  if (!cmp || cmp.kind === "same") return `${head} ${RUN_COMPARE_SAME}`;
  return `${head} This run is ${cmp.kind} by ${cmp.amount.toFixed(cmp.decimals)} ${u}.`;
}
