// Records the real app. Nothing is mocked: the script sets the app's own view state through its
// public window.PM handle, clicks the app's own "reveal" button, and saves what Chrome paints.
// usage: node capture/app_capture.mjs http://localhost:8765/ build/app [--hist 2]
//   hero.png    1920x1080 CSS at 3x (for the match-cut zoom)
//   rec/*.jpg   screencast of the reveal interaction, with timestamps in rec.json
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const [url, out] = process.argv.slice(2);
fs.mkdirSync(`${out}/rec`, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--enable-gpu', '--hide-scrollbars'] });

async function open(scale) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: scale });
  await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 });
  await page.waitForFunction(() => window.PM && document.querySelector('[data-reveal]'), null, { timeout: 90000 });
  await page.waitForTimeout(4000);
  await page.evaluate(() => { window.PM.selectHist(2); window.PM.setFrame(1e9); });
  await page.waitForTimeout(2500);
  return page;
}

const hero = await open(3);
await hero.screenshot({ path: `${out}/hero.png` });
await hero.close();

// one continuous take: pipe view -> scroll to the optimizer -> click the app's reveal button
const page = await open(2);
const cdp = await page.context().newCDPSession(page);
const frames = [], mouse = [];
let t0 = null;
const now = () => (t0 === null ? 0 : Date.now() / 1000 - t0);
cdp.on('Page.screencastFrame', async f => {
  t0 ??= f.metadata.timestamp;
  const name = `f${String(frames.length).padStart(5, '0')}.jpg`;
  frames.push({ name, t: f.metadata.timestamp - t0 });
  fs.writeFileSync(`${out}/rec/${name}`, Buffer.from(f.data, 'base64'));
  await cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
});
await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 93, maxWidth: 3840, maxHeight: 2160, everyNthFrame: 1 });
await page.waitForTimeout(500);
const scrollAt = now();
await page.evaluate(() => document.getElementById('ch-4').scrollIntoView({ behavior: 'smooth', block: 'start' }));
await page.waitForTimeout(1300);
const button = await page.$('#plan [data-reveal]');
const box = await button.boundingBox();
const label = (await button.innerText()).trim();
const from = { x: box.x - 260, y: box.y + 190 }, to = { x: box.x + box.width / 2, y: box.y + box.height / 2 + 3 };
for (let i = 0; i <= 30; i++) {
  const k = i / 30, e = k * k * (3 - 2 * k);
  const x = from.x + (to.x - from.x) * e, y = from.y + (to.y - from.y) * e;
  await page.mouse.move(x, y);
  mouse.push({ t: now(), x, y });
  await page.waitForTimeout(16);
}
await page.waitForTimeout(250);
const clickedAt = now();
await button.click();
await page.waitForTimeout(4500);
await cdp.send('Page.stopScreencast');
await page.screenshot({ path: `${out}/after.png` });
const result = await page.evaluate(() => document.getElementById('reveal-out')?.innerText ?? '');
const resultBox = await page.evaluate(() => { const r = document.getElementById('reveal-out').getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; });
fs.writeFileSync(`${out}/rec.json`, JSON.stringify({ url, label, result, button: box, resultBox, scrollAt, clickedAt, mouse, frames }, null, 1));
console.log({ label, result: result.slice(0, 600), frames: frames.length, clickedAt });
await browser.close();
