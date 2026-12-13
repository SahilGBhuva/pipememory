// PIPEMEMORY landing page. Every figure here is computed live by the backend solver or read from
// executed result files; nothing is hardcoded for visual convenience.
import * as d3 from "d3";
import { contaminationColor, rampCSS } from "./colormap.js";

const $ = (s) => document.querySelector(s);
const fmt = (v, d = 3) => (v == null || !isFinite(v) ? "–" : Number(v).toLocaleString("en-US", { maximumSignificantDigits: d }));
async function getJSON(url, body) {
  const r = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

// ---------- chrome: sticky nav, reveal on scroll, hero photo fade ----------
const nav = $("#nav");
addEventListener("scroll", () => nav.classList.toggle("solid", scrollY > 30), { passive: true });
const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
document.querySelectorAll(".rv").forEach((el) => io.observe(el));
const img = $("#hero-img");
if (img.complete) img.classList.add("in"); else img.onload = () => img.classList.add("in");
$("#ramp").style.background = rampCSS();

// ---------- wall cross-section ----------
function ring(cv, fr, Cp, size, scaleMax, bore, Cw = 0) {
  const dpr = Math.min(2, devicePixelRatio || 1);
  cv.width = size * dpr; cv.height = size * dpr; cv.style.width = size + "px"; cv.style.height = size + "px";
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, size, size);
  const c = size / 2, k = (size / 2 - 2) / fr.outer_radius_cm;
  const tOf = (v) => (v > 0 ? Math.max(0, Math.min(1, (Math.log10(v / scaleMax) + 3) / 3)) : 0);
  for (let j = Cp.length - 1; j >= 0; j--) {
    const [r, gg, b] = contaminationColor(tOf(Cp[j]));
    g.beginPath(); g.arc(c, c, fr.r_faces[j + 1] * k, 0, Math.PI * 2); g.fillStyle = `rgb(${r * 255 | 0},${gg * 255 | 0},${b * 255 | 0})`; g.fill();
  }
  // the water in the bore, tinted by its concentration on the same (polymer-equivalent K*Cw) scale
  g.beginPath(); g.arc(c, c, fr.inner_radius_cm * k, 0, Math.PI * 2); g.fillStyle = bore; g.fill();
  if (Cw > 0) { const [r, gg, b] = contaminationColor(tOf(Cw * fr.K)); g.fillStyle = `rgba(${r * 255 | 0},${gg * 255 | 0},${b * 255 | 0},${0.12 + 0.3 * tOf(Cw * fr.K)})`; g.fill(); }
  g.lineWidth = 1; g.strokeStyle = "rgba(120,110,95,.45)";
  g.beginPath(); g.arc(c, c, fr.outer_radius_cm * k, 0, Math.PI * 2); g.stroke();
  g.beginPath(); g.arc(c, c, fr.inner_radius_cm * k, 0, Math.PI * 2); g.stroke();
}
// magnified radial strip: inner surface (left) to outer surface (right), true radial positions
function strip(cv, fr, Cp, w, h, scaleMax) {
  const dpr = Math.min(2, devicePixelRatio || 1);
  cv.width = w * dpr; cv.height = h * dpr; cv.style.width = w + "px"; cv.style.height = h + "px";
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const a = fr.inner_radius_cm, L = fr.outer_radius_cm - a;
  const tOf = (v) => (v > 0 ? Math.max(0, Math.min(1, (Math.log10(v / scaleMax) + 3) / 3)) : 0);
  for (let j = 0; j < Cp.length; j++) {
    const x0 = ((fr.r_faces[j] - a) / L) * w, x1 = ((fr.r_faces[j + 1] - a) / L) * w;
    const [r, gg, b] = contaminationColor(tOf(Cp[j]));
    g.fillStyle = `rgb(${r * 255 | 0},${gg * 255 | 0},${b * 255 | 0})`; g.fillRect(x0, 0, x1 - x0 + 0.6, h);
  }
}
// depth (mm) at which Cp falls to 10% of its inner-surface value
function depth10(fr, Cp) {
  const s = Cp[0]; if (!(s > 0)) return 0;
  const j = Cp.findIndex((v) => v < 0.1 * s);
  return ((j < 0 ? fr.outer_radius_cm : fr.r_centres[j]) - fr.inner_radius_cm) * 10;
}

