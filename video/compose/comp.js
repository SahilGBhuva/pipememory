// Deterministic compositor: seek(P) draws the whole 1920x1080 frame for "plate time" P seconds.
// Every number comes from data/twins.json or the app recording; nothing is typed in here.

const W = 1920, H = 1080;
const cv = document.getElementById('c');
const g = cv.getContext('2d');
const off = document.createElement('canvas'); off.width = W; off.height = H;
const og = off.getContext('2d');

const C = { ink: '#f2f5fa', dim: '#93a1b8', faint: '#5d6b84', teal: '#4fd1c1', amber: '#f2b04a', violet: '#a996ff', coral: '#ff7a5c' };
const SERIF = '"Instrument Serif"', SANS = '"Geist Variable"', MONO = '"Geist Mono Variable"';

let TW, TL, REC, hero, opts;
const cache = new Map();
const load = src => {
  if (!cache.has(src)) {
    const im = new Image(); im.src = src;
    cache.set(src, im.decode().then(() => im));
    if (cache.size > 40) cache.delete(cache.keys().next().value);
  }
  return cache.get(src);
};

const clamp = x => Math.min(Math.max(x, 0), 1);
const ease = x => { x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10); };
const out = x => 1 - Math.pow(1 - clamp(x), 3);
const lerp = (a, b, f) => a + (b - a) * f;
// visibility envelope: fade in at a, out before b
const env = (t, a, b, fi = 0.45, fo = 0.35) => Math.min(out((t - a) / fi), clamp((b - t) / fo));

function text(str, x, y, { size = 30, font = SANS, color = C.ink, align = 'center', weight = 400, alpha = 1, track = 0, rise = 0 } = {}) {
  if (alpha <= 0.001) return;
  g.save();
  g.globalAlpha = alpha;
  g.font = `${weight} ${size}px ${font}`;
  g.fillStyle = color;
  g.textAlign = align;
  g.textBaseline = 'alphabetic';
  g.letterSpacing = `${track}px`;
  g.shadowColor = 'rgba(0,0,0,0.8)'; g.shadowBlur = 18;
  g.fillText(str, x, y + rise);
  g.restore();
}

// headline with a soft upward settle
function headline(t, a, b, str, y, size = 92) {
  text(str, W / 2, y, { size, font: SERIF, alpha: env(t, a, b, 0.7, 0.4), rise: (1 - out((t - a) / 0.9)) * 22 });
}

function badge(label, color, alpha) {
  if (alpha <= 0) return;
  g.save();
  g.globalAlpha = alpha;
  g.font = `500 16px ${MONO}`;
  g.letterSpacing = '2px';
  const w = g.measureText(label).width + 28;
  g.strokeStyle = color + '99';
  g.lineWidth = 1.2;
  g.beginPath(); g.roundRect(48, 40, w, 34, 4); g.stroke();
  g.fillStyle = color;
  g.textBaseline = 'middle';
  g.fillText(label, 62, 58);
  g.restore();
}

const plateRow = P => TL.frames[Math.min(Math.max(Math.round(P * TL.fps), 0), TL.frames.length - 1)];

function legend(alpha) {
  if (alpha <= 0) return;
  const x = W - 48 - 260, y = 60;
  g.save();
  g.globalAlpha = alpha;
  const gr = g.createLinearGradient(x, 0, x + 260, 0);
  for (const [v, h] of TL.colormap) gr.addColorStop(v, '#' + h);
  g.fillStyle = gr;
  g.beginPath(); g.roundRect(x, y, 260, 8, 4); g.fill();
  g.restore();
  text('benzene held in the pipe wall', x + 260, y - 12, { size: 16, color: C.dim, align: 'right', alpha });
  text('low', x, y + 28, { size: 14, color: C.faint, align: 'left', alpha });
  text('high', x + 260, y + 28, { size: 14, color: C.faint, align: 'right', alpha });
}

function dayCounter(day, alpha) {
  const d = Math.round(day);
  text('DAY', W / 2 - 50, H - 58, { size: 17, font: MONO, color: C.faint, track: 4, alpha });
  text(d < 0 ? '−' + -d : String(d), W / 2 + 36, H - 54, { size: 44, font: MONO, weight: 300, alpha });
}

