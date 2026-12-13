// Screenshot the real app at 1920x1080 and print where its main elements are.
// usage: node capture/probe.mjs http://localhost:8765/ OUTDIR
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const [url, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--enable-gpu'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
await page.goto(url, { waitUntil: 'networkidle', timeout: 90000 });
await page.waitForTimeout(9000);
await page.screenshot({ path: `${out}/top.png` });
for (const id of ['ch-3', 'ch-4']) {
  await page.evaluate(i => document.getElementById(i)?.scrollIntoView({ behavior: 'instant', block: 'start' }), id);
  await page.waitForTimeout(2500);
  await page.screenshot({ path: `${out}/${id}.png` });
}
const boxes = await page.evaluate(() => [...document.querySelectorAll('canvas, [id^=ch-], #plan, #play, #track, [data-reveal]')]
  .map(e => { const r = e.getBoundingClientRect(); return { id: e.id || e.tagName, cls: e.className?.toString().slice(0, 40), x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }; }));
console.log(JSON.stringify(boxes));
console.log('errors', errors.slice(0, 5));
await browser.close();