// ---------- hero specimen + "watch the wall" figure (EPA Fig2a protocol, Table 1 parameters) ----------
async function epaFigure() {
  const meta = await getJSON("/api/meta");
  const cs = meta.epa_cases.find((c) => c.sheet === "Fig2a") || meta.epa_cases[0];
  const [fr, an] = await Promise.all([
    getJSON("/api/epa/frames", { sheet: cs.sheet, D_cm2_s: cs.D_cm2_s, K: cs.K, C_exp: cs.C0_mgL, T_exp_days: cs.soak_days }),
    getJSON("/api/epa/analyze", { sheet: cs.sheet, observed_days: [0, 1, 2, 3], budget: 3 }),
  ]);
  const scaleMax = cs.K * cs.C0_mgL;
  const off = fr.t_offset;
  const F = fr.frames.filter((f) => f.phase !== "start");
  const endSoak = F.filter((f) => f.t <= -off + 1e-9).at(-1);

  // hero specimen
  ring($("#hero-ring"), fr, endSoak.Cp, 128, scaleMax, "#212622");
  const day1 = fr.samples.find((s) => Math.abs(s.t + off - 1) < 1e-6);
  $("#hr-pipe").textContent = cs.label.split(" · ")[0];
  $("#hr-wall").parentElement.querySelector("dt").textContent = "Soak";
  $("#hr-wall").textContent = `${cs.soak_days} d · ${fmt(cs.C0_mgL)} mg/L`;
  $("#hr-depth").parentElement.querySelector("dt").textContent = "Depth reached";
  $("#hr-depth").textContent = `${depth10(fr, endSoak.Cp).toFixed(1)} mm of ${(cs.wall_cm * 10).toFixed(1)}`;
  $("#hr-cap").textContent = day1
    ? `After flushing, clean water left standing one day picks up ${fmt(day1.Cw)} mg/L from the wall (computed). The EPA measured ${fmt(an.points.find((p) => p.day === 1)?.value)} mg/L.`
    : "Computed with EPA Table 1 parameters and measured geometry.";

  // chart
  const svg = d3.select("#fig-chart");
  const W = () => svg.node().getBoundingClientRect().width, H = 320, m = { l: 54, r: 16, t: 12, b: 34 };
  const yMin = 0.3, yMax = 400;
  let x, y, head;
  function draw() {
    svg.selectAll("*").remove();
    const w = W();
    x = d3.scaleLinear().domain([off, d3.max(F, (f) => f.t) + off]).range([m.l, w - m.r]);
    y = d3.scaleLog().domain([yMin, yMax]).range([H - m.b, m.t]).clamp(true);
    svg.append("rect").attr("x", x(off)).attr("y", m.t).attr("width", x(0) - x(off)).attr("height", H - m.b - m.t).attr("fill", "rgba(184,73,42,.06)");
    svg.append("text").attr("x", x(off) + 10).attr("y", m.t + 18).attr("fill", "var(--ember)").style("font", "13px var(--sans)").text("contaminated soak");
    svg.append("text").attr("class", "fig-note").attr("x", x(0) + 10).attr("y", m.t + 18).attr("fill", "var(--ink-3)").style("font", "13px var(--sans)").text("emptied and refilled with clean water, again and again →");
    svg.append("g").attr("class", "gridl").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).tickValues([1, 10, 100]).tickSize(-(w - m.l - m.r)).tickFormat(""));
    svg.append("g").attr("class", "ax").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(8).tickFormat((d) => `day ${d}`));
    svg.append("g").attr("class", "ax").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).tickValues([1, 10, 100]).tickFormat((d) => d));
    svg.append("text").attr("transform", `translate(12,${(H - m.b + m.t) / 2}) rotate(-90)`).attr("text-anchor", "middle").attr("fill", "var(--ink-3)").style("font", "12px var(--mono)").text("benzene in water, mg/L");
    const line = d3.line().x((f) => x(f.t + off)).y((f) => y(Math.max(yMin, f.Cw)));
    svg.append("path").datum(F).attr("d", line).attr("fill", "none").attr("stroke", "var(--sim)").attr("stroke-width", 1.6);
    const pts = an.points.filter((p) => p.value != null);
    svg.selectAll("circle.m").data(pts).join("circle").attr("class", "m").attr("cx", (p) => x(p.day)).attr("cy", (p) => y(p.value)).attr("r", 4.2)
      .attr("fill", "var(--real)").attr("stroke", "var(--card)").attr("stroke-width", 1.5);
    const lg = svg.append("g").attr("transform", `translate(${w - m.r - 250},${m.t + 40})`);
    lg.append("line").attr("x2", 22).attr("y1", 6).attr("y2", 6).attr("stroke", "var(--sim)").attr("stroke-width", 1.6);
    lg.append("text").attr("x", 30).attr("y", 10).attr("fill", "var(--ink-2)").style("font", "13px var(--sans)").text("Simulated by our solver");
    lg.append("circle").attr("cx", 11).attr("cy", 30).attr("r", 4.2).attr("fill", "var(--real)");
    lg.append("text").attr("x", 30).attr("y", 34).attr("fill", "var(--ink-2)").style("font", "13px var(--sans)").text("Measured by EPA (real lab data)");
    head = svg.append("line").attr("y1", m.t).attr("y2", H - m.b).attr("stroke", "var(--ink)").attr("stroke-width", 1);
    show(cur);
  }
  let cur = 0, playing = false, last = 0;
  const T0 = F[0].t, T1 = F.at(-1).t;
  function show(u) {
    cur = u; const t = T0 + u * (T1 - T0);
    let f = F.find((q) => q.t >= t - 1e-9) || F.at(-1);
    ring($("#fig-ring"), fr, f.Cp, 240, scaleMax, "#F4F1EA", f.Cw);
    strip($("#fig-strip"), fr, f.Cp, 300, 46, scaleMax);
    $("#fig-depth").textContent = `${depth10(fr, f.Cp).toFixed(2)} mm`;
    const day = f.t + off;
    head?.attr("x1", x(day)).attr("x2", x(day));
    $("#fig-time").textContent = `day ${day >= 0 ? "" : "–"}${Math.abs(day).toFixed(1)}`;
    $("#fig-phase").textContent = f.phase === "expose_batch"
      ? "Soaking: benzene moves into the plastic."
      : "Clean water stands still. The wall gives benzene back.";
    $("#fig-t").value = Math.round(u * 1000);
  }
  const icon = $("#fig-icon");
  function setPlay(p) { playing = p; icon.setAttribute("d", p ? "M2 1h3v10H2zM7 1h3v10H7z" : "M2 1l9 5-9 5z"); if (p) { if (cur >= 0.999) cur = 0; last = performance.now(); requestAnimationFrame(tick); } }
  function tick(ts) { if (!playing) return; cur = Math.min(1, cur + (ts - last) / 14000); last = ts; show(cur); if (cur >= 1) setPlay(false); else requestAnimationFrame(tick); }
  $("#fig-play").onclick = () => setPlay(!playing);
  $("#fig-t").oninput = (e) => { setPlay(false); show(e.target.value / 1000); };
  addEventListener("resize", draw);
  draw();
  show(F.indexOf(endSoak) / (F.length - 1));
  // start playing the first time the figure scrolls into view
  const fio = new IntersectionObserver((es) => { if (es[0].isIntersecting && !matchMedia("(prefers-reduced-motion: reduce)").matches) { show(0); setPlay(true); fio.disconnect(); } }, { threshold: 0.5 });
  fio.observe($("#fig"));
}

