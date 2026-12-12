// One continuous, genuine session with the app: real clicks on its real controls, on EPA lab data.
//   node workflow_record.mjs http://localhost:8010/ ../build/workflow
// Saves 3840x2160 screencast frames, the pointer path, the clicks, the camera targets the edit
// uses, the text the app printed, and the plan file the app exported.
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const [url, dir] = process.argv.slice(2);
if (fs.existsSync(`${dir}/rec.json`)) throw new Error(`${dir} already holds a take; choose a new folder`);
fs.mkdirSync(`${dir}/rec`, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-gpu', '--use-angle=metal', '--hide-scrollbars'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, acceptDownloads: true });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 });
await page.waitForFunction(() => window.PM && document.querySelector('[data-reveal]'), null, { timeout: 90000 });

// the app greets first-time visitors with an intro card; close it with its own button
const explore = page.locator('[data-intro="explore"]');
if (await explore.count()) { await explore.click(); await page.waitForTimeout(800); }

// starting state: three lab results entered, so that entering the fourth happens on camera
const chapter = n => page.evaluate(i => document.getElementById(`ch-${i}`).scrollIntoView({ behavior: 'smooth', block: 'start' }), n);
await chapter(2);
await page.waitForTimeout(1500);
await page.click('input[data-day="3"]');
await page.waitForTimeout(6000);
await chapter(2);
await page.waitForTimeout(1500);

const box = async sel => {
  const r = await page.locator(sel).first().boundingBox();
  if (!r) throw new Error('not on screen: ' + sel);
  return { x: r.x, y: r.y, w: r.width, h: r.height };
};
const WIDE = { x: 0, y: 0, w: 1920, h: 1080 };
const panel = (y, h) => ({ x: 1460, y, w: 460, h });

const frames = [], mouse = [], clicks = [], camera = [], marks = {};
let t0 = null;
const now = () => Date.now() / 1000 - t0;
const until = t => page.waitForTimeout(Math.max(0, (t - now()) * 1000));
const cdp = await page.context().newCDPSession(page);
cdp.on('Page.screencastFrame', async ({ data, sessionId, metadata }) => {
  if (t0 !== null) {
    const name = `${String(frames.length).padStart(5, '0')}.jpg`;
    fs.writeFileSync(`${dir}/rec/${name}`, Buffer.from(data, 'base64'));
    frames.push({ name, t: metadata.timestamp - t0 });
  }
  await cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});

let pos = { x: 1180, y: 620 };
async function glide(to, dur = 0.9) {
  const from = pos, start = now();
  for (;;) {
    const k = Math.min((now() - start) / dur, 1), e = k * k * (3 - 2 * k);
    pos = { x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e };
    await page.mouse.move(pos.x, pos.y);
    mouse.push({ t: now(), ...pos });
    if (k === 1) return;
    await page.waitForTimeout(16);
  }
}
async function click(target, at) {
  const loc = typeof target === 'string' ? page.locator(target).first() : target;
  const b = await loc.boundingBox();
  const dx = Math.min(b.width / 2, 130), dy = b.height / 2;
  await until(at - 1.0);
  await glide({ x: b.x + dx, y: b.y + dy }, 0.85);
  await until(at);
  clicks.push({ t: now(), ...pos });
  await loc.click({ position: { x: dx, y: dy } });
}
const look = (b, name) => camera.push({ t: now(), ...b, name });

await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: 3840, maxHeight: 2160, everyNthFrame: 1 });
t0 = Date.now() / 1000;
mouse.push({ t: 0, ...pos });
look(WIDE, 'wide');

// 1. input
await until(1.6);
look(panel(150, 760), 'input panel');
marks.input = 0;
await click('input[data-day="3"]', 4.6);

// 2. analysis: many histories fit
await until(9.4);
marks.analysis = now();
await chapter(3);
await until(10.6);
look(panel(52, 760), 'histories');
await until(12.4);
look(WIDE, 'wide');
await click(page.getByRole('button', { name: /History 1\b/ }), 13.4);
await click(page.getByRole('button', { name: /History 4\b/ }), 15.8);

// 3. forecast
await until(18.4);
marks.forecast = now();
look({ x: 700, y: 640, w: 780, h: 440 }, 'forecast');
await glide({ x: 1420, y: 760 }, 1.2);  // rest off the chart so no tooltip covers it

// 4. next measurement
await until(26.4);
marks.next = now();
await chapter(4);
look(WIDE, 'wide');
await until(28.2);
look(await box('#plan .step'), 'recommendation');
await glide({ x: 1660, y: 700 }, 1.2);
await until(33.0);
look(panel(150, 900), 'plan');

// 5. reveal the measured value and update
await until(37.6);
marks.update = now();
look(panel(300, 640), 'button');
await click('#plan [data-reveal]', 40.0);
await until(41.6);
await page.locator('#reveal-out .callout').scrollIntoViewIfNeeded();
await page.waitForTimeout(400);
look(await box('#reveal-out'), 'result');
const result = await page.locator('#reveal-out').innerText();

// check it against the value the model never saw
await until(47.0);
await chapter(2);
look(WIDE, 'wide');
await click('#show-hold', 49.0);
await until(49.8);
marks.check = now();
look({ x: 700, y: 640, w: 780, h: 440 }, 'held out');

// 6. export
await until(53.2);
look(WIDE, 'wide');
const download = page.waitForEvent('download', { timeout: 30000 });
await click('#btn-export', 54.8);
marks.export = now();
await (await download).saveAs(`${dir}/plan.md`);
await until(60.5);
await cdp.send('Page.stopScreencast');
fs.writeFileSync(`${dir}/rec.json`, JSON.stringify({ url, result, errors, marks, camera, clicks, mouse, frames }));
const gaps = frames.slice(1).map((f, i) => f.t - frames[i].t);
console.log(`${frames.length} frames, ${frames.at(-1).t.toFixed(1)} s, longest gap ${Math.max(...gaps).toFixed(2)} s, errors ${errors.length}`);
console.log(result);
console.log(Object.fromEntries(Object.entries(marks).map(([k, v]) => [k, +v.toFixed(1)])));
await browser.close();
