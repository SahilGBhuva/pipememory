"""Result chart: local canvas picture under the result numbers, same numbers, toggle, no unfinished chart."""
from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
CHART_JS = ROOT / "web" / "js" / "result_chart.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]


def test_result_chart_draws_result_numbers_toggle_remembers_and_clears_unfinished():
    body = dict(
        observations=copy.deepcopy(ROWS), budget=0, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=63, forecast_stagnation_hours=96, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=True, large_ensemble=False,
        flow_uncertain=False, flow_ramp=False, defer_wall_check=False,
        defer_sensitivity=False, slow_path=False,
    )
    resp = client.post("/api/custom/analyze", json=body)
    assert resp.status_code == 200, resp.text
    custom = resp.json()
    q = custom["qoi"]["quantiles"]
    range_text = S._plain_range(q["q05"], q["q95"])
    epa = S.epa_analyze("Fig2a", budget=3)
    field = S.field_analyze(
        [dict(t_start=0, tau=3, value=13.2, dl=0.5, sampled=True, source="simulated")],
        budget=0, forecast_day=57,
    )
    payload = {"custom": custom, "range": range_text, "epa": epa, "field": field}

    script = r"""
import fs from "node:fs";
const m = await import("./web/js/result_chart.js");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const same = (a, b, msg) => check(a === b, msg + ": " + a + " != " + b);
const near = (a, b, msg) => check(Math.abs(a - b) < 1e-9, msg + ": " + a + " != " + b);

// ---- one finished custom case: model reads the same numbers the results show ----
const cm = m.chartModel(data.custom, "custom");
check(!!cm, "custom chart model");
same(cm.xLabel, "Time (days)", "time axis label in days");
same(cm.timeUnit, "days", "time unit");
check(cm.yLabel.includes("µg/L") && cm.yLabel.includes("Benzene in water"), "value axis label and unit: " + cm.yLabel);
same(cm.unit, "µg/L", "value unit");
same(cm.forecastDay, data.custom.qoi.t_start, "forecast day from qoi.t_start");
same(cm.forecastDay, 63, "forecast day is 63");
same(cm.q05, data.custom.qoi.quantiles.q05, "q05 from result");
same(cm.q95, data.custom.qoi.quantiles.q95, "q95 from result");
same(cm.rangeText, data.range, "range text same as results format");
check(cm.summary.includes("day 63") && cm.summary.includes(data.range) && cm.summary.includes("µg/L"), "summary names day and range: " + cm.summary);
check(cm.label.includes("dots") && cm.label.includes("forecast curve") && cm.label.includes("dashed line"), "short chart label: " + cm.label);

const obs = data.custom.observations.filter((o) => o.sampled !== false);
same(cm.points.length, obs.length, "only sampled observations become points");
same(cm.points.length, 3, "three sampled points in the example");
obs.forEach((o, i) => {
  const p = cm.points[i];
  near(p.x, o.t_start + o.tau, "point x from observation day");
  same(p.y, o.value, "point y from observation value");
  same(p.nd, false, "measured point is filled");
});
const displayX = data.custom.display.map((d) => d.t_start + d.tau);
const q50 = data.custom.bands.q50;
same(cm.line.length, q50.length, "line has every result band point");
same(displayX.length, q50.length, "display and q50 lengths match");
cm.line.forEach((p, i) => {
  near(p.x, displayX[i], "line x from result display");
  same(p.y, q50[i], "line y from result bands.q50");
});
same(cm.line.at(-1).y, data.custom.qoi.quantiles.q50, "last curve point is the result median");

// A measured non-detect at the detection limit is an open dot, never a made-up value.
const withNd = structuredClone(data.custom);
withNd.observations.push({ t_start: 1, tau: 2, value: null, dl: 0.5, sampled: true, source: "user" });
const ndModel = m.chartModel(withNd, "custom");
const ndPoint = ndModel.points.find((p) => p.x === 3 && p.y === 0.5);
check(!!ndPoint && ndPoint.nd === true, "non-detect point is open at its detection limit");

// EPA and Field results also read directly from their result arrays and own units.
const em = m.chartModel(data.epa, "epa");
check(!!em, "epa chart model");
same(em.xLabel, "Time (days)", "epa time label");
check(em.yLabel.includes("mg/L") && !em.yLabel.includes("µg/L"), "epa value unit: " + em.yLabel);
same(em.forecastDay, data.epa.qoi.day, "epa forecast day");
same(em.forecastDay, 27, "epa forecast day is 27");
check(em.summary.includes("day 27") && em.summary.includes(data.epa.units), "epa summary: " + em.summary);
const epaObs = data.epa.points.filter((p) => p.role === "observed" && Number.isFinite(p.day) && Number.isFinite(p.value));
for (const p of epaObs) check(em.points.some((mp) => mp.x === p.day && mp.y === p.value), "epa observed point matches result.points");
for (const p of em.points) {
  const observed = epaObs.some((op) => op.day === p.x && op.value === p.y);
  check(observed || p.y === data.epa.qoi.measured, "epa point comes from observed points or result target: " + JSON.stringify(p));
}
same(em.line.length, data.epa.bands.q50.length, "epa line length");
em.line.forEach((p, i) => { same(p.x, data.epa.days[i], "epa line x"); same(p.y, data.epa.bands.q50[i], "epa line y"); });

const fm = m.chartModel(data.field, "field");
check(!!fm, "field chart model");
check(fm.yLabel.includes("µg/L"), "field value unit");
same(fm.forecastDay, data.field.qoi.t_start, "field forecast day");
const fobs = data.field.observations.filter((o) => o.sampled !== false);
same(fm.points.length, fobs.length, "field sampled points");
fobs.forEach((o, i) => { near(fm.points[i].x, o.t_start + o.tau, "field point x"); same(fm.points[i].y, o.value, "field point y"); });
same(fm.line.length, data.field.bands.q50.length, "field line length");
fm.line.forEach((p, i) => { near(p.x, data.field.display[i].t_start + data.field.display[i].tau, "field line x"); same(p.y, data.field.bands.q50[i], "field line y"); });

// ---- fake canvas context and host DOM for drawing and toggle checks ----
class Ctx {
  constructor() {
    this.arcs = []; this.dashes = []; this.texts = []; this.styles = new Set();
    this.fillStyle = ""; this.strokeStyle = ""; this.lineWidth = 1; this.font = "";
    this.textAlign = "left"; this.textBaseline = "alphabetic"; this.lineJoin = ""; this.lineCap = "";
    this._lastArc = null; this.fills = []; this.strokes = 0;
  }
  save() {} restore() {} setTransform() {} translate() {} rotate() {} beginPath() { this._lastArc = null; }
  fillRect() {} moveTo() {} lineTo() {}
  arc(x, y, r) { this._lastArc = { x, y, r }; this.arcs.push({ x, y, r }); }
  fill() { this.fills.push({ style: this.fillStyle, arc: this._lastArc }); if (this.fillStyle) this.styles.add(this.fillStyle); }
  stroke() { this.strokes++; if (this.strokeStyle) this.styles.add(this.strokeStyle); }
  fillText(text) { this.texts.push(String(text)); if (this.fillStyle) this.styles.add(this.fillStyle); }
  setLineDash(d) { this.dashes.push([...d]); }
}
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const makeEl = (id) => ({
  id, attrs: {}, hidden: false, textContent: "", clientWidth: 0, style: {},
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === "hidden") this.hidden = true; },
  removeAttribute(k) { delete this.attrs[k]; if (k === "hidden") this.hidden = false; },
  closest(sel) { return sel === "#result-chart-toggle" && this.id === "result-chart-toggle" ? this : null; },
});
function makeHost() {
  let html = "";
  const listeners = {};
  const els = {};
  const host = {
    get innerHTML() { return html; },
    set innerHTML(v) {
      html = String(v);
      for (const k of Object.keys(els)) delete els[k];
      if (!html) return;
      const sec = makeEl("result-chart");
      const sm = html.match(/id="result-chart"[^>]*data-shown="([^"]+)"/);
      sec.setAttribute("data-shown", sm ? sm[1] : "false");
      const body = makeEl("result-chart-body");
      const bm = html.match(/<div[^>]*id="result-chart-body"[^>]*>/);
      if (bm && /\bhidden\b/.test(bm[0])) { body.hidden = true; body.setAttribute("hidden", ""); }
      const btn = makeEl("result-chart-toggle");
      const tm = html.match(/id="result-chart-toggle"[^>]*>([^<]*)</);
      btn.textContent = tm ? tm[1] : "";
      const em = html.match(/id="result-chart-toggle"[^>]*aria-expanded="([^"]+)"/);
      if (em) btn.setAttribute("aria-expanded", em[1]);
      const wrap = makeEl("result-chart-canvas-wrap");
      wrap.clientWidth = 400;
      const cv = makeEl("result-chart-canvas");
      cv.getContext = () => host.ctx;
      host.ctx = new Ctx();
      els["#result-chart"] = sec;
      els["#result-chart-body"] = body;
      els["#result-chart-toggle"] = btn;
      els["#result-chart-canvas-wrap"] = wrap;
      els["#result-chart-canvas"] = cv;
    },
    querySelector(sel) { return els[sel] || null; },
    addEventListener(t, fn) { (listeners[t] ||= []).push(fn); },
    fire(t, e) { for (const fn of listeners[t] || []) fn(e); },
  };
  return host;
}

const storage = new MemoryStorage();
const host = makeHost();
const lines = [];
const source = { result: data.custom, mode: "custom" };
const ctrl = m.wireResultChart({ host, getSource: () => source, announce: (t) => lines.push(t), storage, width: 1280 });
check(!!ctrl, "controller wiring");
const model = ctrl.refresh();
check(!!model, "chart model returned");
check(host.innerHTML.includes('<section class="result-chart" id="result-chart"'), "chart block exists");
check(host.innerHTML.includes('<h3 id="result-chart-h">Result chart</h3>'), "Result chart heading");
check(host.innerHTML.includes(">HIDE CHART</button>"), "toggle starts as HIDE CHART at desktop width");
check(host.innerHTML.includes('id="result-chart-toggle" type="button"') && host.innerHTML.includes('aria-controls="result-chart-body"'), "toggle is a normal accessible button");
check(host.innerHTML.includes('role="img"'), "canvas has image role");
const labelMatch = host.innerHTML.match(/<canvas[^>]*aria-label="([^"]+)"/);
check(!!labelMatch && /Result chart:/.test(labelMatch[1]) && /dots/.test(labelMatch[1]) && /forecast curve/.test(labelMatch[1]) && /dashed line/.test(labelMatch[1]), "short canvas label: " + (labelMatch && labelMatch[1]));
check(host.innerHTML.includes("Forecast: day 63 · 90% range " + data.range + " µg/L (simulated)."), "short summary line under chart");
check(host.innerHTML.includes("● measured result") && host.innerHTML.includes("○ non-detect") && host.innerHTML.includes("– – – forecast curve"), "shape key explains dots and dashed line without colour");
const bodyEl = host.querySelector("#result-chart-body");
check(!bodyEl.hidden && host.querySelector("#result-chart-toggle").textContent === "HIDE CHART", "chart body shown at 1280");
same(lines.length, 1, "one announcement when the chart is first drawn");
same(lines[0], m.RESULT_CHART_ANNOUNCE, "announcement text");
same(host.ctx.arcs.length, cm.points.length, "one dot arc per result point");
check(host.ctx.dashes.some((d) => d.length === 2 && d[0] === 7 && d[1] === 4), "forecast line drawn with a dash pattern");
check(host.ctx.dashes.at(-1).length === 0, "dash pattern reset after the forecast line");
check(host.ctx.texts.includes("Time (days)"), "time axis label drawn on canvas");
check(host.ctx.texts.includes("Benzene in water (µg/L)"), "value axis label drawn on canvas");
check(host.ctx.texts.some((t) => t === "0" || t === "20" || t === "60"), "time tick labels drawn on canvas");
for (const style of host.ctx.styles) {
  check(["#ffffff", "#1b1f1c", "#2b302d", "#d8d5cd"].includes(style), "print-safe neutral ink style: " + style);
}
check(host.ctx.fills.some((f) => f.arc && f.style === "#1b1f1c"), "measured points are dark filled dots");
same(storage.getItem(m.RESULT_CHART_KEY), null, "no stored choice until the user toggles");

// Same result refreshed again does not redraw or announce a second time.
ctrl.refresh();
same(lines.length, 1, "same result refresh does not announce again");
same(host.ctx.arcs.length, cm.points.length, "same result refresh does not redraw");

// Toggle hides the chart, remembers the choice, and starts hidden after reload.
const toggleBtn = host.querySelector("#result-chart-toggle");
host.fire("click", { target: toggleBtn });
same(storage.getItem(m.RESULT_CHART_KEY), "hidden", "HIDE CHART stored");
same(toggleBtn.textContent, "SHOW CHART", "button text after hiding");
same(bodyEl.hidden, true, "chart body hidden after hiding");
same(host.querySelector("#result-chart").attrs["data-shown"], "false", "section data-shown false");
same(lines.length, 1, "hiding does not announce");

const host2 = makeHost();
const lines2 = [];
const ctrl2 = m.wireResultChart({ host: host2, getSource: () => source, announce: (t) => lines2.push(t), storage, width: 1280 });
ctrl2.refresh();
check(host2.innerHTML.includes("Result chart"), "remembered-hidden chart block still exists");
check(host2.querySelector("#result-chart-toggle").textContent === "SHOW CHART", "remembered hidden button text");
check(host2.querySelector("#result-chart-body").hidden === true, "remembered hidden body");
same(host2.ctx.arcs.length, 0, "remembered hidden chart does not draw");
same(lines2.length, 0, "remembered hidden chart does not announce");

// SHOW CHART draws, announces once and remembers shown across reload.
host2.fire("click", { target: host2.querySelector("#result-chart-toggle") });
same(storage.getItem(m.RESULT_CHART_KEY), "shown", "SHOW CHART stored");
same(host2.querySelector("#result-chart-toggle").textContent, "HIDE CHART", "button text after showing");
same(host2.querySelector("#result-chart-body").hidden, false, "chart body shown after showing");
same(host2.ctx.arcs.length, cm.points.length, "shown chart draws dots from result");
same(lines2.length, 1, "showing announces once");
same(lines2[0], m.RESULT_CHART_ANNOUNCE, "show announcement text");

const host3 = makeHost();
const lines3 = [];
const ctrl3 = m.wireResultChart({ host: host3, getSource: () => source, announce: (t) => lines3.push(t), storage, width: 1280 });
ctrl3.refresh();
same(host3.querySelector("#result-chart-toggle").textContent, "HIDE CHART", "remembered shown after reload");
same(host3.querySelector("#result-chart-body").hidden, false, "remembered shown body after reload");
same(host3.ctx.arcs.length, cm.points.length, "remembered shown chart draws after reload");
same(lines3.length, 1, "remembered shown chart announces once after reload");

// Small page default: hidden at 390, visible at 1280; explicit show is remembered at 390.
same(m.defaultChartShown(390), false, "390 default hidden");
same(m.defaultChartShown(1280), true, "1280 default visible");
same(m.defaultChartShown(760), false, "760 default hidden");
const smallStore = new MemoryStorage();
const hostSmall = makeHost();
const linesSmall = [];
const small = m.wireResultChart({ host: hostSmall, getSource: () => source, announce: (t) => linesSmall.push(t), storage: smallStore, width: 390 });
small.refresh();
check(hostSmall.innerHTML.includes("Result chart"), "small page chart block exists");
same(hostSmall.querySelector("#result-chart-toggle").textContent, "SHOW CHART", "small page default shows button");
same(hostSmall.querySelector("#result-chart-body").hidden, true, "small page default hides body");
same(hostSmall.ctx.arcs.length, 0, "small page default does not draw");
same(linesSmall.length, 0, "small page default does not announce");
hostSmall.fire("click", { target: hostSmall.querySelector("#result-chart-toggle") });
same(smallStore.getItem(m.RESULT_CHART_KEY), "shown", "small page show choice stored");
same(hostSmall.ctx.arcs.length, cm.points.length, "small page show draws chart");
same(linesSmall.length, 1, "small page show announces once");
const hostSmall2 = makeHost();
const small2 = m.wireResultChart({ host: hostSmall2, getSource: () => source, announce: () => {}, storage: smallStore, width: 390 });
small2.refresh();
same(hostSmall2.querySelector("#result-chart-body").hidden, false, "small page remembered show after reload");
same(hostSmall2.ctx.arcs.length, cm.points.length, "small page remembered show draws after reload");

// A last-run restore source is quiet on the first draw; the user's SHOW CHART still announces once.
const hostQuiet = makeHost();
const linesQuiet = [];
const quietCtrl = m.wireResultChart({ host: hostQuiet, getSource: () => ({ result: data.custom, mode: "custom", quiet: true }), announce: (t) => linesQuiet.push(t), storage: new MemoryStorage(), width: 1280 });
quietCtrl.refresh();
same(hostQuiet.ctx.arcs.length, cm.points.length, "restored quiet chart is still drawn");
same(linesQuiet.length, 0, "restored quiet chart does not announce");
hostQuiet.fire("click", { target: hostQuiet.querySelector("#result-chart-toggle") });
hostQuiet.fire("click", { target: hostQuiet.querySelector("#result-chart-toggle") });
same(linesQuiet.length, 1, "user SHOW CHART after a quiet restore announces once");

// Damaged or blocked storage is ignored silently; default still applies.
for (const bad of ["maybe", "true", "false", "1", "0", "{}", ""]) {
  const st = new MemoryStorage(); st.setItem(m.RESULT_CHART_KEY, bad);
  same(m.readResultChartPref(st), null, "damaged pref reads null: " + bad);
}
const badStore = new MemoryStorage(); badStore.setItem(m.RESULT_CHART_KEY, "maybe");
const hostBad = makeHost();
const badCtrl = m.wireResultChart({ host: hostBad, getSource: () => source, announce: () => {}, storage: badStore, width: 1280 });
badCtrl.refresh();
same(hostBad.querySelector("#result-chart-toggle").textContent, "HIDE CHART", "damaged pref falls back to desktop default");
check(badStore.getItem(m.RESULT_CHART_KEY) === "maybe", "damaged pref is not rewritten without user action");
const throwing = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } };
same(m.readResultChartPref(throwing), null, "blocked read is silent");
same(m.writeResultChartPref(throwing, false), false, "blocked write is silent");
const hostBlocked = makeHost();
let blockedErr = null;
try {
  const bc = m.wireResultChart({ host: hostBlocked, getSource: () => source, announce: () => {}, storage: throwing, width: 1280 });
  bc.refresh();
  hostBlocked.fire("click", { target: hostBlocked.querySelector("#result-chart-toggle") });
  same(hostBlocked.querySelector("#result-chart-toggle").textContent, "SHOW CHART", "toggle still works with blocked storage");
} catch (e) { blockedErr = e; }
check(!blockedErr, "blocked storage must not throw: " + (blockedErr && blockedErr.message));

// Resize without a stored choice follows the page size; a stored choice stays fixed.
const resizeStore = new MemoryStorage();
let viewport = 1280;
const hostResize = makeHost();
const resizeCtrl = m.wireResultChart({ host: hostResize, getSource: () => source, announce: () => {}, storage: resizeStore, getWidth: () => viewport });
resizeCtrl.refresh();
same(hostResize.querySelector("#result-chart-body").hidden, false, "resize start visible at 1280");
viewport = 390;
resizeCtrl.resize();
same(hostResize.querySelector("#result-chart-body").hidden, true, "no stored choice hides on resize to 390");
same(hostResize.querySelector("#result-chart-toggle").textContent, "SHOW CHART", "resize toggle text hidden");
viewport = 1280;
resizeCtrl.resize();
same(hostResize.querySelector("#result-chart-body").hidden, false, "no stored choice shows on resize back to 1280");
hostResize.fire("click", { target: hostResize.querySelector("#result-chart-toggle") }); // user chooses hidden at 1280
same(resizeStore.getItem(m.RESULT_CHART_KEY), "hidden", "user hidden choice stored");
resizeCtrl.resize();
same(hostResize.querySelector("#result-chart-body").hidden, true, "stored hidden choice stays hidden on resize");

// No finished case: chart is cleared / absent, and no chart is drawn for an empty result.
const clearHost = makeHost();
const clearLines = [];
let clearSource = { result: data.custom, mode: "custom" };
const clearCtrl = m.wireResultChart({ host: clearHost, getSource: () => clearSource, announce: (t) => clearLines.push(t), storage: new MemoryStorage(), width: 1280 });
clearCtrl.refresh();
same(clearLines.length, 1, "chart announced for finished case");
clearSource = null;
clearCtrl.refresh();
same(clearHost.innerHTML, "", "chart absent when no case finished");
check(clearHost.querySelector("#result-chart") === null, "no chart block on unfinished case");
same(clearLines.length, 1, "clearing does not announce");
clearSource = { result: {}, mode: "custom" };
clearCtrl.refresh();
same(clearHost.innerHTML, "", "chart absent for incomplete result object");
clearSource = { result: { ...data.custom, bands: {} }, mode: "custom" };
clearCtrl.refresh();
same(clearHost.innerHTML, "", "chart absent when result has no curve numbers");
console.log("result chart checks passed");
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT,
        input=json.dumps(payload), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "result chart checks passed" in proc.stdout

    # Print report does not include the chart.
    page = RPT.print_report_html(custom, generated="2026-12-22", build="abc1234", version=S.APP_VERSION)
    assert "Result chart" not in page and "result-chart" not in page
    api_page = client.post("/api/report", json={"state": custom})
    assert api_page.status_code == 200
    assert "Result chart" not in api_page.text and "result-chart" not in api_page.text


def test_result_chart_ui_wiring_is_local_accessible_print_hidden_and_quiet_on_restore():
    mod = CHART_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    html = HTML.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    # Local module only: no import, no request, no new dependency, canvas in the page.
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in result_chart.js"
    assert "fetch(" not in mod and "XMLHttpRequest" not in mod and "new Image" not in mod
    assert "getContext(\"2d\")" in mod
    assert 'RESULT_CHART_KEY = "pm-result-chart"' in mod
    assert 'RESULT_CHART_TITLE = "Result chart"' in mod
    assert 'RESULT_CHART_HIDE_TEXT = "HIDE CHART"' in mod and 'RESULT_CHART_SHOW_TEXT = "SHOW CHART"' in mod
    assert 'RESULT_CHART_ANNOUNCE = "Result chart drawn."' in mod
    assert "setLineDash" in mod and "RESULT_CHART_LINE_DASH = [7, 4]" in mod
    assert 'role="img"' in mod and "aria-label=" in mod
    assert 'type="button"' in mod and "aria-expanded=" in mod and "aria-controls=" in mod
    assert 'RESULT_CHART_SMALL_MAX = 760' in mod

    # App wiring: under #glance, reads the same result the numbers read, quiet on restore.
    assert 'from "./result_chart.js"' in js and "wireResultChart({" in js
    assert 'host: $(\"#result-chart-host\")' in js
    assert "function resultChartSource()" in js
    src_start = js.index("function resultChartSource()")
    src_block = js[src_start:js.index("// Save the finished run", src_start)]
    assert "const r = R();" in src_block and "if (!r) return null;" in src_block
    assert 'if (S.mode === "custom" && (S.custom.stale || S.custom.err)) return null;' in src_block
    assert "quiet: RESTORED_RESULTS.has(r)" in src_block
    assert "resultChart?.refresh()" in js and js.count("resultChart?.refresh()") >= 4
    assert "resultChart?.resize?.()" in js
    assert "resultChart = wireResultChart({" in js and "storage: resultChartStorage()" in js
    assert "function resultChartStorage()" in js
    # Chart clears on the Custom run error path too (a case that did not finish).
    err_start = js.index("C.err = e.message; renderCh2();")
    err_block = js[err_start:js.index("return false;", err_start)]
    assert "resultChart?.refresh()" in err_block

    # HTML: host sits directly under the result numbers; print report is separate.
    assert html.index('<div class="glance" id="glance" tabindex="-1"></div>') < html.index('<div id="result-chart-host"></div>')
    assert html.index('<div id="result-chart-host"></div>') < html.index('<p>A sample taken right after flushing')

    # CSS: hidden body, no colour-only styling, hidden in print and cinema.
    assert ".result-chart-body[hidden] { display: none; }" in css
    print_css = css[css.index("@media print"):]
    assert "#result-chart-host { display: none !important; }" in print_css
    assert "body.cinema #result-chart-host { display: none; }" in css
    assert ".result-chart" in css and "#result-chart-canvas" in css
    assert ".result-chart-toggle" in css

    # Changelog: newest What is new entry carries this increment and says features stay unchanged.
    cl = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    first_bullet = next(line for line in cl.splitlines() if line.startswith("- ") and "sorting and filters" in line)
    assert "What is new" in first_bullet and "Result chart" in first_bullet
    assert "no outside request" in first_bullet.lower()
    assert "unchanged" in first_bullet.lower()