// ---------- ambiguity twins (results/history_ambiguity.json + live wall state) ----------
async function twins() {
  const H = await getJSON("/api/results/history_ambiguity.json");
  const pair = H.A_default_pipe.pairs["57+3"];
  const hs = [["short", "A short, intense exposure"], ["long", "A long, mild exposure"]];
  const frs = await Promise.all(hs.map(([k]) => getJSON("/api/field/frames", { D_cm2_s: 2.35e-9, K: 26, C_exp: pair[k].C_exp, T_exp_days: pair[k].T_exp_days, tests: [{ t_start: 0, tau: 3 }, { t_start: 57, tau: 3 }], geometry: "HDPE A 3/4in" })));
  const atFlush = frs.map((fr) => fr.frames.filter((f) => f.t <= -fr.t_offset + 1e-9).at(-1));
  const sm = Math.max(...atFlush.map((f) => d3.max(f.Cp)));
  const box = $("#twins"); box.innerHTML = "";
  hs.forEach(([k, title], i) => {
    const h = pair[k], el = document.createElement("div"); el.className = "twin";
    el.innerHTML = `<canvas></canvas><div><span class="prov sim">Simulated</span><h3>${title}</h3><dl>
      <dt>Exposure</dt><dd>${fmt(h.C_exp)} µg/L · ${fmt(h.T_exp_days)} d</dd>
      <dt>Depth reached in the wall</dt><dd>${depth10(frs[i], atFlush[i].Cp).toFixed(1)} mm</dd>
      <div class="sep"></div>
      <dt>First 72-hour sample</dt><dd>${fmt(h.first, 4)} µg/L</dd>
      <dt>72-hour sample from day 57</dt><dd class="hi">${fmt(h.later)} µg/L</dd></dl></div>`;
    box.appendChild(el);
    ring(el.querySelector("canvas"), frs[i], atFlush[i].Cp, 180, sm, "#FBFAF6");
  });
  $("#verdict").innerHTML = `Identical today. On day 57 one pipe releases <b>${(pair.long.later / pair.short.later).toFixed(1)}×</b> more benzene than the other. Across all ten published EPA parameter sets the gap is ${d3.min(H.B_published_parameter_sets, (r) => r.ratio).toFixed(1)}–${d3.max(H.B_published_parameter_sets, (r) => r.ratio).toFixed(1)}×.`;
}

