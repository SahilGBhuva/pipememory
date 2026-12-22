// Result chart: a small canvas picture of the measured results and the simulated
// forecast curve. Local only, no dependency, no request. It reads only numbers
// already present in the finished result object (the same numbers the result
// numbers and the existing evidence chart read), never recomputing them here.
export const RESULT_CHART_TITLE = "Result chart";
export const RESULT_CHART_KEY = "pm-result-chart";
export const RESULT_CHART_HIDE_TEXT = "HIDE CHART";
export const RESULT_CHART_SHOW_TEXT = "SHOW CHART";
export const RESULT_CHART_ANNOUNCE = "Result chart drawn.";
export const RESULT_CHART_LABEL = "Result chart: measured results as dots and the simulated forecast curve as a dashed line.";
export const RESULT_CHART_PREF_SHOWN = "shown";
export const RESULT_CHART_PREF_HIDDEN = "hidden";
export const RESULT_CHART_SMALL_MAX = 760;
export const RESULT_CHART_HEIGHT = 204;
export const RESULT_CHART_LINE_DASH = [7, 4];

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const isNum = (v) => typeof v === "number" && Number.isFinite(v);

// Same range format the result numbers use (formatRange in app.js).
function fmtRange(a, b) {
  if (a == null || b == null) return "–";
  const d = Math.max(0, 2 - Math.floor(Math.log10(Math.max(Math.abs(a), 1e-9))));
  const k = Math.min(3, d);
  return `${a.toFixed(k)}–${b.toFixed(k)}`;
}

function dayText(day) {
  return String(Number(Number(day).toFixed(6)));
}

function fmtTick(v) {
  if (!isNum(v)) return "";
  const a = Math.abs(v);
  if (a === 0) return "0";
  if (a >= 1000 || a < 0.01) return v.toExponential(0).replace("e+", "e");
  return String(+v.toPrecision(3));
}

// Build the chart data from one finished result object. Every point and line
// value below comes straight from result fields the results already display:
//   EPA:    points = result.points (role observed); line = result.days / result.bands.q50
//   Field:  points = result.observations; line = result.display / result.bands.q50
//   Custom: points = result.observations; line = result.display / result.bands.q50
// The forecast day and 90% range come from result.qoi.quantiles.
export function chartModel(result, mode) {
  if (!result || typeof result !== "object") return null;
  const m = typeof mode === "string" && mode ? mode : String(result.mode || "");
  const epa = m === "epa";
  const q = result.qoi && result.qoi.quantiles;
  if (!q || !isNum(q.q05) || !isNum(q.q95)) return null;
  const unit = result.units === "mg/L" ? "mg/L" : "µg/L";
  const forecastDay = epa ? (isNum(result.qoi.day) ? result.qoi.day : (isNum(result.qoi.t_start) ? result.qoi.t_start : 27))
    : (isNum(result.qoi.t_start) ? result.qoi.t_start : (isNum(result.forecast_day) ? result.forecast_day : null));
  if (!isNum(forecastDay)) return null;

  const points = [];
  if (epa) {
    const rows = Array.isArray(result.points) ? result.points : [];
    for (const p of rows) {
      if (!p || p.role !== "observed" || !isNum(p.day) || !isNum(p.value)) continue;
      points.push({ x: p.day, y: p.value, nd: false });
    }
    // Match the evidence chart: show the day-27 target dot only when the result
    // actually carries the measured target (result.qoi.measured), never invented.
    if (isNum(result.qoi.measured)) {
      for (const p of rows) {
        if (p && p.role === "target" && isNum(p.day)) points.push({ x: p.day, y: result.qoi.measured, nd: false });
      }
    }
  } else {
    const obs = Array.isArray(result.observations) ? result.observations : [];
    for (const o of obs) {
      if (!o || o.sampled === false) continue;
      if (!isNum(o.t_start) || !isNum(o.tau)) continue;
      const nd = o.value == null;
      const y = nd ? o.dl : o.value;
      if (!isNum(y)) continue;
      points.push({ x: o.t_start + o.tau, y, nd });
    }
  }

  const xs = epa ? (Array.isArray(result.days) ? result.days : [])
    : (Array.isArray(result.display) ? result.display.map((d) => (d && isNum(d.t_start) && isNum(d.tau) ? d.t_start + d.tau : null)) : []);
  const q50 = result.bands && Array.isArray(result.bands.q50) ? result.bands.q50 : [];
  const line = [];
  for (let i = 0; i < Math.min(xs.length, q50.length); i++) {
    if (!isNum(xs[i]) || !isNum(q50[i])) continue;
    line.push({ x: xs[i], y: q50[i] });
  }
  if (!line.length) return null;

  const rangeText = fmtRange(q.q05, q.q95);
  const summary = `Forecast: day ${dayText(forecastDay)} · 90% range ${rangeText} ${unit} (simulated).`;
  return {
    mode: m,
    unit,
    timeUnit: "days",
    xLabel: "Time (days)",
    yLabel: `Benzene in water (${unit})`,
    forecastDay,
    q05: q.q05,
    q95: q.q95,
    rangeText,
    summary,
    label: RESULT_CHART_LABEL,
    points,
    line,
    lineDash: [...RESULT_CHART_LINE_DASH],
  };
}