// water concentration of one pipe, drawn up to `day` (log scale, simulated)
function spark(name, cx, day, alpha) {
  if (alpha <= 0) return;
  const h = TW[name], w = 400, x0 = cx - w / 2, y0 = 912, hh = 100;
  const lo = Math.log10(0.3), hi = Math.log10(100);
  const X = d => x0 + (d / 60) * w;
  const Y = v => y0 + hh - clamp((Math.log10(Math.max(v, 1e-6)) - lo) / (hi - lo)) * hh;
  g.save();
  g.globalAlpha = alpha;
  g.setLineDash([5, 6]);
  g.strokeStyle = C.amber + 'aa';
  g.lineWidth = 1.2;
  g.beginPath(); g.moveTo(x0, Y(TW.mcl_ugL)); g.lineTo(x0 + w, Y(TW.mcl_ugL)); g.stroke();
  g.setLineDash([]);
  g.strokeStyle = C.coral;
  g.lineWidth = 3.4;
  g.beginPath();
  let pen = false, last = null;
  TW.times.forEach((t, i) => {
    if (t <= 0 || t > Math.min(day, 60)) return;
    const p = [X(t), Y(h.cw[i])];
    pen ? g.lineTo(...p) : g.moveTo(...p);
    pen = true; last = p;
  });
  g.stroke();
  if (last) { g.fillStyle = C.ink; g.beginPath(); g.arc(last[0], last[1], 4.5, 0, 7); g.fill(); }
  g.restore();
  text('5 µg/L', x0 + w + 8, Y(TW.mcl_ugL) + 6, { size: 19, font: MONO, color: C.amber, align: 'left', alpha });
  text('benzene in the water (simulated)', x0, y0 - 6, { size: 19, color: C.dim, align: 'left', alpha });
}

