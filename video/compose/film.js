// The full film: cold open, twin pipes (comp.js), one clicked software workflow, results, limits, close.
// Numbers on the software overlays are parsed from the recording or read from data files.

let FILM, TAKE, BENCH, SCI, PLAN, cues;
const APPBG = '#0a1224';
const held = document.createElement('canvas'); held.width = W; held.height = H;

const plateAt = T => {
  const k = FILM.twins;
  let i = 0;
  while (i < k.length - 2 && T > k[i + 1][0]) i++;
  return lerp(k[i][1], k[i + 1][1], clamp((T - k[i][0]) / (k[i + 1][0] - k[i][0])));
};

const fill = c => { g.fillStyle = c; g.fillRect(0, 0, W, H); };

function card(x, y, w, h, alpha, edge = 'rgba(120,150,190,.35)') {
  if (alpha <= 0) return;
  g.save(); g.globalAlpha = alpha;
  g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 40; g.shadowOffsetY = 12;
  g.fillStyle = 'rgba(7,12,24,.95)';
  g.beginPath(); g.roundRect(x, y, w, h, 14); g.fill();
  g.shadowColor = 'transparent'; g.strokeStyle = edge; g.lineWidth = 1.5; g.stroke();
  g.restore();
}

// ---------- act 1 ----------
function coldOpen(T) {
  fill('#05080f');
  const glow = g.createRadialGradient(W / 2, H + 180, 60, W / 2, H + 180, 1000);
  glow.addColorStop(0, 'rgba(255,110,50,0.22)'); glow.addColorStop(1, 'rgba(255,110,50,0)');
  fill(glow);
  for (let i = 0; i < 130; i++) {  // drifting embers, deterministic
    const r = k => { const v = Math.sin(i * 91.7 + k * 47.3) * 43758.5453; return v - Math.floor(v); };
    const life = (T * (0.035 + 0.05 * r(1)) + r(2)) % 1;
    g.fillStyle = `rgba(255,${120 + Math.round(90 * r(6))},60,${(1 - life) * 0.75})`;
    g.beginPath();
    g.arc(r(3) * W + Math.sin(T * (0.4 + r(4)) + i) * 26 + life * 60, H + 20 - life * H * (0.55 + 0.6 * r(5)), 0.8 + 2.2 * r(7) * (1 - life), 0, 7);
    g.fill();
  }
  const a = s => env(T, s, FILM.open_to - 0.1, 0.8, 0.5);
  text('PARADISE, CALIFORNIA · AFTER THE 2018 CAMP FIRE', W / 2, 300, { size: 20, font: MONO, color: C.amber, track: 5, alpha: a(0.4) });
  text('2,200', W / 2 - 60, 580, { size: 290, font: SERIF, alpha: a(1.0) });
  text('µg/L', W / 2 + 320, 580, { size: 46, font: MONO, color: C.dim, align: 'left', alpha: a(1.0) });
  text('benzene in one plastic water service line, about eleven weeks after the fire', W / 2, 668, { size: 34, alpha: a(2.2) });
  text('federal drinking-water limit: 5 µg/L', W / 2, 742, { size: 34, color: C.coral, alpha: a(5.2) });
  text('Draper et al. 2022', W / 2, 1020, { size: 17, font: MONO, color: C.faint, alpha: a(2.2) });
}

// ---------- act 3: the working application ----------
const takeFrame = t => {
  let lo = 0, hi = TAKE.frames.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; TAKE.frames[m].t <= t ? lo = m : hi = m - 1; }
  return load(`${opts.take}/rec/${TAKE.frames[lo].name}`);
};

