// Pure helpers for the last Custom pipe setup saved on this device.
export const SETUP_KEY = "pm-custom-setup";
export const SETUP_RESTORED_TEXT = "Form filled from your last setup";
export const SETUP_START_FRESH_TEXT = "Start fresh. Form reset to its starting values.";
export const SETUP_OPTION_KEYS = ["wallUnc", "sigmaEst", "largeEns", "flowUnc", "flowRamp", "wideRange"];

const FALLBACK_LIMITS = {
  inner_radius_cm: [0.3, 3.0],
  wall_cm: [0.1, 1.0],
  forecast_day: [1, 365],
  forecast_stagnation_hours: [1, 2000],
  budget: [0, 10],
};

function bounds(limits, key, fallback) {
  const value = limits && limits[key];
  if (Array.isArray(value) && value.length === 2 && Number.isFinite(+value[0]) && Number.isFinite(+value[1])) {
    return [+value[0], +value[1]];
  }
  return fallback;
}

function text(value) {
  return String(value ?? "").trim();
}

function number(value) {
  const raw = text(value);
  if (raw === "") return NaN;
  const n = Number(raw);
  return Number.isFinite(n) ? n : NaN;
}

function inBounds(value, range) {
  return Number.isFinite(value) && value >= range[0] && value <= range[1];
}

export function setupFromCustom(C, limits = {}, materials = null) {
  if (!C || typeof C !== "object") return null;
  const material = text(C.material);
  const allowed = Array.isArray(materials) && materials.length ? materials : null;
  if (!material || (allowed && !allowed.includes(material))) return null;

  const raRaw = text(C.ra), wallRaw = text(C.wall);
  const ra = number(raRaw), wall = number(wallRaw);
  if (!inBounds(ra, bounds(limits, "inner_radius_cm", FALLBACK_LIMITS.inner_radius_cm))) return null;
  if (!inBounds(wall, bounds(limits, "wall_cm", FALLBACK_LIMITS.wall_cm))) return null;

  const forecastRaw = text(C.forecastDay), forecast = number(forecastRaw);
  if (!Number.isInteger(forecast) || !inBounds(forecast, bounds(limits, "forecast_day", FALLBACK_LIMITS.forecast_day))) return null;

  const waitRaw = text(C.waitHours), wait = number(waitRaw);
  if (!Number.isInteger(wait) || !inBounds(wait, bounds(limits, "forecast_stagnation_hours", FALLBACK_LIMITS.forecast_stagnation_hours))) return null;

  const budgetRaw = text(C.budget), budget = number(budgetRaw);
  if (!Number.isInteger(budget) || !inBounds(budget, bounds(limits, "budget", FALLBACK_LIMITS.budget))) return null;

  const obs = Array.isArray(C.obs) ? C.obs : [];
  if (!obs.length) return null;
  const sampleDays = [];
  let prev = null;
  for (const o of obs) {
    if (!o || typeof o !== "object") return null;
    const dayRaw = text(o.t_start), hoursRaw = text(o.hours);
    const day = number(dayRaw), hours = number(hoursRaw);
    if (!inBounds(day, [0, 365]) || !Number.isFinite(hours) || hours <= 0 || hours > 720) return null;
    if (typeof o.sampled !== "boolean") return null;
    if (prev && (day < prev.day - 1e-9 || day < prev.day + prev.hours / 24 - 1e-9)) return null;
    if (day + hours / 24 > forecast + 1e-9) return null;
    prev = { day, hours };
    sampleDays.push({ flushDay: dayRaw, standHours: hoursRaw, sampled: o.sampled });
  }

  const options = {};
  for (const key of SETUP_OPTION_KEYS) {
    if (typeof C[key] !== "boolean") return null;
    options[key] = C[key];
  }
  if (options.flowRamp) options.flowUnc = false;

  return {
    version: 1,
    pipeSize: { material, innerRadiusCm: raRaw, wallCm: wallRaw },
    sampleDays,
    budget: budgetRaw,
    forecastDay: forecastRaw,
    waitHours: waitRaw,
    options,
  };
}

export function writeSavedSetup(storage, C, limits = {}, materials = null) {
  const setup = setupFromCustom(C, limits, materials);
  if (!setup || !storage) return null;
  try {
    storage.setItem(SETUP_KEY, JSON.stringify(setup));
  } catch {
    return null;
  }
  return setup;
}

export function readSavedSetup(storage, limits = {}, materials = null) {
  if (!storage) return null;
  let raw;
  try {
    raw = storage.getItem(SETUP_KEY);
  } catch {
    return null;
  }
  if (!raw) return null;
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!data || typeof data !== "object" || Array.isArray(data) || data.version !== 1) return null;
  const pipe = data.pipeSize, days = data.sampleDays, options = data.options;
  if (!pipe || typeof pipe !== "object" || Array.isArray(pipe)) return null;
  if (!Array.isArray(days) || !options || typeof options !== "object" || Array.isArray(options)) return null;
  const C = {
    material: pipe.material,
    ra: pipe.innerRadiusCm,
    wall: pipe.wallCm,
    forecastDay: data.forecastDay,
    waitHours: data.waitHours,
    budget: data.budget,
    obs: days.map((d) => ({ t_start: d && d.flushDay, hours: d && d.standHours, sampled: d && d.sampled })),
  };
  for (const key of SETUP_OPTION_KEYS) C[key] = options[key];
  return setupFromCustom(C, limits, materials);
}

export function clearSavedSetup(storage) {
  if (!storage) return false;
  try {
    storage.removeItem(SETUP_KEY);
    return true;
  } catch {
    return false;
  }
}