// ---------- evidence band ----------
const BASE = { conventional: "Back-to-back 72-hour stagnations (conventional)", weekly_72h: "One 72-hour test per week", uniform: "Evenly spaced tests", epa_durations: "EPA's listed 8 / 24 / 48 / 72-hour durations", late_72h: "72-hour tests packed late", best_fixed_hindsight: "Best fixed schedule, chosen with hindsight" };
async function evidence() {
  const [V, B] = await Promise.all([getJSON("/api/results/epa_validation.json"), getJSON("/api/benchmark/synthetic")]);
  const cv = V.code_verification, ho = V.holdout["cal_days_0-3_fit_D_and_C0scale"].per_curve;
  const rmsMax = d3.max(cv, (c) => c.rms_log), hoLo = d3.min(ho, (c) => c.holdout_rms_log), hoHi = d3.max(ho, (c) => c.holdout_rms_log);
  const T = B.analysis.tally.filter((r) => r.optimizer === "optimizer");
  const conv = T.find((r) => r.baseline === "conventional"), n = conv.WIN + conv.tie + conv.LOSS;
  const hb = T.find((r) => r.baseline === "best_fixed_hindsight");
  const hindTxt = hb ? `It does <b>not</b> consistently beat the strongest fixed schedule: against the best one chosen with hindsight it wins ${hb.WIN}, ties ${hb.tie} and loses ${hb.LOSS} of ${hb.WIN + hb.tie + hb.LOSS} settings.` : "";
  $("#ev").innerHTML = `
    <div><span class="prov code">Code verification</span><div class="v">${cv.length}<small> of ${cv.length} curves</small></div>
      <p>Our solver reproduces every published EPA model curve using the paper's parameters and measured pipe geometry, with no tuning.</p><div class="src">worst RMS log error ${rmsMax.toFixed(3)}</div></div>
    <div><span class="prov real">Real lab data, retrospective</span><div class="v">${hoLo.toFixed(2)}–${hoHi.toFixed(2)}<small> log RMS</small></div>
      <p>Calibrated on the first four days of each EPA experiment, the model predicts the ${d3.min(ho, (c) => c.holdout_n)}–${d3.max(ho, (c) => c.holdout_n)} held-out measurements that follow in each. Lab data, not a field validation.</p><div class="src">leak-free split: D and C₀ refitted on days 0–3 only (pooled 0.163; a variant reusing the paper's all-days C₀ scores lower and is not used) · ${ho.length} EPA experiments · Haupert et al. 2023 data</div></div>
    <div><span class="prov sim">Simulated benchmark</span><div class="v">${conv.WIN}<small> of ${n} settings</small></div>
      <p>The optimizer's plan beats back-to-back 72-hour stagnations with the same budget and candidates, by paired bootstrap at 95%. ${hindTxt}</p><div class="src">300 simulated pipes, each scored under 2 decision windows · results/benchmark_v2_analysis.json</div></div>`;
  $("#tally").innerHTML = `<h3>Against every schedule we tested, including where it loses</h3>
    <p>The bottom row is the honest test: the optimizer does not consistently outperform the best fixed schedule. Each row counts benchmark settings (budget × decision window × model regime) where the planned optimizer was better, tied, or worse than the alternative at the same budget. 300 simulated pipes (100 per regime), each scored under 2 decision windows; paired bootstrap at 95%.</p>
    ${T.map((r) => { const t = r.WIN + r.tie + r.LOSS; return `<div class="trow"><div class="nm">${BASE[r.baseline] || r.baseline}</div>
      <div class="bar"><i class="w" style="width:${(100 * r.WIN) / t}%"></i><i class="t" style="width:${(100 * r.tie) / t}%"></i><i class="l" style="width:${(100 * r.LOSS) / t}%"></i></div>
      <div class="ct">${r.WIN} · ${r.tie} · ${r.LOSS}</div></div>`; }).join("")}
    <div class="tkey"><span><i style="background:#7FB592"></i>optimizer better</span><span><i style="background:#4A514C"></i>no significant difference</span><span><i style="background:#C9774F"></i>optimizer worse</span></div>`;
  const hind = T.find((r) => r.baseline === "best_fixed_hindsight");
  if (hind) $("#faq-lose").textContent = `The optimizer picks a competitive schedule without knowing in advance which fixed schedule is best, but it does not beat the best fixed schedule. In our benchmark, the fixed schedule chosen with hindsight beats it in ${hind.LOSS} of ${hind.WIN + hind.tie + hind.LOSS} settings and ties in ${hind.tie}. When the real pipe differs from the model, 90% intervals cover the truth far less often than they should, for every strategy. Both are reported in full in the repository.`;
}

for (const [fn, el] of [[epaFigure, "#fig-phase"], [twins, "#twins"], [evidence, "#ev"]]) {
  fn().catch((e) => { console.error(e); const t = $(el); if (t) t.textContent = "Could not reach the solver: " + e.message; });
}