function twinsOverlay(P) {
  const row = plateRow(P);
  const xs = row.short.c[0], xl = row.long.c[0];
  const S = TW.short, L = TW.long;

  const shade = env(P, 1.25, 15.9, 0.8, 0.5);
  if (shade > 0) {
    for (const [y0, y1, k] of [[0, 270, 0.82], [H, 820, 0.78]]) {
      const gr = g.createLinearGradient(0, y0, 0, y1);
      gr.addColorStop(0, `rgba(0,0,0,${k * shade})`); gr.addColorStop(0.55, `rgba(0,0,0,${k * 0.6 * shade})`); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(0, Math.min(y0, y1), W, Math.abs(y1 - y0));
    }
  }

  // 1. identical pipes
  headline(P, 1.25, 3.0, 'Two identical pipes.', 1000, 96);

  // 2. different histories
  const a2 = env(P, 3.05, 6.75);
  const shortOn = row.day >= -S.T_days;
  headline(P, 3.05, 6.7, 'Two different histories.', 120, 72);
  text('PIPE A', xs, 205, { size: 17, font: MONO, color: C.dim, track: 4, alpha: a2 });
  text('PIPE B', xl, 205, { size: 17, font: MONO, color: C.dim, track: 4, alpha: a2 });
  const lab = (x, days, conc, on) => {
    text(`Exposed for ${days} ${days === 1 ? 'day' : 'days'}`, x, 958, { size: 46, font: SERIF, alpha: a2 * on });
    text(`${Math.round(conc)} µg/L benzene`, x, 998, { size: 21, font: MONO, color: C.coral, alpha: a2 * on });
  };
  lab(xl, L.T_days, L.C_ugL, ease((row.day + L.T_days) / 2));
  const s1 = shortOn ? ease((row.day + 1) / 0.35) : 0;
  lab(xs, S.T_days, S.C_ugL, s1);
  text('not yet exposed', xs, 958, { size: 32, font: SERIF, color: C.faint, alpha: a2 * (1 - s1) });
  if (a2 > 0) dayCounter(row.day, a2);

  headline(P, 6.85, 8.3, 'Then both are flushed.', 120, 72);

  // 3. identical first result
  const a3 = env(P, 8.5, 10.45);
  headline(P, 8.55, 10.45, 'Same first lab result.', 120, 88);
  for (const x of [xs, xl]) {
    text(S.first_ugL.toFixed(1), x - 34, 988, { size: 104, font: MONO, weight: 250, alpha: a3 });
    text('µg/L', x + 130, 988, { size: 28, font: MONO, color: C.dim, alpha: a3 });
    text('first draw after 72 hours standing', x, 1036, { size: 19, color: C.dim, alpha: a3 });
  }

  // 4. time passes
  const a4 = env(P, 10.55, 13.45);
  headline(P, 10.55, 13.4, 'Now wait.', 120, 88);
  text('flushed once a week, standing still in between', W / 2, 164, { size: 25, color: C.ink, alpha: a4 });
  spark('short', xs, row.day, a4);
  spark('long', xl, row.day, a4);
  if (a4 > 0) dayCounter(row.day, a4);

  // 5. divergence
  const a5 = env(P, 13.45, 14.8, 0.3, 0.4);
  for (const [x, v, col] of [[xs, S.late_ugL, C.ink], [xl, L.late_ugL, C.coral]]) {
    text(v.toFixed(1), x - 34, 985, { size: 116, font: MONO, weight: 300, color: col, alpha: a5 });
    text('µg/L', x + 120, 985, { size: 28, font: MONO, color: C.dim, alpha: a5 });
    text(`day ${TW.late_day} · ${v > TW.mcl_ugL ? 'above' : 'below'} the 5 µg/L federal limit`, x, 1036,
      { size: 20, color: v > TW.mcl_ugL ? C.amber : C.dim, alpha: a5 });
  }
  const ratios = TW.sensitivity.map(s => s.ratio);
  headline(P, 13.45, 14.8, `${(L.late_ugL / S.late_ugL).toFixed(1)}× apart.`, 128, 112);
  text(`${Math.min(...ratios).toFixed(1)}–${Math.max(...ratios).toFixed(1)}× across diffusion rates and flushing schedules, for this ¾-inch HDPE pipe`,
    W / 2, 176, { size: 20, color: C.dim, alpha: a5 });

  headline(P, 14.75, 15.95, 'One sample cannot tell them apart.', 120, 76);

  legend(env(P, 3.1, 14.7));
  badge('SIMULATED · WEEKLY FLUSHING · EPA PIPE GEOMETRY, MEAN D AND K', C.violet, env(P, 1.3, 15.6));
  text('molecules are illustrative', W - 36, H - 20, { size: 13, color: C.faint, align: 'right', alpha: env(P, 3.1, 13.4) });
}

// ---------- the match cut: 3D ring -> the app's own pipe ----------
// Measured on the captured app frame: ring centre, and the ellipse its end face projects to.
const RING = { x: 952, y: 511, zoom: 2.35, ratio: 0.485, tilt: 31 * Math.PI / 180 };
const MORPH = [15.45, 16.55], FADE = [16.0, 16.75], PULL = [16.55, 18.0], REC0 = { at: 17.45, from: 0.4, speed: 1.2 };
const PUSH = [20.45, 21.25], PUSHZ = 2.1;

function appView(P) {
  const k = ease((P - PULL[0]) / (PULL[1] - PULL[0]));
  // zoom in log space so the pull-out reads as one constant camera move
  let z = Math.exp(lerp(Math.log(RING.zoom), 0, k));
  let cx = lerp(RING.x, W / 2, k), cy = lerp(RING.y, H / 2, k);
  const push = ease((P - PUSH[0]) / (PUSH[1] - PUSH[0]));
  if (push > 0) {
    const r = REC.resultBox;
    z = Math.exp(Math.log(PUSHZ) * push);
    cx = lerp(W / 2, W - W / (2 * PUSHZ), push);
    cy = lerp(H / 2, Math.min(r.y - 20, H - H / (2 * PUSHZ)), push);
  }
  return { z, cx, cy };
}

const recTime = P => REC0.from + Math.max(P - REC0.at, 0) * REC0.speed;
function recFrame(rt) {
  let lo = 0, hi = REC.frames.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; REC.frames[m].t <= rt ? lo = m : hi = m - 1; }
  return REC.frames[lo].name;
}