// a 16:9 window (in page pixels) that frames a target and keeps it clear of the subtitles
function frameFor([, x, y, w]) {
  const h = w * 9 / 16;
  return { x: Math.min(Math.max(x, 0), W - w), y: Math.min(Math.max(y, -60), H - h + 170), w };
}
function cameraAt(t) {
  const keys = FILM.camera;
  let i = 0;
  while (i < keys.length - 1 && t >= keys[i + 1][0]) i++;
  const now = frameFor(keys[i]);
  if (i === 0) return now;
  const prev = frameFor(keys[i - 1]), k = ease((t - keys[i][0]) / 1.1);
  const w = Math.exp(lerp(Math.log(prev.w), Math.log(now.w), k));
  return { x: lerp(prev.x, now.x, k), y: lerp(prev.y, now.y, k), w };
}

const STEPS = [['Input', 0], ['Analysis', 9.4], ['Forecast', 18.4], ['Next test', 26.4], ['Update', 37.6]];
const CALLOUTS = [
  [1.2, 9.0, 'Enter a lab result. The model recalculates.'],
  [10.2, 18.0, 'Very different pasts can fit the same data.'],
  [19.2, 26.0, 'So the forecast is a range, not one number.'],
  [27.4, 37.2, 'Which stored sample should the lab test next?'],
  [38.0, 41.8, 'Reveal the real lab result.'],
  [48.0, 52.8, 'Check it against results the model never saw.'],
  [53.8, 60.0, 'Take the plan with you.'],
];

function rail(t) {
  let active = 0;
  STEPS.forEach(([, at], i) => { if (t >= at) active = i; });
  g.save();
  g.fillStyle = 'rgba(5,9,18,.96)'; g.beginPath(); g.roundRect(16, 10, 905, 58, 12); g.fill();
  g.restore();
  let x = 40;
  STEPS.forEach(([name], i) => {
    const on = i === active, done = i < active;
    g.fillStyle = on ? C.teal : done ? 'rgba(79,209,193,.35)' : 'rgba(147,161,184,.2)';
    g.beginPath(); g.arc(x + 14, 39, 14, 0, 7); g.fill();
    text(String(i + 1), x + 14, 45, { size: 17, weight: 600, color: on ? '#04121a' : C.ink });
    text(name, x + 38, 47, { size: 23, weight: on ? 600 : 400, color: on ? C.ink : C.dim, align: 'left' });
    g.font = `${on ? 600 : 400} 23px ${SANS}`;
    x += 38 + g.measureText(name).width + 34;
  });
}

function callout(t) {
  for (const [a, b, str] of CALLOUTS) {
    const al = env(t, a, b, 0.35, 0.3);
    if (al <= 0) continue;
    g.font = `400 40px ${SERIF}`;
    card(16, 80, g.measureText(str).width + 48, 62, al, C.teal + '88');
    text(str, 40, 123, { size: 40, font: SERIF, align: 'left', alpha: al });
  }
}

