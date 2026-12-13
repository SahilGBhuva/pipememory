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

await click(page.getByText('Open the EPA investigation').first(), 3.6);
const explore = page.getByText('Explore on my own').first();
await explore.waitFor({ state: 'visible', timeout: 4000 });
await page.waitForTimeout(300);
const ready = now();  // the app has loaded; the edit fades across the load
look(50, 255, 1280);  // the welcome card says what the tool is for
await click(explore, 6.9);

// 1. the data
look(0, 0, 1920);
await until(7.6);
say(1, 'Start with four real lab results from an EPA pipe experiment');
await chapter(2);
await until(9.0);
const table = await box('#ch-2 .scroll-table');
look(table.x - 300, table.y - 110, 800);
await glide({ x: table.x + 230, y: table.y + 120 });
await until(12.6);
look(0, 600, 960);  // the same four points on the chart
await glide({ x: 620, y: 700 });

// 2. many histories, so a range
await until(15.8);
say(2, 'Very different pasts fit those same four results');
look(0, 0, 1920);
await chapter(3);
await until(17.8);
look(1060, 380, 860);
await click(page.getByRole('button', { name: /History 2\b/ }).first(), 19.4);
await until(19.9);
look(0, 60, 1180);  // the pipe shows the history that is selected
await click(page.getByRole('button', { name: /History 4\b/ }).first(), 22.2);
await until(24.4);
say(2, 'So the forecast is a range, not a single number');
look(0, 430, 1320);
await glide({ x: 1330, y: 760 });

// 3. the recommendation
await until(28.2);
say(3, 'The tool picks which sample the lab should analyse next');
look(0, 0, 1920);
await chapter(4);
await until(30.4);
const step = await box('#plan .step');
look(step.x - 250, step.y - 90, 760);
await glide({ x: step.x + 300, y: step.y + 40 });
texts.recommendation = await page.locator('#plan .step').first().innerText();
await until(35.0);
look(1060, 420, 860);
await glide({ x: 1700, y: 700 });

// 4. reveal the measured value
await until(38.0);
say(4, 'Reveal that real EPA result, and everything updates');
const button = await box('#plan [data-reveal]');
look(button.x - 300, button.y - 250, 820);
await click(page.locator('#plan [data-reveal]').first(), 40.6);
await until(42.0);
const before = await box('#reveal-out');
look(before.x - 260, 430 - 130, 760);  // aim where the result will sit, and scroll it there at once
await page.locator('#reveal-out').evaluate(e => scrollBy({ top: e.getBoundingClientRect().y - 430, behavior: 'smooth' }));
await until(43.2);
const out = await box('#reveal-out');
texts.result = await page.locator('#reveal-out').innerText();
await glide({ x: out.x + 330, y: out.y + 90 });
await until(47.6);
say(4, 'The forecast range is now much narrower');

// 5. the plan
await until(50.6);
say(5, 'Download a plan, with its limits written into it');
look(0, 0, 1920);
const download = page.waitForEvent('download', { timeout: 30000 });
await click(page.locator('#btn-export'), 52.6);
await (await download).saveAs(`${dir}/plan.md`);
await until(60.6);
await cdp.send('Page.stopScreencast');

const plan = fs.readFileSync(`${dir}/plan.md`, 'utf8');
fs.writeFileSync(`${dir}/rec.json`, JSON.stringify({ url, ready, texts, plan, errors, camera, captions, clicks, mouse, frames }));
const gaps = frames.slice(1).map((f, i) => f.t - frames[i].t);
console.log(`${frames.length} frames, ${frames.at(-1).t.toFixed(1)} s, first ${frames[0].t.toFixed(2)} s, longest gap ${Math.max(...gaps).toFixed(2)} s, errors ${errors.length}`);
console.log(texts.recommendation.split('\n').slice(0, 2).join(' | '));
console.log(texts.result);
await browser.close();
