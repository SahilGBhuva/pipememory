// TREND view: put the saved runs of one case in date order and say how the
// forecast moved. Pure helpers only: no DOM, no storage, no network.
//
// A "run" is one saved case record (the same shape as the saved cases list).
// Runs of the same case share a case name. Units and stagnation times must
// match before any comparison is made; mixed units are never mixed in one view.

export const TREND_SINGLE_RUN =
  "This case has only one saved run, so it cannot be compared.";
export const TREND_MIXED_UNITS =
  "The saved runs use different units, so they cannot be compared.";
export const TREND_MIXED_STAGNATION =
  "The saved runs use different stagnation times, so they cannot be compared.";

const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const toNum = (v) => {
  if (typeof v === "number") return v;
  if (typeof v === "string" && v.trim() !== "") {
    const n = Number(v);
    return Number.isFinite(n) ? n : NaN;
  }
  return NaN;
};

function normUnit(u) {
  return String(u ?? "").trim().toLowerCase().replace(/µ/g, "u");
}

export function savedCaseDate(savedAt) {
  const raw = typeof savedAt === "string" ? savedAt.trim() : "";
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(raw);
  return m ? m[1] : "";
}

export function savedCaseRange(record) {
  if (!record || typeof record !== "object" || Array.isArray(record)) return null;
  if (typeof record.case_text === "string" && record.case_text.trim()) {
    try {
      const parsed = JSON.parse(record.case_text);
      const q = parsed && parsed.results && parsed.results.qoi && parsed.results.qoi.quantiles;
      const lo = toNum(q && q.q05);
      const hi = toNum(q && q.q95);
      if (isNum(lo) && isNum(hi) && lo <= hi) return { low: lo, high: hi };
    } catch {
      // Fall through to the summary fields.
    }
  }
  const lo = toNum(record.forecast_low != null ? record.forecast_low : record.fit_q05);
  const hi = toNum(record.forecast_high != null ? record.forecast_high : record.fit_q95);
  if (isNum(lo) && isNum(hi) && lo <= hi) return { low: lo, high: hi };
  return null;
}

export function savedCaseUnit(record) {
  if (!record || typeof record !== "object" || Array.isArray(record)) return "";
  if (typeof record.unit === "string" && record.unit.trim()) return record.unit.trim();
  if (typeof record.case_text === "string" && record.case_text.trim()) {
    try {
      const parsed = JSON.parse(record.case_text);
      const u = parsed && parsed.results && parsed.results.units;
      if (typeof u === "string" && u.trim()) return u.trim();
    } catch {
      // Fall through.
    }
  }
  return "";
}

export function savedCaseWait(record) {
  if (!record || typeof record !== "object" || Array.isArray(record)) return NaN;
  let v = toNum(record.sample_wait_hours != null ? record.sample_wait_hours : record.forecast_stagnation_hours);
  if (isNum(v)) return v;
  if (typeof record.case_text === "string" && record.case_text.trim()) {
    try {
      const parsed = JSON.parse(record.case_text);
      const inp = parsed && parsed.inputs;
      v = toNum(inp && (inp.forecast_stagnation_hours != null ? inp.forecast_stagnation_hours : inp.stagnation_hours));
      if (isNum(v)) return v;
      const qoi = parsed && parsed.results && parsed.results.qoi;
      v = toNum(qoi && (qoi.stagnation_hours != null ? qoi.stagnation_hours : qoi.tau != null ? Number(qoi.tau) * 24 : NaN));
      if (isNum(v)) return v;
    } catch {
      // Fall through.
    }
  }
  return NaN;
}

export function savedCaseQ50(record) {
  if (!record || typeof record !== "object" || Array.isArray(record)) return NaN;
  let v = toNum(record.fit_q50);
  if (isNum(v)) return v;
  if (typeof record.case_text === "string" && record.case_text.trim()) {
    try {
      const parsed = JSON.parse(record.case_text);
      const q = parsed && parsed.results && parsed.results.qoi && parsed.results.qoi.quantiles;
      v = toNum(q && q.q50);
      if (isNum(v)) return v;
    } catch {
      // Fall through.
    }
  }
  const r = savedCaseRange(record);
  if (r) return (r.low + r.high) / 2;
  return NaN;
}

