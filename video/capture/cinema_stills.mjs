// One still per scene of the app's scripted cinema mode, so the edit can be planned against what it shows.
//   node cinema_stills.mjs "http://localhost:8010/?cinema&rec" ../build/cinema
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const [url, dir] = process.argv.slice(2);
fs.mkdirSync(dir, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-gpu', '--use-angle=metal'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
page.on('pageerror', e => console.log('page error:', e.message));
await page.goto(url);
await page.waitForFunction(() => window.PMCinema?.ready === true, null, { timeout: 90000 });
const n = await page.evaluate(() => window.PMCinema.scenes.length);
for (let i = 0; i < n; i++) {
  await page.evaluate(k => window.PMCinema.goto(k), i);
  await page.waitForTimeout(7000);
  await page.screenshot({ path: `${dir}/scene${i + 1}.jpg`, quality: 92, type: 'jpeg' });
  console.log('scene', i + 1);
}
await browser.close();
