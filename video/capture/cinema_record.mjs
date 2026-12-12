// Record one real, live run of the app's cinema mode as timestamped frames.
//   node cinema_record.mjs "http://localhost:8010/?cinema&rec" ../build/cinema_rec
// Run it on an idle machine: a busy GPU drops screencast frames.
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const [url, dir] = process.argv.slice(2);
if (fs.existsSync(`${dir}/rec.json`)) throw new Error(`${dir} already holds a take; choose a new folder`);
fs.mkdirSync(`${dir}/rec`, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-gpu', '--use-angle=metal'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
await page.goto(url);
await page.waitForFunction(() => window.PMCinema?.ready === true, null, { timeout: 90000 });
const scenes = await page.evaluate(() => JSON.parse(JSON.stringify(window.PMCinema.scenes)));
const total = await page.evaluate(() => window.PMCinema.total);

const cdp = await page.context().newCDPSession(page);
const frames = [];
let t0 = null;
cdp.on('Page.screencastFrame', async ({ data, sessionId, metadata }) => {
  if (t0 !== null) {
    const name = `${String(frames.length).padStart(5, '0')}.jpg`;
    fs.writeFileSync(`${dir}/rec/${name}`, Buffer.from(data, 'base64'));
    frames.push({ name, t: metadata.timestamp - t0 });
  }
  await cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});
await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 94, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
await page.evaluate(() => { window.__done = false; addEventListener('pm:cinema-done', () => { window.__done = true; }, { once: true }); });
t0 = Date.now() / 1000;
await page.evaluate(() => { window.PMCinema.autoplay(); });
await page.waitForFunction(() => window.__done === true, null, { timeout: (total + 60) * 1000, polling: 250 });
await cdp.send('Page.stopScreencast');
fs.writeFileSync(`${dir}/rec.json`, JSON.stringify({ url, total, scenes, errors, frames }));
const gaps = frames.slice(1).map((f, i) => f.t - frames[i].t);
console.log(`${frames.length} frames over ${frames.at(-1)?.t.toFixed(1)} s, longest gap ${Math.max(...gaps).toFixed(2)} s, ${errors.length} page errors`);
await browser.close();
