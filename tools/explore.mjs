import { chromium } from 'playwright-core';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const proj = path.resolve(__dirname, '..');
const shots = path.join(proj, 'reports', 'shots');
fs.mkdirSync(shots, { recursive: true });
const url = process.env.GIS_URL || 'http://127.0.0.1:5173/viewer/index.html';
const bno = Number(process.env.BLD || 8);
const name = process.env.SHOT_NAME || ('b' + bno);
const openIndex = process.env.OPEN_INDEX === '1';
const width = Number(process.env.VW || 1600), height = Number(process.env.VH || 1000);
const browser = await chromium.launch({
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true,
  args: ['--use-gl=angle', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl', '--disable-gpu-sandbox', '--force-device-scale-factor=1'],
});
const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
const logs = [];
page.on('console', (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on('pageerror', (e) => logs.push('[pageerror] ' + e.message));
await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
await page.waitForFunction(() => window.__GIS && window.__GIS.tileset && document.querySelector('#loader').classList.contains('hidden'), null, { timeout: 45000 });
await page.waitForTimeout(1200);
if (openIndex) { await page.evaluate(() => window.__GIStools.setIndex(true)); await page.waitForTimeout(400); }
if (bno > 0) {
  await page.evaluate((n) => { const b = window.__GIStools.buildings().find(x => x.number === n); window.__GIStools.flyToBuilding(b); }, bno);
  await page.waitForTimeout(3500);
}
const perf = await page.evaluate(async () => {
  const v = window.__GIS.viewer;
  let frames = 0; const t0 = performance.now();
  await new Promise(res => { function tick() { frames++; if (performance.now() - t0 < 2000) requestAnimationFrame(tick); else res(); } requestAnimationFrame(tick); });
  const c = v.scene.canvas; const gl = c.getContext('webgl2') || c.getContext('webgl');
  return { fps: +(frames / ((performance.now() - t0) / 1000)).toFixed(1), canvas: [c.width, c.height], tilesLoaded: v.scene.primitives.get(0).tilesLoaded, memoryMB: +((gl && gl.getParameter(gl.GPU_MEMORY_INFO_TOTAL_AVAILABLE_MEMORY_NVX)) ? 0 : 0) };
});
const stats = await page.evaluate(() => { const ts = window.__GIS.tileset; let s = {}; for (const k of ['tilesLoaded', 'tilesLength', 'totalMemoryUsageInBytes', 'statistics']) { try { s[k] = ts[k]; } catch (e) {} } return JSON.parse(JSON.stringify(s)); });
await page.screenshot({ path: path.join(shots, name + '.png') });
console.log(JSON.stringify({ bno, perf, stats, logs: logs.slice(-10) }, null, 1));
await browser.close();