async function drawApp(P, alpha) {
  const img = P < REC0.at ? hero : await load(`${opts.app}/rec/${recFrame(recTime(P))}`);
  const { z, cx, cy } = appView(P);
  const px = x => W / 2 + (x - cx) * z, py = y => H / 2 + (y - cy) * z;
  g.save();
  g.globalAlpha = alpha;
  g.imageSmoothingQuality = 'high';
  g.drawImage(img, px(0), py(0), W * z, H * z);
  g.restore();
  // pointer (screencasts carry no cursor): drawn along the path the capture script actually moved
  const rt = recTime(P);
  if (P >= REC0.at && rt >= REC.mouse[0].t && rt < REC.clickedAt + 1.0) {
    let m = REC.mouse[0];
    for (const s of REC.mouse) if (s.t <= rt) m = s;
    const x = px(m.x), y = py(m.y), s = 1.25 * z;
    const click = rt - REC.clickedAt;
    g.save();
    g.globalAlpha = alpha * clamp((rt - REC.mouse[0].t) / 0.15) * clamp((REC.clickedAt + 1.0 - rt) / 0.3);
    if (click > 0 && click < 0.55) {
      g.strokeStyle = C.teal; g.lineWidth = 3 * (1 - click / 0.55);
      g.beginPath(); g.arc(x, y, 8 + click * 80, 0, 7); g.stroke();
    }
    g.translate(x, y); g.scale(s, s);
    g.fillStyle = '#fff'; g.strokeStyle = '#000'; g.lineWidth = 1.2; g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 8;
    g.beginPath(); g.moveTo(0, 0); g.lineTo(0, 19); g.lineTo(4.6, 14.6); g.lineTo(7.8, 21.6); g.lineTo(11, 20.1); g.lineTo(7.9, 13.3); g.lineTo(14, 13.2); g.closePath();
    g.fill(); g.stroke();
    g.restore();
  }
}

const plateImage = n => load(`${opts.plates}/f${String(n).padStart(5, '0')}.png`);
const blend = document.createElement('canvas'); blend.width = W; blend.height = H;
const bg = blend.getContext('2d');

async function drawPlate(P, alpha) {
  const f = Math.min(Math.max(P * TL.fps, 0), TL.frames.length - 1), n = Math.floor(f + 0.02), frac = f - n;
  let img = await plateImage(n);
  if (frac > 0.02 && n + 1 < TL.frames.length) {
    const next = await plateImage(n + 1);
    bg.globalAlpha = 1; bg.drawImage(img, 0, 0, W, H);
    bg.globalAlpha = frac; bg.drawImage(next, 0, 0, W, H);
    img = blend;
  }
  const m = ease((P - MORPH[0]) / (MORPH[1] - MORPH[0]));
  g.save();
  g.globalAlpha = alpha;
  if (m <= 0) { g.drawImage(img, 0, 0, W, H); g.restore(); return; }
  // isolate the centred ring, then turn the circle into the app's ellipse
  og.globalCompositeOperation = 'source-over';
  og.clearRect(0, 0, W, H);
  og.drawImage(img, 0, 0, W, H);
  const rad = lerp(800, 430, ease(m * 2.2));
  const gr = og.createRadialGradient(W / 2, H / 2, rad, W / 2, H / 2, rad + 160);
  gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
  og.globalCompositeOperation = 'destination-in';
  og.fillStyle = gr; og.fillRect(0, 0, W, H);
  const v = appView(P);
  g.translate(W / 2 + (RING.x - v.cx) * v.z * m, H / 2 + (RING.y - v.cy) * v.z * m);
  const s = v.z / RING.zoom;
  g.scale(s, s);
  g.rotate(RING.tilt * m); g.scale(lerp(1, RING.ratio, m), 1); g.rotate(-RING.tilt * m);
  g.drawImage(off, -W / 2, -H / 2);
  g.restore();
}

