// Composite frames to MP4 (or stills for review).
//   node render.mjs --plates build/plates --app build/app2 --from 1.0 --to 21.6 --audio build/proof.wav --out out/proof.mp4
//   node render.mjs --plates build/plates --app build/app2 --stills 2,5,9 --out build/stills
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, all) => (v.startsWith('--') ? [...a, [v.slice(2), all[i + 1]]] : a), []));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2' };
const server = http.createServer((req, res) => {
  const file = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!file.startsWith(ROOT + path.sep) || !fs.existsSync(file)) { console.error('missing', req.url); res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-gpu', '--use-angle=metal', '--force-color-profile=srgb'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
await page.goto(`${base}/compose/${args.page || 'index.html'}`);
const film = process.argv.includes('--film');
await page.evaluate(([o, f]) => (f ? window.initFilm(o) : window.init(o)), [{
  plates: '/' + args.plates, app: '/' + args.app, take: '/' + (args.take || 'build/workflow'), subs: process.argv.includes('--subs'),
}, film]);
const { fps } = JSON.parse(fs.readFileSync(path.join(ROOT, 'build/timeline.json')));
const frame = async (P, n) => Buffer.from((await page.evaluate(([p, k, f]) => window[f](p, k), [P, n, film ? 'film' : 'seek'])).split(',')[1], 'base64');

if (args.stills) {
  fs.mkdirSync(path.join(ROOT, args.out), { recursive: true });
  for (const [i, t] of args.stills.split(',').map(Number).entries()) {
    fs.writeFileSync(path.join(ROOT, args.out, `s${String(i).padStart(2, '0')}.jpg`), await frame(t, Math.round(t * fps)));
  }
} else {
  const from = Number(args.from), to = Number(args.to);
  fs.mkdirSync(path.join(ROOT, path.dirname(args.out)), { recursive: true });
  const audio = args.audio ? ['-i', path.join(ROOT, args.audio), '-c:a', 'aac', '-b:a', '256k', '-shortest'] : [];
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-', ...audio,
    '-vf', 'scale=in_range=full:out_range=limited:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709',
    '-colorspace', 'bt709', '-movflags', '+faststart', path.join(ROOT, args.out)], { stdio: ['pipe', 'inherit', 'inherit'] });
  const total = Math.round((to - from) * fps);
  for (let n = 0; n < total; n++) {
    if (!ff.stdin.write(await frame(from + n / fps, n))) await new Promise(r => ff.stdin.once('drain', r));
  }
  ff.stdin.end();
  const code = await new Promise(r => ff.on('close', r));
  console.log('wrote', args.out, total, 'frames, ffmpeg exit', code);
}
await browser.close();
server.close();
