import { chromium } from 'playwright-core';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const proj = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const url = 'http://127.0.0.1:5173/viewer/index.html';
const browser = await chromium.launch({
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true,
  args: ['--use-gl=angle', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl', '--disable-gpu-sandbox', '--force-device-scale-factor=1'],
});
const out = {};
for (const [vw, vh] of [[1600, 1000], [2560, 1600]]) {
  const page = await browser.newPage({ viewport: { width: vw, height: vh }, deviceScaleFactor: 1 });
  const errs = []; page.on('pageerror', e => errs.push(e.message));
  const t0 = Date.now();
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => window.__GIS && window.__GIS.tileset && document.querySelector('#loader').classList.contains('hidden'), null, { timeout: 45000 });
  const loadMs = Date.now() - t0;
  await page.waitForTimeout(1500);
  const r = await page.evaluate(async () => {
    const v = window.__GIS.viewer; const ts = window.__GIS.tileset;
    let frames = 0; const t = performance.now();
    await new Promise(res => { function tick() { frames++; if (performance.now() - t < 3000) requestAnimationFrame(tick); else res(); } requestAnimationFrame(tick); });
    const gl = v.scene.canvas.getContext('webgl2') || v.scene.canvas.getContext('webgl');
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    return { fps: +(frames / ((performance.now() - t) / 1000)).toFixed(1), renderer: gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL), canvas: [v.scene.canvas.width, v.scene.canvas.height],
      selectedTiles: ts.statistics.selected, selectedTriangles: ts.statistics.numberOfTrianglesSelected, loadedContentTiles: ts.statistics.numberOfTilesWithContentReady, loadedTotal: ts.statistics.numberOfLoadedTilesTotal,
      geometryMB: +(ts.statistics.geometryByteLength / 1e6).toFixed(1), texturesMB: +(ts.statistics.texturesByteLength / 1e6).toFixed(1), totalMemoryMB: +(ts.totalMemoryUsageInBytes / 1e6).toFixed(1), gpuMemoryMB: (() => { try { return +(gl.getParameter(gl.GPU_MEMORY_INFO_CURRENT_AVAILABLE_VIDMEM_NVX) / 1024).toFixed(1); } catch (e) { return null; } })() };
  });
  out[`${vw}x${vh}`] = { loadMs, ...r, errs };
  if (vw === 1600) {
    // interaction smoke test: open index, click building 8, wheel, drag, home
    await page.click('#btn-index');
    await page.waitForTimeout(250);
    const idxOpen = await page.evaluate(() => !document.querySelector('#index-panel').hidden);
    await page.click('.building[data-no="8"]');
    await page.waitForTimeout(1800);
    const active = await page.evaluate(() => document.querySelector('.building.active')?.textContent);
    const before = await page.evaluate(() => { const c = window.__GIS.viewer.camera.positionCartographic; return [c.longitude, c.latitude, c.height]; });
    await page.mouse.move(800, 500); await page.mouse.down(); await page.mouse.move(920, 540, { steps: 8 }); await page.mouse.up();
    await page.mouse.wheel(0, -600);
    await page.waitForTimeout(600);
    const after = await page.evaluate(() => { const c = window.__GIS.viewer.camera.positionCartographic; return [c.longitude, c.latitude, c.height]; });
    await page.click('#btn-grid'); await page.waitForTimeout(150);
    const gridOn = await page.evaluate(() => document.querySelector('#btn-grid').classList.contains('on'));
    await page.click('#btn-home'); await page.waitForTimeout(1600);
    const homeBack = await page.evaluate(() => ({ hidden: document.querySelector('#index-panel').hidden }));
    out.interaction = { idxOpen, active, cameraMoved: Math.abs(before[2] - after[2]) > 0.1 || Math.abs(before[0] - after[0]) > 1e-7, gridOnAfterToggle: gridOn, homeBack };
  }
  await page.close();
}
await browser.close();
console.log(JSON.stringify(out, null, 1));