function niceStep(span, count) {
  const raw = span / Math.max(1, count);
  if (!(raw > 0)) return 1;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const f = raw / mag;
  const nice = f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10;
  return nice * mag;
}

function linearTicks(min, max, count) {
  const span = max - min;
  const step = niceStep(span, count);
  const start = Math.ceil((min - step * 1e-9) / step) * step;
  const out = [];
  for (let v = start; v <= max + step * 1e-6 && out.length < 16; v += step) out.push(+v.toFixed(10));
  return out;
}

function logTicks(min, max) {
  const lo = Math.floor(Math.log10(min));
  const hi = Math.ceil(Math.log10(max));
  const all = [];
  for (let p = lo; p <= hi; p++) {
    for (const mul of [1, 2, 5]) {
      const v = mul * Math.pow(10, p);
      if (v >= min * 0.999 && v <= max * 1.001) all.push(+v.toPrecision(12));
    }
  }
  if (all.length < 2) {
    const out = [];
    for (let i = 0; i < 4; i++) {
      const lv = Math.log10(min) + (Math.log10(max) - Math.log10(min)) * i / 3;
      out.push(+Math.pow(10, lv).toPrecision(3));
    }
    return out;
  }
  if (all.length <= 5) return all;
  const keep = [];
  for (const v of all) {
    if (!keep.length || v / keep[keep.length - 1] > 1.8) keep.push(v);
  }
  if (keep.length && all[all.length - 1] / keep[keep.length - 1] > 1.15) keep.push(all[all.length - 1]);
  return keep.slice(0, 6);
}

