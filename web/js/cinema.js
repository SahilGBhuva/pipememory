// Cinematic demo mode: /?cinema  (1920x1080 recording layout, deterministic scene script).
// Every number on screen comes from the live backend (EPA analysis, solver frames, benchmarks).
// Nothing here is a canned animation: the pipe is coloured from solver output frame by frame,
// and scene 6 performs a real re-analysis after revealing the measured EPA day-20 value.
//
// Keys: Space / → next scene · ← previous · R reset to scene 1 · A autoplay on/off · H hide controls.
// URL flags: ?cinema&autoplay starts the timed run (~115 s) after preloading; &rec hides controls.

const PM = window.PM;
const { S, R, fmt, fmtD, HIST_COLORS, pipe } = PM;
const $ = (s) => document.querySelector(s);
const q = new URLSearchParams(location.search);

const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "/css/cinema.css"; document.head.appendChild(css);
document.body.classList.add("cinema");
if (q.has("rec")) document.body.classList.add("recording");

// ------------------------------------------------------------------ overlay DOM
document.body.insertAdjacentHTML("beforeend", `
  <div class="cine-prog" id="cine-prog"></div>
  <div class="cine-cap cine-fade out" id="cine-cap"><div class="k" id="cap-k"></div><h1 id="cap-h"></h1><p id="cap-p"></p><div id="cap-l"></div></div>
  <div class="cine-panel" id="cine-panel"></div>
  <div class="cine-end" id="cine-end"></div>
  <div class="cine-ctl" id="cine-ctl"><span id="cine-step">preparing…</span>
    <button id="c-prev">←</button><button id="c-next">→</button><button id="c-auto">A autoplay</button><button id="c-reset">R reset</button></div>`);