// One case's saved runs, in saved_at order (oldest first).
export function trendRuns(cases, name) {
  const target = typeof name === "string" ? name.trim() : "";
  if (!target || !Array.isArray(cases)) return [];
  const out = [];
  for (const record of cases) {
    if (!record || typeof record !== "object" || Array.isArray(record)) continue;
    if (String(record.case_name || "").trim() !== target) continue;
    out.push(record);
  }
  out.sort((a, b) => {
    const da = String(a && a.saved_at || "").trim();
    const db = String(b && b.saved_at || "").trim();
    if (da < db) return -1;
    if (da > db) return 1;
    return 0;
  });
  return out;
}

function runMetric(run) {
  const r = savedCaseRange(run);
  if (r) return r.low;
  const q = savedCaseQ50(run);
  if (isNum(q)) return q;
  return NaN;
}

function rangePrecision(low) {
  const d = Math.max(0, 2 - Math.floor(Math.log10(Math.max(Math.abs(low), 1e-9))));
  return Math.min(3, d);
}

function fmtTrendNum(x) {
  if (!isNum(x)) return "";
  const k = rangePrecision(x);
  let s = x.toFixed(k);
  if (s.indexOf(".") >= 0) s = s.replace(/0+$/, "").replace(/\.$/, "");
  return s;
}

export function trendStatus(cases, name) {
  const runs = trendRuns(cases, name);
  if (runs.length < 2) {
    return { ok: false, reason: "single", runs, line: TREND_SINGLE_RUN };
  }
  const units = runs.map(savedCaseUnit).map(normUnit);
  if (new Set(units.filter((u) => u !== "")).size > 1 || units.some((u) => u === "")) {
    // Only refuse when units actually differ; a blank unit is allowed to fall back.
    const present = units.filter((u) => u !== "");
    if (new Set(present).size > 1) {
      return { ok: false, reason: "units", runs, line: TREND_MIXED_UNITS };
    }
  }
  const waits = runs.map(savedCaseWait);
  const presentWaits = waits.filter(isNum);
  if (presentWaits.length >= 2 && new Set(presentWaits.map((w) => String(w))).size > 1) {
    return { ok: false, reason: "stagnation", runs, line: TREND_MIXED_STAGNATION };
  }
  return { ok: true, reason: "ok", runs, line: "" };
}

// Build the plain trend line. Accepts (cases, name, unit) or an object.
export function trendLine(...args) {
  let cases, name, unit;
  if (args.length === 1 && args[0] && typeof args[0] === "object" && !Array.isArray(args[0])) {
    const o = args[0];
    cases = o.cases || o.runs || o.records || o.savedCases;
    name = o.name || o.caseName || o.case_name;
    unit = o.unit;
  } else {
    cases = args[0];
    name = args[1];
    unit = args[2];
  }
  const status = trendStatus(cases, name);
  if (!status.ok) return status.line;
  const runs = status.runs;
  const first = runMetric(runs[0]);
  const last = runMetric(runs[runs.length - 1]);
  if (!isNum(first) || !isNum(last)) return "";
  const u = (typeof unit === "string" && unit.trim())
    ? unit.trim()
    : (savedCaseUnit(runs[0]) || "µg/L");
  const n = runs.length;
  let verb = "stayed the same";
  if (last < first) verb = "fell";
  else if (last > first) verb = "rose";
  if (verb === "fell" || verb === "rose") {
    return `The forecast ${verb} from ${fmtTrendNum(first)} to ${fmtTrendNum(last)} ${u} over ${n} visits.`;
  }
  return `The forecast stayed at ${fmtTrendNum(first)} ${u} over ${n} visits.`;
}

// Aliases kept for callers that use other names.
export const caseTrendLine = trendLine;
export const trendSummaryLine = trendLine;
export const trendLineText = trendLine;
export const TREND_LINE = trendLine;

// Convenience: the ordered forecast values for the view (one per run).
export function trendValues(cases, name) {
  return trendRuns(cases, name).map((r) => ({
    saved_at: r.saved_at,
    date: savedCaseDate(r.saved_at),
    low: savedCaseRange(r) ? savedCaseRange(r).low : NaN,
    high: savedCaseRange(r) ? savedCaseRange(r).high : NaN,
    q50: savedCaseQ50(r),
    unit: savedCaseUnit(r),
    wait: savedCaseWait(r),
  }));
}
