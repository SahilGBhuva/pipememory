// One continuous, genuine session with the live app: real clicks on its real controls, on EPA lab data.
//   node workflow_record.mjs https://pipememory.vercel.app/ ../build/walk
// Saves 3840x2160 screencast frames plus the pointer path, clicks, camera targets, captions,
// the text the app printed and the plan file it exported. The edit adds nothing the app did not show.
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const [url, dir] = process.argv.slice(2);
if (fs.existsSync(`${dir}/rec.json`)) throw new Error(`${dir} already holds a take; choose a new folder`);
fs.mkdirSync(`${dir}/rec`, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-gpu', '--use-angle=metal', '--hide-scrollbars'] });
const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, acceptDownloads: true });
const page = await context.newPage();
const errors = [];
page.on('pageerror', e => errors.push(e.message));

// warm the server so no click waits on a cold start
await page.goto(new URL('/app', url).href, { waitUntil: 'networkidle', timeout: 90000 });
await page.waitForTimeout(3000);
await context.clearCookies();
await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 });
await page.waitForTimeout(2500);

const frames = [], mouse = [], clicks = [], camera = [], captions = [], texts = {};
let t0 = null;
const now = () => Date.now() / 1000 - t0;
const until = t => page.waitForTimeout(Math.max(0, (t - now()) * 1000));
const cdp = await context.newCDPSession(page);
cdp.on('Page.screencastFrame', async ({ data, sessionId, metadata }) => {
  if (t0 !== null) {
    const name = `${String(frames.length).padStart(5, '0')}.jpg`;
    fs.writeFileSync(`${dir}/rec/${name}`, Buffer.from(data, 'base64'));
    frames.push({ name, t: metadata.timestamp - t0 });
  }
  await cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});

let pos = { x: 1250, y: 780 };
async function glide(to, dur = 1.1) {
  const from = pos, start = now();
  for (;;) {
    const k = Math.min((now() - start) / dur, 1), e = k * k * k * (k * (6 * k - 15) + 10);
    pos = { x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e };
    await page.mouse.move(pos.x, pos.y);
    mouse.push({ t: now(), ...pos });
    if (k === 1) return;
    await page.waitForTimeout(16);
  }
}
async function click(loc, at) {
  const b = await loc.boundingBox();
  if (!b) throw new Error('not on screen: ' + loc);
  const dx = Math.min(b.width / 2, 140), dy = b.height / 2;
  await until(at - 1.6);
  await glide({ x: b.x + dx, y: b.y + dy });
  await until(at);
  clicks.push({ t: now(), ...pos });
  await loc.click({ position: { x: dx, y: dy } });
}
// camera: a region of the page, given as left, top and width; the edit keeps the 1920:950 shape
const look = (x, y, w, t = now()) => camera.push({ t, x, y, w });
const say = (step, text) => captions.push({ t: now(), step, text });
const callouts = [], notes = [], marks = {};
const big = (head, sub) => callouts.push({ t: now(), head, sub });
const note = text => notes.push({ t: now(), text });
const chapter = n => page.evaluate(i => document.getElementById(`ch-${i}`).scrollIntoView({ behavior: 'smooth', block: 'start' }), n);
const box = async sel => {
  const b = await page.locator(sel).first().boundingBox();
  if (!b) throw new Error('missing ' + sel);
  return b;
};

await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 3840, maxHeight: 2160, everyNthFrame: 1 });
t0 = Date.now() / 1000;
mouse.push({ t: 0, ...pos });
look(0, 0, 1920);
say(0, 'The working tool, open to anyone at pipememory.vercel.app');
await page.mouse.move(pos.x, pos.y);
await page.evaluate(() => window.scrollBy(0, 1));  // one repaint, so the screencast has a first frame

await click(page.getByText('Open the EPA investigation').first(), 3.0);
const explore = page.getByText(/^Explore (on my own|the EPA example)$/).first();
await explore.waitFor({ state: 'visible', timeout: 4000 });
await page.waitForTimeout(300);
const ready = now();  // the app has loaded; the edit fades across the load
look(50, 255, 1280);  // the welcome card says what the tool is for
await click(explore, Math.max(5.8, ready + 1.0));

// 1. the data
look(0, 0, 1920);
await until(6.6);
say(1, 'EPA sampled this pipe daily. The tool sees four results; the rest stay hidden');
await chapter(2);
await until(8.0);
const table = await box('#ch-2 .scroll-table');
look(table.x - 300, table.y - 110, 800);
big('49.6 → 11.6 mg/L', 'FOUR REAL EPA RESULTS · A LAB SOAK, FAR ABOVE FIELD LEVELS');
await glide({ x: table.x + 230, y: table.y + 120 });

// 2. many histories, so a range
await until(11.4);
big(null);
say(2, 'Very different pasts fit those same four results');
look(0, 0, 1920);
await chapter(3);
await page.waitForTimeout(400);
// the chapter text grew in the plain-English pass: bring the history list itself into the frame
await page.locator('#hist-list').evaluate(e => scrollBy({ top: e.getBoundingClientRect().y - 520, behavior: 'smooth' }));
await until(13.0);
look(1060, 440, 860);  // the list names each history: how strong, for how long
big('7.8 to 48 days', 'PASTS THAT FIT · THE TRUE LAB SOAK WAS 14 DAYS');
await click(page.locator('#hist-list .hist').nth(3), 14.4);
await click(page.locator('#hist-list .hist').nth(0), 16.4);
await until(16.8);
big(null);
say(2, 'So the forecast is a range, not a single number');
look(0, 430, 1320);
big('1.6 – 5.6 mg/L', 'DAY-27 FORECAST · 90% RANGE · SIMULATED');
await glide({ x: 1330, y: 760 });

