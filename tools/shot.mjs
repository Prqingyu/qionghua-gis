import { chromium } from 'playwright-core';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const proj = path.resolve(__dirname, '..');
const shots = path.join(proj, 'reports', 'shots');
fs.mkdirSync(shots, { recursive: true });
const url = process.env.GIS_URL || 'http://127.0.0.1:5173/viewer/index.html';
const name = process.env.SHOT_NAME || 'overview';
const width = Number(process.env.VW || 1600);
const height = Number(process.env.VH || 1000);
const waitMs = Number(process.env.WAIT_MS || 0);

const browser = await chromium.launch({
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  headless: true,
  args: ['--use-gl=angle', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl', '--disable-gpu-sandbox', '--force-device-scale-factor=1'],
});
const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
const logs = [];
page.on('console', (m) => { logs.push(`[${m.type()}] ${m.text()}`); });
page.on('pageerror', (e) => { logs.push('[pageerror] ' + e.message); });
page.on('requestfailed', (r) => { logs.push('[requestfailed] ' + r.url() + ' ' + (r.failure()?.errorText || '')); });
const t0 = Date.now();
await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
let state = 'timeout';
try {
  await page.waitForFunction(() => window.__GIS && window.__GIS.tileset && document.querySelector('#loader').classList.contains('hidden'), null, { timeout: 45000 });
  state = 'loaded';
} catch (e) { state = 'not-loaded: ' + e.message.split('\n')[0]; }
await page.waitForTimeout(2500 + waitMs);
const info = await page.evaluate(() => {
  const g = window.__GIS || {};
  const ts = g.tileset;
  let render = null;
  try {
    const c = g.viewer && g.viewer.scene && g.viewer.scene.canvas;
    const gl = c && (c.getContext('webgl2') || c.getContext('webgl'));
    const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info');
    render = dbg && gl ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : (gl ? 'gl-ok' : 'no-gl');
  } catch (e) { render = 'err ' + e.message; }
  let stats = null;
  if (ts) { try { stats = { tilesLoaded: ts.tilesLoaded, tilesLength: ts.tilesLength, totalMemoryUsageInBytes: ts.totalMemoryUsageInBytes, geometricError: ts.geometricError, stats: ts.statistics && { numberOfTilesLoaded: ts.statistics.numberOfTilesLoaded, numberOfTilesVisited: ts.statistics.numberOfTilesVisited, numberOfCommands: ts.statistics.numberOfCommands, numberOfTriangles: ts.statistics.numberOfTriangles, numberOfPendingRequests: ts.statistics.numberOfPendingRequests } }; } catch (e) { stats = 'err ' + e.message; } }
  return { title: document.title, render, stats, loaderHidden: document.querySelector('#loader').classList.contains('hidden'), loaderMsg: document.querySelector('#loader-msg').textContent, cesiumVersion: window.Cesium && window.Cesium.VERSION };
});
await page.screenshot({ path: path.join(shots, name + '.png') });
console.log(JSON.stringify({ state, elapsedMs: Date.now() - t0, info, logs: logs.slice(-25) }, null, 1));
await browser.close();