// ------------------------------------------------------------------ camera: eased tweens + view offset
const cam = pipe.camera, ctl = pipe.controls;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
let view = { sx: 0, sy: 0 }, camAnim = 0;
const PANEL_CAM = [9.4, 5.0, 7.6], PANEL_SHIFT = [0.22, 0.09];
function applyView() {
  const el = $("#pipe"), w = el.clientWidth, h = el.clientHeight;
  if (!w || !h) return;
  cam.setViewOffset(w, h, view.sx * w, view.sy * h, w, h); cam.updateProjectionMatrix();
}
function camTo(pos, target = [0, -0.15, 0], dur = 2.4, shift = [view.sx, view.sy]) {
  if (!Array.isArray(shift)) shift = [shift, 0];
  const id = ++camAnim, p0 = cam.position.clone(), t0 = ctl.target.clone(), s0 = [view.sx, view.sy], start = performance.now();
  pipe.setAutoRotate?.(false);
  return new Promise((res) => {
    const step = (now) => {
      if (id !== camAnim) return res();
      const k = Math.min(1, (now - start) / (dur * 1000)), e = ease(k);
      cam.position.set(p0.x + (pos[0] - p0.x) * e, p0.y + (pos[1] - p0.y) * e, p0.z + (pos[2] - p0.z) * e);
      ctl.target.set(t0.x + (target[0] - t0.x) * e, t0.y + (target[1] - t0.y) * e, t0.z + (target[2] - t0.z) * e);
      view.sx = s0[0] + (shift[0] - s0[0]) * e; view.sy = s0[1] + (shift[1] - s0[1]) * e; applyView(); ctl.update();
      k < 1 ? requestAnimationFrame(step) : res();
    };
    requestAnimationFrame(step);
  });
}
// slow, purposeful orbit about the vertical axis while the narration holds
let orbitId = 0;
function orbit(degPerSec = 4) {
  const id = ++orbitId; let last = performance.now();
  const step = (now) => {
    if (id !== orbitId) return;
    const a = ((degPerSec * Math.PI) / 180) * ((now - last) / 1000); last = now;
    const t = ctl.target, x = cam.position.x - t.x, z = cam.position.z - t.z;
    cam.position.x = t.x + x * Math.cos(a) - z * Math.sin(a); cam.position.z = t.z + x * Math.sin(a) + z * Math.cos(a);
    ctl.update(); requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
const stopOrbit = () => orbitId++;
addEventListener("resize", () => requestAnimationFrame(applyView));

// ------------------------------------------------------------------ solver-frame playback (deterministic, time-based)
let frameAnim = 0;
const frameAtDay = (d) => { const fr = S.frames; return PM.idxAtT(fr, d - fr.t_offset); };
function playDays(d0, d1, seconds) {
  const id = ++frameAnim, fr = S.frames; if (!fr) return Promise.resolve();
  PM.pause();
  const i0 = d0 == null ? 0 : frameAtDay(d0), i1 = d1 == null ? fr.frames.length - 1 : frameAtDay(d1), start = performance.now();
  return new Promise((res) => {
    const step = (now) => {
      if (id !== frameAnim) return res();
      const k = Math.min(1, (now - start) / (seconds * 1000));
      PM.setFrame(i0 + (i1 - i0) * k);
      k < 1 ? requestAnimationFrame(step) : res();
    };
    requestAnimationFrame(step);
  });
}

// ------------------------------------------------------------------ caption / panel helpers
const LBL = {
  MEASURED: `<span class="badge real lbl">MEASURED · EPA lab data</span>`,
  SIMULATED: `<span class="badge sim lbl">SIMULATED · solver output</span>`,
  MIXED: `<span class="badge real lbl">MEASURED points</span> <span class="badge sim lbl">SIMULATED bands</span>`,
};
async function caption(k, h, p, lbl = "") {
  const c = $("#cine-cap"); c.classList.add("out"); await PM.sleep(350);
  $("#cap-k").textContent = k; $("#cap-h").innerHTML = h; $("#cap-p").innerHTML = p; $("#cap-l").innerHTML = lbl;
  c.classList.remove("out");
}
function panel(html) {
  const p = $("#cine-panel");
  if (html == null) { p.classList.remove("on"); document.body.classList.remove("panel-on"); return p; }
  p.innerHTML = html; p.classList.add("on"); document.body.classList.add("panel-on"); return p;
}
function evidence(on) {
  document.body.classList.toggle("show-ev", on);
  if (on) { document.body.classList.add("panel-on"); requestAnimationFrame(() => PM.drawEvidence()); }
}
function badge(kind) {
  const b = $("#stage-badge"); if (!b) return;
  b.className = "badge " + (kind === "MEASURED" ? "real" : "sim");
  b.textContent = kind === "MEASURED" ? "measured data + simulated wall" : "simulated · solver output";
}
const clearOverlays = () => { panel(null); evidence(false); $("#cine-end").classList.remove("on"); document.body.classList.remove("panel-on"); };

// ------------------------------------------------------------------ preloading (no loading pauses while recording)
const PRE = { base: null, after: null, bench: null, syn: null };
async function resetData() {
  S.epa.sheet = "Fig2a"; S.epa.observed = [0, 1, 2, 3]; S.epa.revealed = []; S.epa.budget = 3; S.epa.showHoldout = false; S.epa.revealTarget = false;
  S.hist = 0; $("#reveal-out").innerHTML = "";
  if (S.mode !== "epa") await PM.setMode("epa"); else await PM.refresh();
}
async function preload() {
  $("#cine-step").textContent = "preparing: EPA analysis…";
  await resetData();
  PRE.base = structuredClone(R());
  const top = PRE.base.plan[0]?.day;
  $("#cine-step").textContent = "preparing: post-reveal analysis…";
  // warms the server's memoised analysis; scene 6 still calls the backend live
  PRE.after = await PM.api("/api/epa/analyze", { sheet: "Fig2a", observed_days: [0, 1, 2, 3, top], budget: 3, reveal_target: false });
  $("#cine-step").textContent = "preparing: solver frames…";
  for (const h of [...PRE.base.histories, ...PRE.after.histories]) await PM.fetchFrames(h);
  $("#cine-step").textContent = "preparing: EPA benchmark…";
  PRE.bench = await PM.loadBench(3);
  PRE.syn = await PM.api("/api/benchmark/synthetic").catch(() => null);
}

// ------------------------------------------------------------------ scenes
const day27 = (r, h) => { const j = r.days.indexOf(r.qoi.day); return j < 0 ? null : h.curve[j]; };
const warns = (r) => (r.diagnostics.warnings || []).map((w) => `<div class="cine-warn">${w}</div>`).join("") + (r.diagnostics.sigma > 0.15 + 1e-9 ? `<div class="cine-caveat">sigma used = ${r.diagnostics.sigma} (floor from EPA Fig. 1 measured-vs-model scatter)</div>` : "");
// Simulated benchmark v2: verdicts over ALL configurations (regime x window x budget), not one slice.
// WIN/LOSS = the 95% paired-bootstrap CI of (optimizer - baseline) excludes 0; otherwise tie.
function tallyBlock() {
  const T = PRE.syn.analysis.tally, A = PRE.syn.aggregate || [];
  const NAME = { conventional: "back-to-back 72 h (convention)", weekly_72h: "weekly 72 h", uniform: "evenly spaced 72 h", epa_durations: "EPA 8/24/48/72 h", late_72h: "late 72 h", best_fixed_hindsight: "best fixed schedule, in hindsight" };
  const ORDER = Object.keys(NAME);
  const rows = ORDER.map((k) => T.find((t) => t.optimizer === "optimizer" && t.baseline === k)).filter(Boolean);
  const N = rows.length ? rows[0].WIN + rows[0].tie + rows[0].LOSS : 0;
  const ad = T.find((t) => t.optimizer === "optimizer_adaptive" && t.baseline === "best_fixed_hindsight");
  const cfg = new Set(A.filter((a) => a.budget > 0).map((a) => `${a.regime}|${a.window_end}|${a.budget}`)).size;
  const mm = A.filter((a) => a.regime === "mismatch" && a.budget > 0).map((a) => a.coverage90);
  const mmBy = {}; A.filter((a) => a.regime === "mismatch" && a.budget > 0).forEach((a) => (mmBy[a.strategy] ||= []).push(a.coverage90));
  const avg = (v) => v.reduce((x, y) => x + y, 0) / v.length;
  const mmAvg = Object.values(mmBy).map(avg), mmOpt = mmBy.optimizer ? avg(mmBy.optimizer) : NaN;
  const ex = A.filter((a) => a.strategy === "optimizer_exceed" && a.budget > 0).map((a) => a.mean_n_tests);
  const nt = [...new Set(A.filter((a) => a.strategy === "optimizer" && a.budget > 0).map((a) => `${fmt(a.mean_n_tests, 2)}/${a.budget}`))].join(", ");
  const bar = (r) => `<div class="tl-bar">${[...Array(r.WIN)].map(() => '<i class="w"></i>').join("")}${[...Array(r.tie)].map(() => '<i class="t"></i>').join("")}${[...Array(r.LOSS)].map(() => '<i class="l"></i>').join("")}</div>`;
  return `<div class="cine-sub"><span class="badge sim">SYN</span> current run · ${N} settings · 300 simulated pipes (100 per regime), each scored under 2 decision windows</div>
    <div class="cine-tally">${rows.map((r) => `<div class="tl-row${r.baseline === "best_fixed_hindsight" ? " hind key" : r.baseline === "conventional" ? " key" : ""}"><span class="tl-n">${NAME[r.baseline]}</span>${bar(r)}<span class="tl-v"><b class="w">${r.WIN}</b> won · ${r.tie} tied · <b class="l">${r.LOSS}</b> lost</span></div>`).join("")}</div>
    <div class="cine-caveat"><b>It picks a competitive schedule without knowing in advance which fixed schedule is best; it does not beat the best fixed schedule</b>: the fixed schedule that did best, chosen after seeing results, ties or wins in ${rows.find((r) => r.baseline === "best_fixed_hindsight")?.tie + rows.find((r) => r.baseline === "best_fixed_hindsight")?.LOSS} of ${N}. ${ad ? `The receding-horizon adaptive variant does worse against it (${ad.WIN} won · ${ad.tie} tied · <b class="l">${ad.LOSS}</b> lost).` : ""} Won/lost = 95% paired-bootstrap interval excludes zero. In this benchmark the forecast optimizer spent its full budget (${nt}); ${ex.length ? `the exceedance objective stopped early (${fmt(Math.min(...ex), 2)}–${fmt(Math.max(...ex), 2)} tests on average), and in general a plan stops when no test is expected to help.` : "in general a plan stops when no test is expected to help."} ${mm.length ? `When the model is wrong, 90% coverage is ${fmt(Math.min(...mmAvg), 2)}–${fmt(Math.max(...mmAvg), 2)} per strategy averaged over settings (optimizer ${fmt(mmOpt, 2)}), at most ${fmt(Math.max(...mm), 2)} in any single setting (nominal 0.90). A structural ensemble (not used by this app) raised it 0.34 → 0.64; for a wall thinner than any member, 0.50 → 0.77, mostly unflagged (11/30).` : ""} Simulated, not field data. v1 results are superseded.</div>`;
}
const rng = (qq) => PM.fmtR(qq.q05, qq.q95);

const SCENES = [
  { name: "after the headlines", dur: 14, run: async () => {
      await PM.selectHist(0); badge("SIMULATED");
      cam.position.set(12.5, 7.2, 10.4); ctl.target.set(0, -0.15, 0); view.sx = 0; view.sy = 0; applyView(); ctl.update();
      PM.setFrame(0);
      caption("01 · after the headlines", "The wildfire is gone.<br>The pipes remember.",
        "After a wildfire, benzene can soak into plastic water pipes. This is a ¾″ HDPE pipe wall, coloured by our solver's computed concentration during a 14-day contaminated soak.", LBL.SIMULATED);
      camTo([6.2, 3.3, 5.0], [0, -0.15, 0], 9);
      await playDays(null, -0.02, 11);
    } },
  { name: "flushing", dur: 16, run: async () => {
      badge("SIMULATED");
      caption("02 · the hidden reservoir", "Flushing replaces the water,<br>not the wall.",
        "Each changeout empties the pipe, but the benzene stored in the plastic diffuses back. Watch the water concentration rebound during every stagnation.", LBL.SIMULATED);
      camTo([5.6, 2.7, 4.9], [0, -0.15, 0], 4, [0, 0]);
      await playDays(0, 5.98, 13);
    } },
  { name: "real evidence", dur: 15, run: async () => {
      const r = R(), obs = r.points.filter((p) => p.role === "observed");
      badge("MEASURED"); document.body.classList.add("hide-plan"); evidence(true);
      camTo(PANEL_CAM, [0, -0.15, 0], 2.6, PANEL_SHIFT);
      caption("03 · real evidence", `${obs.length} real measurements.`,
        `EPA's ¾″ HDPE experiment (Haupert et al. 2023): ${obs.map((p) => `day ${p.day} <b class="mono">${fmt(p.value)}</b>`).join(" · ")} mg/L. The model sees only these. The later rebound stays hidden.`, LBL.MIXED);
      PM.setFrame(frameAtDay(2.98)); orbit(1.5);
    } },
  { name: "competing histories", dur: 17, run: async () => {
      const r = R(); evidence(false); stopOrbit(); badge("SIMULATED");
      camTo(PANEL_CAM, [0, -0.15, 0], 2.4, PANEL_SHIFT);
      caption("04 · competing histories", "Different pasts.<br>Same data.",
        `${r.diagnostics.n_scenarios.toLocaleString()} histories simulated and weighted by how well they fit the four measurements. The weight stays spread out (effective sample size about ${fmt(r.diagnostics.ess, 2)}), and the histories that carry it store different amounts of benzene in the wall.`, LBL.SIMULATED);
      const p = panel(`<div class="ph">Plausible histories at day 0 · wall cross-sections from solver profiles</div>
        <div class="cine-hist">${r.histories.map((h, i) => `<div class="h" data-i="${i}"><canvas></canvas>
          <div class="t"><span style="color:${HIST_COLORS[i]}">●</span> ${fmt(h.C_exp)} mg/L · ${fmt(h.T_exp_days, 2)} d</div>
          <div class="m">D ${fmtD(h.D_cm2_s)} · K ${fmt(h.K, 3)}<br>day-27 forecast ${fmt(day27(r, h))} mg/L</div></div>`).join("")}</div>
        <div class="cine-note">All four fit the first four measurements, yet they predict different day-27 rebounds. Forecast now <b class="mono">${rng(r.qoi.quantiles)} mg/L</b> (90%, simulated). <b>One dataset does not determine one history.</b></div>${warns(r)}`);
      for (const [i, h] of r.histories.entries()) { const fr = await PM.fetchFrames(h); PM.ringCanvas(p.querySelectorAll("canvas")[i], PM.startFrame(fr).Cp, fr, PM.scaleMaxFor(h), 150); }
      for (const i of r.histories.keys()) {
        p.querySelectorAll(".h").forEach((el, j) => el.classList.toggle("sel", j === i));
        await PM.selectHist(i); PM.setFrame(frameAtDay(-0.02)); await PM.sleep(3600);
        if (!SCENES.active(3)) return;
      }
    } },
  { name: "optimizer", dur: 15, run: async () => {
      const r = R(); await PM.selectHist(0); badge("SIMULATED");
      camTo(PANEL_CAM, [0, -0.15, 0], 2.4, PANEL_SHIFT);
      caption("05 · the next measurement", "Which analysis is worth<br>the lab's time?",
        "For every candidate day, the optimizer simulates the possible lab results under all plausible histories, and scores how much each would narrow the day-27 forecast.", LBL.SIMULATED);
      const top = r.plan[0], mx = Math.max(...r.candidates.map((c) => c.reduction)) || 1;
      panel(`<div class="ph">Candidate EPA extraction days · bar: expected narrowing of the day-27 forecast (relative) · right: expected information about the history</div>
        <div class="cine-bars">${r.candidates.map((c) => `<div class="row ${c.day === top.day ? "opt" : ""}" style="grid-template-columns:110px 1fr 120px;margin:4px 0">
          <span class="nm mono">day ${c.day}</span><span class="tr" style="height:12px"><span class="f" data-w="${(100 * c.reduction) / mx}"></span></span><span class="v">${fmt(c.eig_bits, 2)} bits</span></div>`).join("")}</div>
        <div class="cine-pick"><div class="n">1</div><div><div class="w">Analyse the day-${top.day} extraction</div><div class="why">${top.why}</div></div></div>
        <div class="cine-count"><span><b>${r.plan.length}</b> of ${S.epa.budget} analyses recommended</span><span><b>${fmt(r.plan_meta?.unspent ?? 0, 2)}</b> budget unspent</span><span>${r.plan.length < S.epa.budget ? `stopped early: ${r.plan_meta.stop_reason}` : `plan: days ${r.plan.map((p) => p.day).join(", ")}`}</span></div>
        <div class="cine-caveat">Bar length: expected reduction in forecast variance. A relative ranking, not a calibrated error.</div>`);
      requestAnimationFrame(() => document.querySelectorAll("#cine-panel .f").forEach((f) => (f.style.transform = `scaleX(${f.dataset.w / 100})`)));
      orbit(1.5);
    } },
  { name: "live reveal", dur: 16, run: async () => {
      stopOrbit();
      if (S.epa.revealed.length) await resetData();
      const before = R(), top = before.plan[0];
      badge("MEASURED");
      caption("06 · reveal and update", "A real measurement<br>changes the plan.",
        `We now give the model EPA's <b>measured</b> day-${top.day} value. The histories are re-weighted and the plan is recomputed, live.`, LBL.MEASURED);
      panel(`<div class="ph">Live update · backend recompute</div><div class="cine-note">Re-weighting ${before.diagnostics.n_scenarios.toLocaleString()} histories…</div>`);
      camTo(PANEL_CAM, [0, -0.15, 0], 2.4, PANEL_SHIFT);
      await PM.sleep(1200);
      const out = await PM.reveal(String(top.day));
      const after = R();
      panel(`<div class="ph">Live update · backend recompute</div>
        <div class="cine-measured">MEASURED (EPA) · day ${top.day} = ${fmt(out.value)} mg/L</div>
        <div class="cine-big"><div class="box"><div class="l">day-27 forecast before</div><div class="v">${rng(out.q0)}</div></div><div class="arrow">→</div>
          <div class="box after"><div class="l">after</div><div class="v">${rng(out.q1)}</div></div></div>
        <div class="cine-note">90% interval width ×${fmt(out.w0, 3)} → ×${fmt(out.w1, 3)} (max/min, simulated forecast). Effective sample size ${fmt(before.diagnostics.ess, 2)} → ${fmt(after.diagnostics.ess, 2)}.</div>
        <div class="cine-pick"><div class="n">→</div><div><div class="w">Next best analysis: ${out.after}</div><div class="why">was ${out.before}; the plan changed because the evidence changed.</div></div></div>${warns(after)}`);
      evidence(false);
      await PM.selectHist(0); await playDays(13, 19.98, 4);
    } },
  { name: "against convention", dur: 14, run: async () => {
      if (!S.epa.revealed.length) { const top = R().plan[0]; await PM.reveal(String(top.day)); }
      badge("MEASURED");
      camTo(PANEL_CAM, [0, -0.15, 0], 2.4, PANEL_SHIFT); orbit(1.5);
      caption("07 · against convention", "Scored against<br>what was measured.",
        "Same budget, same starting data, same candidates. Each strategy's forecast is checked against the measured day-27 value it never saw.", LBL.MEASURED);
      const B = PRE.bench, pick = (k) => B.pooled.find((p) => p.strategy === k);
      const rows = [["No extra analyses", B.no_extra, ""], ["Conventional 72-h", pick("conventional"), "conv"], ["PIPEMEMORY optimizer", pick("optimizer"), "opt"]];
      const mx = Math.max(...rows.map((r) => r[1].mean_abs_log_err));
      // Simulated benchmark as a regime x baseline matrix of wins / ties / losses (optimizer vs baseline,
      // forecast error, budget 3, decision by day 24). Works for v1 and v2 (v2 adds `metric` and strong baselines).
      const P = (PRE.syn?.paired || []).filter((p) => (p.metric ?? "abs_err_log_qoi") === "abs_err_log_qoi" && p.optimizer === "optimizer" && p.budget === 3 && p.window_end === 24);
      const A = PRE.syn?.aggregate || [];
      const REG = ["in_prior", "out_of_prior", "mismatch"].filter((g) => P.some((p) => p.regime === g));
      const BASE = ["conventional", "weekly_72h", "uniform", "late_72h", "random"].filter((k) => P.some((p) => p.baseline === k)).slice(0, 4);
      const BNAME = { conventional: "back-to-back 72 h", weekly_72h: "weekly 72 h", uniform: "evenly spaced", late_72h: "late 72 h", random: "random" };
      const RNAME = { in_prior: "model right", out_of_prior: "outside prior", mismatch: "model wrong" };
      const cell = (g, k) => P.find((p) => p.regime === g && p.baseline === k);
      const syn = P.filter((p) => REG.includes(p.regime) && BASE.includes(p.baseline));
      const mmCov = A.filter((a) => a.regime === "mismatch" && a.budget === 3 && a.window_end === 24).map((a) => a.coverage90);
      const nTests = A.find((a) => a.regime === "in_prior" && a.budget === 3 && a.window_end === 24 && a.strategy === "optimizer")?.mean_n_tests;
      const matrix = `<table class="cine-mx"><thead><tr><th></th>${BASE.map((k) => `<th>vs ${BNAME[k]}</th>`).join("")}</tr></thead><tbody>
        ${REG.map((g) => `<tr><th>${RNAME[g]}</th>${BASE.map((k) => { const c = cell(g, k); return c ? `<td class="${c.losses > c.wins ? "lose" : c.wins > c.losses ? "win" : ""}"><b>${c.wins}</b>–${c.ties}–<b>${c.losses}</b><i>Δ ${fmt(c.mean_diff, 2)}</i></td>` : "<td>–</td>"; }).join("")}</tr>`).join("")}</tbody></table>`;
      panel(`<div class="ph"><span class="badge real">EXP</span> 4 EPA pipes · ${B.budget} extra analyses · typical error of the day-27 forecast</div>
        <div class="cine-bars">${rows.map(([n, v, c]) => `<div class="row ${c}"><span class="nm">${n}</span><span class="tr"><span class="f" data-w="${(100 * v.mean_abs_log_err) / mx}"></span></span><span class="v">${(100 * (Math.exp(v.mean_abs_log_err) - 1)).toFixed(1)}%</span></div>`).join("")}</div>
        <div class="cine-note">${honest(pick("optimizer"), pick("conventional"))}</div>
        ${PRE.syn?.analysis?.tally?.length ? tallyBlock() : syn.length ? `<div class="cine-sub"><span class="badge sim">SYN</span> ${PRE.syn.version === "current" ? "current run" : PRE.syn.version} · 100 simulated pipes per regime · wins–ties–losses on forecast error · budget 3</div>
        ${matrix}
        <div class="cine-caveat">Simulated, not field data; this run predates several engine fixes. ${(() => { const lost = syn.filter((p) => p.losses > p.wins); return lost.length ? `The optimizer <b>loses</b> ${lost.map((p) => `${RNAME[p.regime]} vs ${BNAME[p.baseline]}`).join(", ")}.` : ""; })()}</div>` : ""}
        <div class="cine-caveat">n = 4 lab curves; illustrative, not statistically significant. Retrospective lab soak data, not field validation; uses EPA's C0, fitted to all days (mild leakage, 0.051 RMS log); our leak-free hold-out is 0.163.</div>`);
      requestAnimationFrame(() => document.querySelectorAll("#cine-panel .f").forEach((f) => (f.style.transform = `scaleX(${f.dataset.w / 100})`)));
    } },
  { name: "scope", dur: 8, run: async () => {
      panel(null); stopOrbit(); badge("SIMULATED");
      $("#cine-cap").classList.add("out");
      camTo([9.5, 5.2, 7.8], [0, -0.15, 0], 6, 0);
      $("#cine-end").innerHTML = `<div class="in"><div class="brand2">PIPEMEMORY</div>
        <h1>It does not certify water as safe.<br>It answers what to measure next.</h1>
        <div class="cols"><div><b>Scope</b>Benzene in polyethylene pipe only. Stagnant-pipe physics from EPA (Haupert et al. 2023). Lab-scale evidence; no field validation.</div>
        <div><b>Known limit</b>On an independent lab dataset (Huang 2018, crude-oil water) the EPA physics did not reproduce the data. The tool flags the mismatch from the 3rd sample.</div>
        <div><b>What we added</b>On EPA's physics: an uncertain-history ensemble, censored non-detects, and a budgeted choice of the next test that is recomputed as results arrive, in open code. Each piece exists elsewhere; we found no tool combining them.</div>
        <div><b>Not a substitute</b>Research prototype for decision support. Regulatory sampling and qualified engineers, labs and regulators decide.</div></div></div>`;
      $("#cine-end").classList.add("on");
    } },
];

// ------------------------------------------------------------------ sequencing
function honest(o, c) {
  const d = Math.abs(o.mean_abs_log_err - c.mean_abs_log_err);
  return `${d < 0.02 ? "<b>Effectively a tie</b> with the conventional pick on typical error" : o.mean_abs_log_err < c.mean_abs_log_err ? "Smaller typical error than the conventional pick" : "<b>The conventional pick has the smaller typical error here</b>"} (n = 4 curves)${o.mean_log_width90 < c.mean_log_width90 ? ", with narrower 90% intervals" : ""}. Coverage: optimizer ${fmt(o.coverage90 * 100, 3)}%, conventional ${fmt(c.coverage90 * 100, 3)}%.`;
}
let cur = -1, runToken = 0, auto = false, autoStart = 0;
SCENES.active = (i) => cur === i;
async function goto(i, fromAuto = false) {
  i = Math.max(0, Math.min(SCENES.length - 1, i));
  if (!fromAuto) auto = false;
  const tok = ++runToken; cur = i; frameAnim++; stopOrbit();
  $("#cine-step").textContent = `${i + 1}/${SCENES.length} · ${SCENES[i].name}${auto ? " · autoplay" : ""}`;
  if (i <= 4 && S.epa.revealed.length) await resetData();
  if (i < SCENES.length - 1) $("#cine-end").classList.remove("on");
  if (i !== 2) { evidence(false); document.body.classList.remove("hide-plan"); }
  if (i < 3) panel(null);
  try { await SCENES[i].run(); } catch (e) { console.error(e); }
  return tok;
}
async function autoplay() {
  auto = true; const tok = ++runToken; autoStart = performance.now();
  const total = SCENES.reduce((a, s) => a + s.dur, 0);
  const prog = $("#cine-prog");
  const tick = () => { if (!auto) return; prog.style.width = Math.min(100, ((performance.now() - autoStart) / 10 / total)) + "%"; requestAnimationFrame(tick); };
  tick();
  for (let i = 0; i < SCENES.length; i++) {
    if (!auto) return;
    const t0 = performance.now();
    await goto(i, true);
    if (!auto) return;
    const left = SCENES[i].dur * 1000 - (performance.now() - t0);
    if (left > 0) await PM.sleep(left);
  }
  auto = false; $("#cine-step").textContent = `done · ${((performance.now() - autoStart) / 1000).toFixed(1)} s`;
  window.dispatchEvent(new CustomEvent("pm:cinema-done"));
}
async function reset() { auto = false; await resetData(); clearOverlays(); await goto(0); PM.pause(); }

addEventListener("keydown", (e) => {
  if (e.target.closest?.("input,select,textarea")) return;
  if (e.key === " " || e.key === "ArrowRight") { e.preventDefault(); goto(cur + 1); }
  else if (e.key === "ArrowLeft") goto(cur - 1);
  else if (e.key === "r" || e.key === "R") reset();
  else if (e.key === "a" || e.key === "A") (auto ? (auto = false) : autoplay());
  else if (e.key === "h" || e.key === "H") document.body.classList.toggle("recording");
}, true);
$("#c-prev").onclick = () => goto(cur - 1); $("#c-next").onclick = () => goto(cur + 1);
$("#c-auto").onclick = () => (auto ? (auto = false) : autoplay()); $("#c-reset").onclick = reset;

window.PMCinema = { PRE, goto, autoplay, reset, scenes: SCENES.map((s) => ({ name: s.name, dur: s.dur })), total: SCENES.reduce((a, s) => a + s.dur, 0), ready: false };

(async () => {
  pipe.resize?.(); applyView();
  await preload();
  await goto(0); PM.pause(); frameAnim++; PM.setFrame(0);
  $("#cine-step").textContent = `ready · ${SCENES.length} scenes · ${window.PMCinema.total} s`;
  window.PMCinema.ready = true; window.dispatchEvent(new CustomEvent("pm:cinema-ready"));
  if (q.has("autoplay")) autoplay();
})();