// the app's own result text, restated large; parsed from the recording so nothing is retyped
function payoff(P) {
  const a = ease((P - 20.75) / 0.55);
  if (a <= 0) return;
  const m = REC.result.match(/day (\d+) = ([\d.]+ \S+?)\.\s[\s\S]*?forecast: (\S+) → (\S+ \S+)[\s\S]*?measurement: day \d+ → day (\d+)/);
  if (!m) throw new Error('unexpected result text: ' + REC.result);
  const [, day, value, before, after, next] = m;
  const sh = g.createLinearGradient(0, 0, 1150, 0);
  sh.addColorStop(0, `rgba(4,8,16,${0.97 * a})`); sh.addColorStop(0.72, `rgba(4,8,16,${0.95 * a})`); sh.addColorStop(1, 'rgba(4,8,16,0)');
  g.fillStyle = sh; g.fillRect(0, 0, 1150, H);
  const x = 110, rise = (1 - a) * 18, o = { align: 'left', alpha: a, rise };
  text('One real measurement', x, 330, { ...o, size: 76, font: SERIF });
  text('changes the plan.', x, 408, { ...o, size: 76, font: SERIF });
  text(`MEASURED (EPA LAB) · DAY ${day} = ${value}`, x, 500, { ...o, size: 20, font: MONO, color: C.teal, track: 2 });
  text('90% forecast, day 27 (simulated)', x, 590, { ...o, size: 22, color: C.dim });
  text(before, x, 648, { ...o, size: 46, font: MONO, weight: 300, color: C.faint });
  text('→  ' + after, x + 310, 648, { ...o, size: 46, font: MONO, color: C.amber });
  text('next best measurement', x, 740, { ...o, size: 22, color: C.dim });
  text(`day ${day}  →  day ${next}`, x, 798, { ...o, size: 46, font: MONO });
}

// deterministic film grain so dark gradients do not band after encoding
let grain;
function addGrain(n) {
  if (!grain) {
    grain = document.createElement('canvas'); grain.width = grain.height = 512;
    const x = grain.getContext('2d'), d = x.createImageData(512, 512);
    let s = 12345;
    for (let i = 0; i < d.data.length; i += 4) {
      s = (s * 1103515245 + 12345) & 0x7fffffff;
      d.data[i] = d.data[i + 1] = d.data[i + 2] = (s >> 16) & 255; d.data[i + 3] = 255;
    }
    x.putImageData(d, 0, 0);
  }
  g.save();
  g.globalAlpha = 0.022; g.globalCompositeOperation = 'overlay';
  const ox = (n * 173) % 512, oy = (n * 97) % 512;
  for (let x = -ox; x < W; x += 512) for (let y = -oy; y < H; y += 512) g.drawImage(grain, x, y);
  g.restore();
}

window.init = async o => {
  opts = o;
  const j = async u => (await fetch(u)).json();
  [TW, TL, REC] = await Promise.all([j('/data/twins.json'), j('/build/timeline.json'), j(`${o.app}/rec.json`)]);
  hero = await load(`${o.app}/hero.png`);
  await Promise.all([document.fonts.load(`400 40px ${SERIF}`), document.fonts.load(`400 20px ${SANS}`), document.fonts.load(`300 40px ${MONO}`)]);
};

async function compose(P) {
  g.fillStyle = '#05080f';
  g.fillRect(0, 0, W, H);
  const appA = ease((P - FADE[0]) / (FADE[1] - FADE[0]));
  if (appA > 0) await drawApp(P, appA);
  if (appA < 1) await drawPlate(P, 1 - appA);
  if (P < MORPH[1]) {
    // vignette and titles belong to the 3D world
    const v = g.createRadialGradient(W / 2, H / 2, 520, W / 2, H / 2, 1180);
    v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, `rgba(0,0,0,${0.55 * (1 - ease((P - MORPH[0]) / 1))})`);
    g.fillStyle = v; g.fillRect(0, 0, W, H);
    twinsOverlay(P);
  }
  // bridge caption: from simulation to measured data
  const b = env(P, 16.3, 17.3, 0.35, 0.3);
  if (b > 0) {
    const sh = g.createLinearGradient(0, 740, 0, H);
    sh.addColorStop(0, 'rgba(4,8,16,0)'); sh.addColorStop(0.55, `rgba(4,8,16,${0.92 * b})`); sh.addColorStop(1, `rgba(4,8,16,${0.97 * b})`);
    g.fillStyle = sh; g.fillRect(0, 740, W, H - 740);
    headline(P, 16.35, 17.3, 'Now, measured data.', 990, 80);
    text('US EPA benzene extraction tests, in the working application', W / 2, 1036, { size: 22, color: C.teal, alpha: b });
  }
  payoff(P);
  if (P < 1.6) { g.fillStyle = `rgba(0,0,0,${1 - ease((P - 1.0) / 0.6)})`; g.fillRect(0, 0, W, H); }
}