function bigResults(t) {
  const m = TAKE.result.match(/day (\d+) = ([\d.]+) mg\/L[\s\S]*?forecast: (\S+) → (\S+) mg\/L[\s\S]*?measurement: day (\d+) → day (\d+)/);
  if (!m) throw new Error('unexpected result text: ' + TAKE.result);
  const [, day, value, before, after, pick, next] = m;
  const L = { align: 'left' };
  let a = env(t, 20.4, 26.2);  // forecast
  if (a > 0) {
    card(90, 230, 760, 250, a);
    text('FORECAST FOR DAY 27 · SIMULATED', 130, 290, { ...L, size: 20, font: MONO, color: C.amber, track: 3, alpha: a });
    text(`${before} mg/L`, 130, 385, { ...L, size: 84, font: MONO, weight: 300, alpha: a });
    text('benzene in the water, 90% range, before the next lab test', 130, 440, { ...L, size: 24, color: C.dim, alpha: a });
  }
  a = env(t, 29.6, 33.4);  // recommendation
  if (a > 0) {
    card(90, 230, 760, 250, a, C.teal);
    text('RECOMMENDED NEXT LAB TEST', 130, 290, { ...L, size: 20, font: MONO, color: C.teal, track: 3, alpha: a });
    text(`The day-${pick} sample`, 130, 385, { ...L, size: 84, font: SERIF, alpha: a });
    text('expected to narrow the forecast the most', 130, 440, { ...L, size: 26, color: C.dim, alpha: a });
  }
  a = env(t, 43.0, 47.4);  // update
  if (a > 0) {
    card(90, 180, 900, 440, a, C.teal);
    text(`MEASURED IN EPA’S LAB · DAY ${day} = ${value} mg/L`, 130, 242, { ...L, size: 20, font: MONO, color: C.teal, track: 2, alpha: a });
    text('Forecast range for day 27', 130, 310, { ...L, size: 26, color: C.dim, alpha: a });
    text(before, 130, 386, { ...L, size: 60, font: MONO, weight: 300, color: C.faint, alpha: a });
    text('→  ' + after, 500, 386, { ...L, size: 60, font: MONO, color: C.amber, alpha: a });
    text('Recommended next test', 130, 476, { ...L, size: 26, color: C.dim, alpha: a });
    text(`day ${pick}  →  day ${next}`, 130, 556, { ...L, size: 60, font: MONO, alpha: a });
  }
  a = env(t, 50.4, 53.4);  // check against the held-out target
  if (a > 0) {
    card(90, 200, 800, 250, a, C.teal);
    text('DAY 27 · MEASURED, NEVER GIVEN TO THE MODEL', 130, 262, { ...L, size: 20, font: MONO, color: C.teal, track: 2, alpha: a });
    text(`${SCI.replay.measured_target.toFixed(2)} mg/L`, 130, 356, { ...L, size: 84, font: MONO, weight: 300, alpha: a });
    text(`inside the forecast range of ${after}`, 130, 412, { ...L, size: 28, color: C.dim, alpha: a });
  }
}