// Draw the chart on a 2D canvas in dark ink with white background, so it reads
// in black-and-white print. The forecast line is dashed; measured dots are filled
// circles and non-detect dots are open circles, so meaning is not colour-only.
export function drawResultChart(ctx, model, width, height, opts = {}) {
  if (!ctx || !model) return null;
  const hc = !!(opts && opts.highContrast);
  const W = Math.max(220, Math.round(width || 420));
  const H = Math.max(160, Math.round(height || RESULT_CHART_HEIGHT));
  const m = { l: 56, r: 14, t: 12, b: 46 };
  const x0 = m.l, x1 = W - m.r, y0 = m.t, y1 = H - m.b;
  const pw = Math.max(1, x1 - x0), ph = Math.max(1, y1 - y0);
  const INK = hc ? "#000000" : "#1b1f1c", AXIS = hc ? "#000000" : "#2b302d", GRID = hc ? "#666666" : "#d8d5cd", PAPER = "#ffffff";
  const FONT = `${hc ? "bold " : ""}11px ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif`;
  const LABEL_FONT = `${hc ? "bold " : ""}11.5px ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif`;

  ctx.save();
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, W, H);

  const allX = model.line.map((p) => p.x).concat(model.points.map((p) => p.x), [model.forecastDay]).filter(isNum);
  let xMin = Math.min(...allX);
  let xMax = Math.max(...allX);
  if (xMin >= 0) xMin = 0;
  const xSpan = Math.max(1, xMax - xMin);
  xMax += xSpan * 0.05;
  const sx = (v) => x0 + ((v - xMin) / (xMax - xMin)) * pw;

  const ys = model.line.map((p) => p.y).concat(model.points.map((p) => p.y), [model.q05, model.q95]).filter(isNum);
  const yMinRaw = Math.min(...ys), yMaxRaw = Math.max(...ys);
  const useLog = ys.length > 0 && ys.every((v) => v > 0) && (yMinRaw === yMaxRaw || yMaxRaw / yMinRaw > 1.12);
  let yMin, yMax, sy, yTicks;
  if (useLog) {
    yMin = yMinRaw * 0.8;
    yMax = yMaxRaw * 1.25;
    if (yMax / yMin < 1.2) { yMin = yMinRaw * 0.7; yMax = yMaxRaw * 1.4; }
    sy = (v) => y1 - ((Math.log10(Math.max(v, yMin)) - Math.log10(yMin)) / (Math.log10(yMax) - Math.log10(yMin))) * ph;
    yTicks = logTicks(yMin, yMax);
  } else {
    const pad = Math.max(Math.abs(yMaxRaw) * 0.08, 0.01);
    yMin = yMinRaw >= 0 ? Math.max(0, yMinRaw - pad) : yMinRaw - pad;
    yMax = yMaxRaw + pad;
    if (yMax <= yMin) yMax = yMin + 1;
    sy = (v) => y1 - ((v - yMin) / (yMax - yMin)) * ph;
    yTicks = linearTicks(yMin, yMax, 4);
  }
  const clampY = (v) => Math.max(y0, Math.min(y1, sy(v)));
  const clampX = (v) => Math.max(x0, Math.min(x1, sx(v)));

  const xTicks = linearTicks(xMin, xMax, 6);

  // Grid lines (light gray, darker in high contrast), then dark axes.
  ctx.lineWidth = hc ? 1.5 : 1;
  ctx.strokeStyle = GRID;
  for (const tv of yTicks) {
    const y = clampY(tv);
    ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
  }
  ctx.lineWidth = hc ? 2 : 1;
  ctx.strokeStyle = AXIS;
  ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x0, y1); ctx.lineTo(x1, y1); ctx.stroke();
  ctx.fillStyle = INK;
  ctx.strokeStyle = INK;
  ctx.font = FONT;
  ctx.lineWidth = hc ? 2 : 1;

  for (const tv of yTicks) {
    const y = clampY(tv);
    ctx.beginPath(); ctx.moveTo(x0 - 4, y); ctx.lineTo(x0, y); ctx.stroke();
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    ctx.fillText(fmtTick(tv), x0 - 7, y);
  }
  for (const tv of xTicks) {
    const x = clampX(tv);
    ctx.beginPath(); ctx.moveTo(x, y1); ctx.lineTo(x, y1 + 4); ctx.stroke();
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillText(fmtTick(tv), x, y1 + 7);
  }

  // Plain-word axis labels with the case's own units.
  ctx.font = LABEL_FONT;
  ctx.fillStyle = INK;
  ctx.textAlign = "center";
  ctx.textBaseline = "bottom";
  ctx.fillText(model.xLabel, x0 + pw / 2, H - 5);
  ctx.save();
  ctx.translate(13, y0 + ph / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(model.yLabel, 0, 0);
  ctx.restore();

  // Forecast curve: dark dashed line (dash pattern means forecast without colour).
  ctx.strokeStyle = INK;
  ctx.lineWidth = hc ? 3 : 2;
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  if (typeof ctx.setLineDash === "function") ctx.setLineDash(model.lineDash || RESULT_CHART_LINE_DASH);
  ctx.beginPath();
  model.line.forEach((p, i) => {
    const x = clampX(p.x), y = clampY(p.y);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();
  if (typeof ctx.setLineDash === "function") ctx.setLineDash([]);

  // Measured results: dark filled dots; non-detects: open dots at the detection limit.
  for (const p of model.points) {
    const x = clampX(p.x), y = clampY(p.y);
    ctx.beginPath();
    ctx.arc(x, y, hc ? 5 : 4, 0, Math.PI * 2);
    if (p.nd) {
      ctx.fillStyle = PAPER;
      ctx.fill();
      ctx.strokeStyle = INK;
      ctx.lineWidth = hc ? 2.4 : 1.8;
      ctx.stroke();
    } else {
      ctx.fillStyle = INK;
      ctx.fill();
    }
  }
  ctx.restore();
  return { width: W, height: H, pointsDrawn: model.points.length, linePoints: model.line.length, lineDash: [...(model.lineDash || RESULT_CHART_LINE_DASH)] };
}

export function defaultChartShown(width) {
  const w = Number(width);
  if (!(w > 0)) return true;
  return w > RESULT_CHART_SMALL_MAX;
}

export function readResultChartPref(storage) {
  if (!storage || typeof storage.getItem !== "function") return null;
  let raw;
  try { raw = storage.getItem(RESULT_CHART_KEY); } catch { return null; }
  if (raw === RESULT_CHART_PREF_SHOWN) return RESULT_CHART_PREF_SHOWN;
  if (raw === RESULT_CHART_PREF_HIDDEN) return RESULT_CHART_PREF_HIDDEN;
  return null;
}

export function writeResultChartPref(storage, shown) {
  if (!storage || typeof storage.setItem !== "function") return false;
  try {
    storage.setItem(RESULT_CHART_KEY, shown ? RESULT_CHART_PREF_SHOWN : RESULT_CHART_PREF_HIDDEN);
    return true;
  } catch {
    return false;
  }
}

// HTML for the stable host under the result numbers. The toggle sits above the
// chart; when hidden the chart body (canvas, summary and key) is hidden but the
// block and the show button stay in place.
export function sectionHtml({ model, shown = true } = {}) {
  if (!model) return "";
  const toggle = shown ? RESULT_CHART_HIDE_TEXT : RESULT_CHART_SHOW_TEXT;
  const label = `${model.label} ${model.summary}`;
  return `<section class="result-chart" id="result-chart" aria-labelledby="result-chart-h" data-shown="${shown ? "true" : "false"}">` +
    `<div class="result-chart-head"><h3 id="result-chart-h">${esc(RESULT_CHART_TITLE)}</h3>` +
    `<button class="btn result-chart-toggle" id="result-chart-toggle" type="button" aria-controls="result-chart-body" aria-expanded="${shown ? "true" : "false"}">${esc(toggle)}</button></div>` +
    `<div class="result-chart-body" id="result-chart-body"${shown ? "" : " hidden"}>` +
    `<div class="result-chart-canvas-wrap" id="result-chart-canvas-wrap">` +
    `<canvas id="result-chart-canvas" role="img" aria-label="${esc(label)}" aria-describedby="result-chart-summary"></canvas></div>` +
    `<p class="result-chart-summary" id="result-chart-summary">${esc(model.summary)}</p>` +
    `<p class="result-chart-key" id="result-chart-key"><span>● measured result</span><span>○ non-detect (at detection limit)</span><span>– – – forecast curve (simulated)</span></p>` +
    `</div></section>`;
}

const chartIds = new WeakMap();
let chartSeq = 0;
function chartKey(result, mode) {
  if (!result || typeof result !== "object") return "";
  if (!chartIds.has(result)) chartIds.set(result, ++chartSeq);
  return `${chartIds.get(result)}|${mode || result.mode || ""}`;
}

// Inline controller: draw the chart for a finished result, announce once when
// drawn, remember HIDE CHART / SHOW CHART in local storage, hide on small pages
// by default, and clear when there is no finished case.
export function wireResultChart({ host, getSource, announce, storage, width, getWidth, highContrast } = {}) {
  if (!host || typeof host.addEventListener !== "function") return null;
  const win = typeof window !== "undefined" ? window : null;
  const store = storage !== undefined ? storage : (() => { try { return win ? win.localStorage : null; } catch { return null; } })();
  const currentWidth = () => {
    if (typeof getWidth === "function") return getWidth();
    if (typeof width === "number") return width;
    if (win && Number.isFinite(win.innerWidth)) return win.innerWidth;
    return 1280;
  };
  let currentKey = "";
  let currentModel = null;
  let currentShown = false;
  let currentSource = null;
  let lastAnnouncedKey = "";

  const pick = (sel) => (typeof host.querySelector === "function" ? host.querySelector(sel) : null);

  function setShownUi(shown) {
    const sec = pick("#result-chart");
    const body = pick("#result-chart-body");
    const btn = pick("#result-chart-toggle");
    if (sec && typeof sec.setAttribute === "function") sec.setAttribute("data-shown", shown ? "true" : "false");
    if (body) {
      body.hidden = !shown;
      if (typeof body.setAttribute === "function") {
        if (shown) body.removeAttribute("hidden"); else body.setAttribute("hidden", "");
      }
    }
    if (btn) {
      btn.textContent = shown ? RESULT_CHART_HIDE_TEXT : RESULT_CHART_SHOW_TEXT;
      if (typeof btn.setAttribute === "function") btn.setAttribute("aria-expanded", shown ? "true" : "false");
    }
  }

  function measureWidth() {
    const wrap = pick("#result-chart-canvas-wrap");
    let w = 0;
    if (wrap) w = wrap.clientWidth || (wrap.getBoundingClientRect ? wrap.getBoundingClientRect().width : 0);
    if (!w) w = host.clientWidth || (host.getBoundingClientRect ? host.getBoundingClientRect().width : 0);
    if (!w) w = 420;
    return Math.max(220, Math.floor(w));
  }

  function draw(kind) {
    if (!currentModel || !currentShown) return null;
    const cv = pick("#result-chart-canvas");
    if (!cv || typeof cv.getContext !== "function") return null;
    try {
      const w = measureWidth();
      const h = RESULT_CHART_HEIGHT;
      const dpr = Math.max(1, Math.min(3, (win && Number.isFinite(win.devicePixelRatio) ? win.devicePixelRatio : 1)));
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
      if (cv.style) { cv.style.width = w + "px"; cv.style.height = h + "px"; }
      const ctx = cv.getContext("2d");
      if (!ctx) return null;
      if (typeof ctx.setTransform === "function") ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const hc = typeof highContrast === "function" ? !!highContrast() : !!highContrast;
      const info = drawResultChart(ctx, currentModel, w, h, { highContrast: hc });
      const sec = pick("#result-chart");
      if (sec && typeof sec.setAttribute === "function") {
        sec.setAttribute("data-drawn", "true");
        sec.setAttribute("data-high-contrast", hc ? "true" : "false");
      }
      const quiet = currentSource && currentSource.quiet === true;
      if (typeof announce === "function" && currentKey) {
        if (kind === "user" || (kind === "initial" && !quiet && lastAnnouncedKey !== currentKey)) {
          lastAnnouncedKey = currentKey;
          announce(RESULT_CHART_ANNOUNCE);
        }
      }
      return info;
    } catch {
      return null;
    }
  }

  function clear() {
    currentKey = "";
    currentModel = null;
    currentShown = false;
    currentSource = null;
    lastAnnouncedKey = "";
    if (host.innerHTML) host.innerHTML = "";
  }

  function refresh() {
    const src = typeof getSource === "function" ? getSource() : null;
    if (!src || !src.result) { clear(); return null; }
    const mode = src.mode || src.result.mode || "";
    const model = chartModel(src.result, mode);
    if (!model) { clear(); return null; }
    const key = chartKey(src.result, mode);
    if (key === currentKey && currentModel) { currentSource = src; return currentModel; }
    currentKey = key;
    currentModel = model;
    currentSource = src;
    lastAnnouncedKey = "";
    const pref = readResultChartPref(store);
    const shown = pref === RESULT_CHART_PREF_SHOWN ? true : pref === RESULT_CHART_PREF_HIDDEN ? false : defaultChartShown(currentWidth());
    currentShown = shown;
    host.innerHTML = sectionHtml({ model, shown });
    if (shown) draw("initial");
    return model;
  }

  function toggle() {
    if (!currentModel) return false;
    currentShown = !currentShown;
    writeResultChartPref(store, currentShown);
    setShownUi(currentShown);
    if (currentShown) draw("user");
    return currentShown;
  }

  function resize() {
    if (!currentModel) return false;
    const pref = readResultChartPref(store);
    const next = pref === RESULT_CHART_PREF_SHOWN ? true : pref === RESULT_CHART_PREF_HIDDEN ? false : defaultChartShown(currentWidth());
    if (next !== currentShown) {
      currentShown = next;
      setShownUi(currentShown);
      if (currentShown) draw("none");
    } else if (currentShown) {
      draw("none");
    }
    return true;
  }

  host.addEventListener("click", (e) => {
    const target = e && e.target;
    const btn = target && typeof target.closest === "function" ? target.closest("#result-chart-toggle") : null;
    if (btn) toggle();
  });

  return {
    refresh,
    clear,
    toggle,
    resize,
    redraw: () => draw("none"),
    shown: () => currentShown,
    model: () => currentModel,
    html: () => String(host.innerHTML || ""),
  };
}