const encode = n => { addGrain(n); return cv.toDataURL('image/jpeg', 0.96); };
window.seek = async (P, n) => { await compose(P); return encode(n); };

// ---------- the full film ----------
let FILM, CINE, cues;

const plateAt = T => {
  const k = FILM.twins;
  let i = 0;
  while (i < k.length - 2 && T > k[i + 1][0]) i++;
  return lerp(k[i][1], k[i + 1][1], clamp((T - k[i][0]) / (k[i + 1][0] - k[i][0])));
};

function coldOpen(T) {
  g.fillStyle = '#05080f'; g.fillRect(0, 0, W, H);
  const glow = g.createRadialGradient(W / 2, H + 180, 60, W / 2, H + 180, 1000);
  glow.addColorStop(0, 'rgba(255,110,50,0.22)'); glow.addColorStop(1, 'rgba(255,110,50,0)');
  g.fillStyle = glow; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 130; i++) {  // drifting embers, deterministic
    const r = k => { const v = Math.sin(i * 91.7 + k * 47.3) * 43758.5453; return v - Math.floor(v); };
    const life = (T * (0.035 + 0.05 * r(1)) + r(2)) % 1;
    const x = r(3) * W + Math.sin(T * (0.4 + r(4)) + i) * 26 + life * 60;
    const y = H + 20 - life * (H * (0.55 + 0.6 * r(5)));
    g.fillStyle = `rgba(255,${120 + Math.round(90 * r(6))},60,${(1 - life) * 0.75})`;
    g.beginPath(); g.arc(x, y, 0.8 + 2.2 * r(7) * (1 - life), 0, 7); g.fill();
  }
  const a = (s, e) => env(T, s, e, 0.9, 0.5);
  text('PARADISE, CALIFORNIA · AFTER THE 2018 CAMP FIRE', W / 2, 300, { size: 20, font: MONO, color: C.amber, track: 5, alpha: a(0.6, 10.7) });
  text('2,200', W / 2 - 60, 580, { size: 290, font: SERIF, alpha: a(1.6, 10.7) });
  text('µg/L', W / 2 + 320, 580, { size: 46, font: MONO, color: C.dim, align: 'left', alpha: a(1.6, 10.7) });
  text('benzene in one plastic water service line, about eleven weeks after the fire', W / 2, 668, { size: 34, alpha: a(3.4, 10.7) });
  text('federal drinking-water limit: 5 µg/L', W / 2, 742, { size: 34, color: C.coral, alpha: a(7.4, 10.7) });
  text('Draper et al. 2022', W / 2, 1020, { size: 17, font: MONO, color: C.faint, alpha: a(3.4, 10.7) });
}

async function closing(T) {
  g.fillStyle = '#05080f'; g.fillRect(0, 0, W, H);
  const k = ease((T - FILM.close_from) / (FILM.duration - FILM.close_from));
  g.save(); g.translate(W / 2, H / 2); g.scale(1.02 + 0.07 * k, 1.02 + 0.07 * k); g.translate(-W / 2, -H / 2);
  await drawPlate(FILM.close_plate, 1);
  g.restore();
  g.fillStyle = 'rgba(4,8,16,0.72)'; g.fillRect(0, 0, W, H);
  const a = s => env(T, s, FILM.duration - 0.1, 0.9, 0.7);
  text('PIPEMEMORY', W / 2, 390, { size: 24, font: MONO, color: C.teal, track: 12, alpha: a(FILM.close_from + 0.3) });
  text('The wildfire is gone,', W / 2, 520, { size: 108, font: SERIF, alpha: a(FILM.close_from + 0.6) });
  text('but the pipes remember.', W / 2, 640, { size: 108, font: SERIF, alpha: a(FILM.close_from + 1.6) });
  text('github.com/SahilGBhuva/pipememory', W / 2, 790, { size: 24, font: MONO, color: C.dim, alpha: a(FILM.close_from + 3) });
  text('Research prototype. It does not certify water as safe. Built with AI assistance.', W / 2, 1010, { size: 19, color: C.faint, alpha: a(FILM.close_from + 3) });
}