// the plan file the app actually exported, shown as a sheet
function planSheet(t) {
  const a = ease((t - 56.0) / 0.6);
  if (a <= 0) return;
  const x = 1010 + (1 - a) * 60, y = 120;
  g.save(); g.globalAlpha = a;
  g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 50;
  g.fillStyle = '#f4f6fa'; g.beginPath(); g.roundRect(x, y, 840, 800, 10); g.fill();
  g.restore();
  g.save(); g.globalAlpha = a; g.textAlign = 'left'; g.textBaseline = 'alphabetic';
  g.font = `400 18px ${MONO}`; g.fillStyle = '#5d6b84';
  let line = y + 56;
  g.fillText('pipememory_investigation_plan.md', x + 40, line);
  line += 14;
  for (const raw of PLAN.split('\n')) {
    const s = raw.replace(/\*\*|_/g, '').replace(/^>\s*/, '').trim();
    if (!s || /^\|?-{3}/.test(s) || s.startsWith('Generated')) continue;
    const head = raw.startsWith('#'), body = head ? s.replace(/^#+\s*/, '') : s;
    g.font = head ? `400 ${raw.startsWith('##') ? 34 : 40}px ${SERIF}` : `400 19px ${SANS}`;
    g.fillStyle = '#111a2e';
    const rows = [''];
    for (const word of body.replace(/\|/g, '   ').split(' ')) {
      const next = rows.at(-1) ? rows.at(-1) + ' ' + word : word;
      g.measureText(next).width > 760 ? rows.push(word) : rows[rows.length - 1] = next;
    }
    for (const r of rows) {
      line += head ? 48 : 30;
      if (line > y + 770) break;
      g.fillText(r, x + 40, line);
    }
  }
  g.restore();
}

async function workflow(t) {
  const img = await takeFrame(t), cam = cameraAt(t), z = W / cam.w;
  fill(APPBG);
  g.save();
  g.imageSmoothingQuality = 'high';
  g.drawImage(img, -cam.x * z, -cam.y * z, W * z, H * z);
  g.restore();
  // pointer and click ripples, on the path the script really moved
  let m = TAKE.mouse[0];
  for (const s of TAKE.mouse) { if (s.t > t) break; m = s; }
  if (TAKE.clicks.some(c => t > c.t - 1.3 && t < c.t + 0.9)) {
    const x = (m.x - cam.x) * z, y = (m.y - cam.y) * z;
    for (const c of TAKE.clicks) {
      const d = t - c.t;
      if (d > 0 && d < 0.6) {
        g.strokeStyle = C.teal; g.lineWidth = 5 * (1 - d / 0.6);
        g.beginPath(); g.arc(x, y, 12 + d * 110, 0, 7); g.stroke();
      }
    }
    g.save(); g.translate(x, y); g.scale(1.9, 1.9);
    g.fillStyle = '#fff'; g.strokeStyle = '#000'; g.lineWidth = 1.2; g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 8;
    g.beginPath(); g.moveTo(0, 0); g.lineTo(0, 19); g.lineTo(4.6, 14.6); g.lineTo(7.8, 21.6); g.lineTo(11, 20.1); g.lineTo(7.9, 13.3); g.lineTo(14, 13.2); g.closePath();
    g.fill(); g.stroke(); g.restore();
  }
  bigResults(t);
  planSheet(t);
  rail(t);
  callout(t);
}

// ---------- results, limits, close ----------
function results(T, from) {
  fill('#070c18');
  const t = T - from, a = d => ease((t - d) / 0.5);
  text('DOES IT CHOOSE BETTER TESTS?   SIMULATED PIPES', W / 2, 150, { size: 22, font: MONO, color: C.violet, track: 4, alpha: a(0) });
  text('Each square is one of twelve test setups.', W / 2, 222, { size: 44, font: SERIF, alpha: a(0.1) });
  BENCH.rows.forEach((row, i) => {
    const y = 350 + i * 180, d = 0.3 + i * 1.3, al = a(d);
    if (al <= 0) return;
    text(row.vs, 180, y + 6, { size: 36, align: 'left', alpha: al });
    text(row.note, 180, y + 44, { size: 22, color: C.dim, align: 'left', alpha: al });
    const marks = [...Array(row.w).fill(C.teal), ...Array(row.t).fill('#4a5670'), ...Array(row.l).fill(C.coral)];
    marks.forEach((col, k) => {
      g.save(); g.globalAlpha = ease((t - d - k * 0.04) / 0.3);
      g.fillStyle = col; g.beginPath(); g.roundRect(830 + k * 66, y - 30, 56, 56, 8); g.fill(); g.restore();
    });
    text(`${row.w} better · ${row.t} tied · ${row.l} worse`, 830, y + 62, { size: 22, font: MONO, color: C.dim, align: 'left', alpha: al });
  });
  [['better', C.teal], ['tied', '#4a5670'], ['worse', C.coral]].forEach(([name, col], i) => {
    g.save(); g.globalAlpha = a(0.3); g.fillStyle = col; g.fillRect(700 + i * 200, 880, 22, 22); g.restore();
    text(name, 732 + i * 200, 899, { size: 24, color: C.dim, align: 'left', alpha: a(0.3) });
  });
}

function limits(T, from) {
  fill('#070c18');
  const t = T - from, a = d => ease((t - d) / 0.5);
  text('A research prototype', W / 2, 260, { size: 100, font: SERIF, alpha: a(0) });
  [['Covers', 'Benzene, polyethylene pipe, water standing still'],
   ['Checked against', 'EPA laboratory data only, not field data'],
   ['Never', 'Certifies water as safe or replaces required testing']].forEach(([k, v], i) => {
    const y = 470 + i * 150, al = a(0.5 + i * 0.9);
    text(k.toUpperCase(), 560, y, { size: 22, font: MONO, color: i === 2 ? C.coral : C.teal, track: 3, align: 'right', alpha: al });
    text(v, 610, y + 4, { size: 40, align: 'left', alpha: al });
  });
}

async function closing(T) {
  fill('#05080f');
  const k = ease((T - FILM.close_from) / (FILM.duration - FILM.close_from));
  g.save(); g.translate(W / 2, H / 2); g.scale(1.02 + 0.07 * k, 1.02 + 0.07 * k); g.translate(-W / 2, -H / 2);
  await drawPlate(FILM.close_plate, 1);
  g.restore();
  fill('rgba(4,8,16,0.74)');
  const s = FILM.close_from, a = d => env(T, s + d, FILM.duration - 0.1, 0.9, 0.7);
  text('PIPEMEMORY', W / 2, 390, { size: 24, font: MONO, color: C.teal, track: 12, alpha: a(0.2) });
  text('The wildfire is gone,', W / 2, 520, { size: 108, font: SERIF, alpha: a(0.4) });
  text('but the pipes remember.', W / 2, 640, { size: 108, font: SERIF, alpha: a(1.2) });
  text('github.com/SahilGBhuva/pipememory', W / 2, 790, { size: 24, font: MONO, color: C.dim, alpha: a(2.2) });
  text('Research prototype. It does not certify water as safe. Built with AI assistance.', W / 2, 960, { size: 19, color: C.faint, alpha: a(2.2) });
}

function subtitle(T) {
  const cue = cues.find(c => T >= c.from && T < c.to);
  if (!cue) return;
  g.save();
  g.font = `500 34px ${SANS}`;
  const lines = [''];
  for (const w of cue.text.split(' ')) {
    const next = (lines.at(-1) + ' ' + w).trim();
    g.measureText(next).width > 1300 ? lines.push(w) : lines[lines.length - 1] = next;
  }
  lines.forEach((l, k) => {
    const y = H - 34 - (lines.length - 1 - k) * 48, w = g.measureText(l).width + 36;
    g.fillStyle = 'rgba(0,0,0,0.82)'; g.fillRect(W / 2 - w / 2, y - 35, w, 47);
    g.fillStyle = '#fff'; g.textAlign = 'center'; g.fillText(l, W / 2, y);
  });
  g.restore();
}

window.initFilm = async o => {
  await window.init(o);
  opts = o;
  const j = async u => (await fetch(u)).json();
  [FILM, BENCH, SCI, TAKE] = await Promise.all([j('/film.json'), j('/data/benchmark_v2.json'), j('/data/science.json'), j(`${o.take}/rec.json`)]);
  PLAN = await (await fetch(`${o.take}/plan.md`)).text();
  const stamp = s => s.split(/[:,]/).map(Number).reduce((a, v, i) => a + v * [3600, 60, 1, 0.001][i], 0);
  cues = (await (await fetch('/narration/captions.srt')).text()).trim().split('\n\n').map(b => {
    const [, time, ...rest] = b.split('\n');
    const [from, to] = time.split(' --> ').map(stamp);
    return { from, to, text: rest.join(' ') };
  });
  // the match cut lands on the first frame of the take, so the pipes become the app being demonstrated
  hero = await takeFrame(0);
  REC0.at = 1e9;
  return FILM.duration;
};

window.film = async (T, n) => {
  const wf = FILM.workflow, resultsTo = FILM.results_to;
  if (T < FILM.open_to) coldOpen(T);
  else if (T < wf.from) await compose(plateAt(T));
  else if (T < wf.to) {
    const fade = ease((T - wf.from) / 0.8);
    if (fade < 1) {
      await compose(plateAt(wf.from));
      held.getContext('2d').drawImage(cv, 0, 0);
    }
    await workflow(T - wf.from);
    if (fade < 1) { g.save(); g.globalAlpha = 1 - fade; g.drawImage(held, 0, 0); g.restore(); }
  } else if (T < resultsTo) results(T, wf.to);
  else if (T < FILM.close_from) limits(T, resultsTo);
  else await closing(T);
  // soft dips between acts
  for (const cut of [FILM.open_to, wf.to, resultsTo, FILM.close_from]) {
    const d = 1 - clamp(Math.abs(T - cut) / 0.3);
    if (d > 0) fill(`rgba(0,0,0,${d})`);
  }
  if (opts.subs) subtitle(T);
  return encode(n);
};
