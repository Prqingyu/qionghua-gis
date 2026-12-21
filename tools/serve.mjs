// Minimal static server for the ImperialGarden GIS project (no dependencies).
// Usage: node tools/serve.mjs [--open] [--port 5173]
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFile } from 'node:child_process';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const open = args.includes('--open');
const pidx = args.indexOf('--port');
const port = pidx >= 0 ? Number(args[pidx + 1]) : Number(process.env.PORT || 5173);
const host = '127.0.0.1';
const url = `http://${host}:${port}/viewer/index.html`;
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.geojson': 'application/geo+json; charset=utf-8', '.csv': 'text/csv; charset=utf-8', '.md': 'text/markdown; charset=utf-8', '.wasm': 'application/wasm', '.bin': 'application/octet-stream' };

function openBrowser() {
  if (!open) return;
  try {
    if (process.platform === 'win32') execFile('cmd', ['/c', 'start', '', url], { windowsHide: true });
    else if (process.platform === 'darwin') execFile('open', [url]);
    else execFile('xdg-open', [url]);
  } catch (e) { /* ignore */ }
}

const server = http.createServer((req, res) => {
  try {
    const u = new URL(req.url, `http://${host}`);
    let rel = decodeURIComponent(u.pathname);
    if (rel === '/') { res.writeHead(302, { Location: '/viewer/index.html' }); res.end(); return; }
    const file = path.resolve(root, '.' + rel);
    if (!file.startsWith(root + path.sep)) { res.writeHead(403); res.end('forbidden'); return; }
    fs.stat(file, (err, st) => {
      if (err || !st.isFile()) { res.writeHead(404, { 'Content-Type': 'text/plain' }); res.end('not found'); return; }
      const ext = path.extname(file).toLowerCase();
      const type = MIME[ext] || 'application/octet-stream';
      const headers = { 'Content-Type': type, 'Content-Length': st.size, 'Cache-Control': ext === '.glb' || ext === '.png' ? 'public, max-age=3600' : 'no-cache' };
      res.writeHead(200, headers);
      if (req.method === 'HEAD') { res.end(); return; }
      fs.createReadStream(file).pipe(res);
    });
  } catch (e) { res.writeHead(500); res.end('error'); }
});

server.on('error', (e) => {
  if (e.code === 'EADDRINUSE') {
    console.log(`Port ${port} is already running a server. Opening ${url}`);
    openBrowser();
    setTimeout(() => process.exit(0), 300);
  } else { console.error(e.message); process.exit(1); }
});
server.listen(port, host, () => {
  console.log(`琼华宫 · 体素三维 GIS → ${url}`);
  console.log('Press Ctrl+C to stop.');
  openBrowser();
});