// 3. the recommendation
await until(19.8);
big(null);
say(3, 'With three lab tests to spend, it picks which stored sample to analyse');
look(0, 0, 1920);
await chapter(4);
await until(21.4);
const bars = await box('#cand-svg');
look(bars.x - 120, bars.y - 120, 760);
await glide({ x: bars.x + 40, y: bars.y + bars.height + 70 });  // off the bars, so no tooltip covers them
await until(23.4);
const step = await box('#plan .step');
look(step.x - 250, step.y - 90, 760);
big('Next: day 20', 'EXPECTED TO NARROW THE RANGE MOST');
await glide({ x: step.x + 300, y: step.y + 40 });
texts.recommendation = await page.locator('#plan .step').first().innerText();

// 4. reveal the measured value
await until(26.2);
big(null);
say(4, 'Reveal the real EPA result for day 20, and update');
const button = await box('#plan [data-reveal]');
look(button.x - 300, button.y - 250, 820);
await click(page.locator('#plan [data-reveal]').first(), 28.0);
await until(29.4);
const before = await box('#reveal-out');
look(before.x - 260, 430 - 130, 760);
await page.locator('#reveal-out').evaluate(e => scrollBy({ top: e.getBoundingClientRect().y - 430, behavior: 'smooth' }));
await until(30.6);
const out = await box('#reveal-out');
texts.result = await page.locator('#reveal-out').innerText();
big('Measured 5.05 mg/L', 'DAY-27 RANGE 1.6 – 5.6 → 3.0 – 5.0 MG/L');
await glide({ x: out.x + 330, y: out.y + 90 });
// the app jump-scrolls after the reveal; the film cross-fades over it (rec.gaps, set after recording from the frame differences: [[28.2, 30.0]] in this take)
await page.waitForTimeout(1500);
big('Hidden day 27: 3.2 mg/L', 'EPA’S HELD-OUT RESULT · INSIDE THE NEW RANGE');

// 5. the plan
await until(35.8);
big(null);
say(5, 'Download a plan, with its limits written into it');
look(0, 0, 1920);
const download = page.waitForEvent('download', { timeout: 30000 });
await click(page.locator('#btn-export'), 37.0);
await (await download).saveAs(`${dir}/plan.md`);
marks.planOn = now() + 1.0;
await until(41.4);
marks.planOff = now();

// 6. your own data
say(6, 'Or load your own lab results, and get a test plan for your pipe');
const custom = page.locator('#mode-custom');
const bring = (sel, y) => page.locator(sel).evaluate((e, y) => scrollBy({ top: e.getBoundingClientRect().y - y, behavior: 'smooth' }), y);
await click(custom, 42.4);
await page.waitForTimeout(500);
await bring('#cu-preset', 330);
await until(43.8);
const preset = await box('#cu-preset');
look(preset.x - 330, preset.y - 200, 900);  // pipe size: radius and wall fill in
await glide({ x: preset.x + 160, y: preset.y + preset.height / 2 });
await page.selectOption('#cu-preset', { index: 2 });  // a measured EPA pipe size: HDPE A 3/4 in
// the app's own CSV template (its rows are labelled placeholders), fetched from the app itself
fs.writeFileSync(`${dir}/template.csv`, await (await page.request.get(new URL('/api/custom/template.csv', url).href)).text());
await until(45.4);
await bring('#cu-import', 330);
await until(46.2);
const imp = await box('#cu-import');
look(imp.x - 330, imp.y - 120, 900);  // the import button and the table it fills
note('EXAMPLE FILE: THE APP’S OWN TEMPLATE · PLACEHOLDER VALUES, NOT REAL DATA');
const chooser = page.waitForEvent('filechooser', { timeout: 30000 });
await click(page.locator('#cu-import'), 47.0);
await (await chooser).setFiles(`${dir}/template.csv`);
await until(48.4);
await bring('#cu-flushlog', 560);
await until(49.2);
const fl = await box('#cu-flushlog');
look(fl.x - 120, fl.y - 260, 900);
await click(page.locator('#cu-flushlog'), 49.8);
await click(page.locator('#cu-run'), 51.0);
await page.waitForSelector('#cu-status .cu-result', { timeout: 60000 });
texts.custom = await page.locator('#cu-status').innerText();
await chapter(4);  // the computed wall on the left, the recommended tests for this pipe on the right
look(0, 0, 1920);
big('A plan for your pipe', 'RECOMMENDED TESTS, COMPUTED FROM THE FILE · SIMULATED');
await glide({ x: 700, y: 420 });
await until(now() + 1.4);
await cdp.send('Page.stopScreencast');

const plan = fs.readFileSync(`${dir}/plan.md`, 'utf8');
fs.writeFileSync(`${dir}/rec.json`, JSON.stringify({ url, ready, marks, callouts, notes, texts, plan, errors, camera, captions, clicks, mouse, frames }));
const gaps = frames.slice(1).map((f, i) => f.t - frames[i].t);
console.log(`${frames.length} frames, ${frames.at(-1).t.toFixed(1)} s, first ${frames[0].t.toFixed(2)} s, longest gap ${Math.max(...gaps).toFixed(2)} s, errors ${errors.length}`);
console.log(texts.recommendation.split('\n').slice(0, 2).join(' | '));
console.log(texts.result);
console.log(texts.custom);
await browser.close();
