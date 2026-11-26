// Statischer Server für den Spike (#40) mit den Headern, die die App später bräuchte:
// COOP/COEP (SharedArrayBuffer für WASM-Threads) und eine CSP ohne Inline-Skripte wie in ADR 0006.
// Mit certs/key.pem und certs/cert.pem läuft er über HTTPS (Mikrofon auf dem Handy braucht einen sicheren Kontext).
import { createReadStream, existsSync, readFileSync, statSync } from 'node:fs';
import { createServer as createHttp } from 'node:http';
import { createServer as createHttps } from 'node:https';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const port = Number(process.env.PORT ?? 8443);
const isolate = process.env.NO_ISOLATION !== '1';
const remoteModels = process.env.LOCAL_ONLY !== '1';

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.wasm': 'application/wasm', '.onnx': 'application/octet-stream', '.bin': 'application/octet-stream',
  '.map': 'application/json', '.txt': 'text/plain', '.model': 'application/octet-stream',
};

/**
 * CSP der Spike-Seite. Gegenüber der App (ADR 0006) kommen hinzu: 'wasm-unsafe-eval' für WebAssembly,
 * worker-src 'self' für Web Worker und AudioWorklet, und – nur beim Laden von Hugging Face – connect-src
 * auf deren Hosts. Verstöße zeigt die Seite im Protokoll an.
 */
const CSP = [
  "default-src 'self'",
  "script-src 'self' 'wasm-unsafe-eval'",
  "worker-src 'self'",
  `connect-src 'self'${remoteModels ? ' https://huggingface.co https://*.huggingface.co https://*.hf.co' : ''}`,
  "style-src 'self'",
  "img-src 'self' data:",
  "media-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'none'",
  "frame-ancestors 'none'",
].join('; ');

function resolve(urlPath) {
  const path = normalize(decodeURIComponent(urlPath.split('?')[0])).replace(/^(\.\.[/\\])+/, '');
  if (path.startsWith('/models/')) return join(root, path);
  const file = join(root, 'dist', path === '/' ? 'index.html' : path);
  return file;
}

function handler(request, response) {
  const file = resolve(request.url);
  if (!file.startsWith(root) || !existsSync(file) || statSync(file).isDirectory()) {
    response.writeHead(404).end();
    return;
  }
  const size = statSync(file).size;
  const headers = {
    'Content-Type': TYPES[extname(file)] ?? 'application/octet-stream',
    'Accept-Ranges': 'bytes',
    'Cache-Control': 'no-cache',
    'Content-Security-Policy': CSP,
    'X-Content-Type-Options': 'nosniff',
    'Permissions-Policy': 'microphone=(self)',
  };
  if (isolate) {
    headers['Cross-Origin-Opener-Policy'] = 'same-origin';
    headers['Cross-Origin-Embedder-Policy'] = 'require-corp';
    headers['Cross-Origin-Resource-Policy'] = 'same-origin';
  }
  const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.range ?? '');
  if (range) {
    const start = Number(range[1]);
    const end = range[2] ? Math.min(Number(range[2]), size - 1) : size - 1;
    if (start >= size) {
      response.writeHead(416, { 'Content-Range': `bytes */${size}` }).end();
      return;
    }
    response.writeHead(206, { ...headers, 'Content-Range': `bytes ${start}-${end}/${size}`, 'Content-Length': end - start + 1 });
    createReadStream(file, { start, end }).pipe(response);
    return;
  }
  response.writeHead(200, { ...headers, 'Content-Length': size });
  if (request.method === 'HEAD') response.end();
  else createReadStream(file).pipe(response);
}

const key = join(root, 'certs/key.pem');
const cert = join(root, 'certs/cert.pem');
const tls = existsSync(key) && existsSync(cert);
const server = tls ? createHttps({ key: readFileSync(key), cert: readFileSync(cert) }, handler) : createHttp(handler);
server.listen(port, '0.0.0.0', () => {
  console.log(`Spike unter ${tls ? 'https' : 'http'}://localhost:${port}/ (COOP/COEP ${isolate ? 'an' : 'aus'}, Modelle ${remoteModels ? 'auch von Hugging Face' : 'nur lokal'})`);
});