async function cinemaImage(slot, T) {
  const start = FILM.scene_durations.slice(0, slot.scene - 1).reduce((a, b) => a + b, 0);
  const local = Math.min(slot.offset + (T - slot.from) * slot.speed, FILM.scene_durations[slot.scene - 1] - 0.15);
  if (!CINE) return load(`${opts.stills}/scene${slot.scene}.jpg`);  // layout preview before the take exists
  const t = start + local;
  let lo = 0, hi = CINE.frames.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; CINE.frames[m].t <= t ? lo = m : hi = m - 1; }
  return load(`${opts.cinema}/rec/${CINE.frames[lo].name}`);
}

async function appScenes(T) {
  const i = Math.max(FILM.app.findIndex(s => T < s.to), 0);
  const slot = FILM.app[i];
  const fade = ease((T - slot.from) / (i === 0 ? 0.9 : 0.45));
  if (fade < 1) {
    if (i === 0) await compose(plateAt(slot.from));
    else g.drawImage(await cinemaImage(FILM.app[i - 1], slot.from), 0, 0, W, H);
  }
  const img = await cinemaImage(slot, T);
  const z = 1 + 0.03 * ease((T - slot.from) / (slot.to - slot.from));  // a slow push keeps held shots alive
  g.save(); g.globalAlpha = fade; g.translate(W / 2, H / 2); g.scale(z, z); g.drawImage(img, -W / 2, -H / 2, W, H); g.restore();
}

function subtitle(T) {
  const cue = cues.find(c => T >= c.from && T < c.to);
  if (!cue) return;
  g.save();
  g.font = `500 34px ${SANS}`;
  const words = cue.text.split(' '), lines = [''];
  for (const w of words) {
    const next = (lines.at(-1) + ' ' + w).trim();
    g.measureText(next).width > 1300 ? lines.push(w) : lines[lines.length - 1] = next;
  }
  lines.forEach((l, k) => {
    const y = H - 46 - (lines.length - 1 - k) * 50, w = g.measureText(l).width + 36;
    g.fillStyle = 'rgba(0,0,0,0.78)'; g.fillRect(W / 2 - w / 2, y - 36, w, 49);
    g.fillStyle = '#fff'; g.textAlign = 'center'; g.fillText(l, W / 2, y);
  });
  g.restore();
}

window.initFilm = async o => {
  await window.init(o);
  opts = o;
  FILM = await (await fetch('/film.json')).json();
  CINE = o.cinema ? await (await fetch(`${o.cinema}/rec.json`)).json() : null;
  const stamp = s => s.split(/[:,]/).map(Number).reduce((a, v, i) => a + v * [3600, 60, 1, 0.001][i], 0);
  cues = (await (await fetch('/narration/captions.srt')).text()).trim().split('\n\n').map(b => {
    const [, time, ...rest] = b.split('\n');
    const [from, to] = time.split(' --> ').map(stamp);
    return { from, to, text: rest.join(' ') };
  });
  return FILM.duration;
};

window.film = async (T, n) => {
  if (T < FILM.open_to) coldOpen(T);
  else if (T < FILM.app[0].from) await compose(plateAt(T));
  else if (T < FILM.close_from) await appScenes(T);
  else await closing(T);
  // soft dips between the three acts
  for (const cut of [FILM.open_to, FILM.close_from]) {
    const d = 1 - clamp(Math.abs(T - cut) / 0.4);
    if (d > 0) { g.fillStyle = `rgba(0,0,0,${d})`; g.fillRect(0, 0, W, H); }
  }
  if (opts.subs) subtitle(T);
  return encode(n);
};
