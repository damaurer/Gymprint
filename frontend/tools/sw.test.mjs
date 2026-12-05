// Tests für Service Worker und Build-Schritt (#38): Auswahl der Dateien, Platzhalter und das
// Verhalten des übersetzten sw.js in einer nachgebauten Service-Worker-Umgebung.
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, it } from 'node:test';
import vm from 'node:vm';

import { compileServiceWorker, injectManifest, precacheEntries } from './sw-build.mjs';

const ORIGIN = 'https://gymprint.test';
const COMPILED = compileServiceWorker();

function fakeBuild() {
  const dir = mkdtempSync(join(tmpdir(), 'gp-sw-'));
  const files = {
    'index.html': '<html></html>',
    'main-XI23RQDE.js': 'main',
    'chunk-3ltKwnhK.js': 'chunk',
    'styles-2RTSSSBF.css': 'css',
    'manifest.webmanifest': '{}',
    'fonts/inter-latin-wght-normal.woff2': 'font',
    'i18n/de.json': '{}',
    'i18n/settings/de.json': '{}',
    'icons/sprite.svg': '<svg/>',
    'icons/icon-512.png': 'png',
    '3rdpartylicenses.txt': 'text',
    'favicon.ico': 'ico',
    'sw.js': 'old',
  };
  for (const [path, content] of Object.entries(files)) {
    mkdirSync(join(dir, path, '..'), { recursive: true });
    writeFileSync(join(dir, path), content);
  }
  return dir;
}

/** Nachgebaute Service-Worker-Umgebung mit Cache API und steuerbarem Netz. */
function runWorker(entries, { online = true } = {}) {
  const listeners = {};
  const stores = new Map();
  // `responses`: feste Antworten des Netzes je Pfad, z. B. eine index.html einer anderen Version
  const state = { online, skipWaiting: 0, claimed: 0, fetched: [], responses: {} };
  const cacheFor = (name) => {
    if (!stores.has(name)) stores.set(name, new Map());
    const store = stores.get(name);
    return {
      put: async (url, response) => store.set(url, response),
      match: async (url) => store.get(url)?.clone(),
    };
  };
  const caches = {
    open: async (name) => cacheFor(name),
    keys: async () => [...stores.keys()],
    delete: async (name) => stores.delete(name),
    match: async (url, { cacheName }) => (stores.has(cacheName) ? cacheFor(cacheName).match(url) : undefined),
  };
  const fetch = async (input) => {
    const url = typeof input === 'string' ? input : input.url;
    state.fetched.push(url);
    if (!state.online) throw new TypeError('Failed to fetch');
    const fixed = state.responses[new URL(url, ORIGIN).pathname];
    if (fixed) return fixed();
    return new Response(`network ${url}`, { status: url.includes('missing') ? 404 : 200 });
  };
  const self = {
    location: new URL(ORIGIN),
    addEventListener: (type, listener) => (listeners[type] = listener),
    skipWaiting: async () => state.skipWaiting++,
    clients: { claim: async () => state.claimed++ },
  };
  const { code, version } = injectManifest(COMPILED, entries);
  vm.runInNewContext(code, { self, caches, fetch, URL, Response, Request, setTimeout, clearTimeout, Promise, Set, Error, String });

  async function dispatch(type, init = {}) {
    let pending;
    let response;
    listeners[type]?.({
      ...init,
      waitUntil: (promise) => (pending = promise),
      respondWith: (promise) => (response = promise),
    });
    await pending;
    return response === undefined ? undefined : await response;
  }
  const request = (path, mode = 'cors', method = 'GET') => ({ url: ORIGIN + path, mode, method });
  return { state, stores, version, dispatch, request };
}

const ENTRIES = [
  { url: '/index.html', revision: 'aaa' },
  { url: '/main-XI23RQDE.js', revision: null },
];

describe('Service-Worker-Build', () => {
  it('nimmt Shell, Code, Schriften, Übersetzungen und Symbole auf, aber keine Lizenzen oder sw.js', () => {
    const entries = precacheEntries(fakeBuild());
    assert.deepEqual(
      entries.map((entry) => entry.url),
      [
        '/chunk-3ltKwnhK.js',
        '/fonts/inter-latin-wght-normal.woff2',
        '/i18n/de.json',
        '/i18n/settings/de.json',
        '/icons/sprite.svg',
        '/index.html',
        '/main-XI23RQDE.js',
        '/manifest.webmanifest',
        '/styles-2RTSSSBF.css',
      ],
    );
    assert.equal(entries.find((entry) => entry.url === '/main-XI23RQDE.js').revision, null);
    assert.match(entries.find((entry) => entry.url === '/index.html').revision, /^[0-9a-f]{12}$/);
  });

  it('ändert die Version, sobald sich eine Datei ändert', () => {
    const code = "const a = '__GP_PRECACHE__'; const b = '__GP_VERSION__';";
    const first = injectManifest(code, ENTRIES).version;
    const second = injectManifest(code, [{ url: '/index.html', revision: 'bbb' }, ENTRIES[1]]).version;
    assert.notEqual(first, second);
    assert.throws(() => injectManifest('const a = 1;', ENTRIES), /Platzhalter/);
  });
});

describe('Service Worker', () => {
  it('speichert beim Installieren alles vorab und aktiviert sich nicht selbst', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    const cache = worker.stores.get(`gp-precache-${worker.version}`);
    assert.deepEqual([...cache.keys()], ['/index.html', '/main-XI23RQDE.js']);
    assert.equal(worker.state.skipWaiting, 0);
  });

  it('bricht die Installation ab, wenn eine Datei fehlt', async () => {
    const worker = runWorker([...ENTRIES, { url: '/missing.js', revision: 'x' }]);
    await assert.rejects(worker.dispatch('install'), /missing/);
  });

  it('aktiviert sich erst auf Nachricht der Seite und räumt alte Versionen auf', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    worker.stores.set('gp-precache-alt', new Map());
    worker.stores.set('andere-app', new Map());
    await worker.dispatch('message', { data: { type: 'SKIP_WAITING' }, ports: [] });
    assert.equal(worker.state.skipWaiting, 1);
    await worker.dispatch('activate');
    assert.deepEqual([...worker.stores.keys()].sort(), ['andere-app', `gp-precache-${worker.version}`]);
    assert.equal(worker.state.claimed, 1);
  });

  it('startet ohne Netz mit der gespeicherten Shell, auch für tiefe Links', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    worker.state.online = false;
    for (const path of ['/', '/plans/42', '/settings']) {
      const response = await worker.dispatch('fetch', { request: worker.request(path, 'navigate') });
      assert.equal(await response.text(), 'network /index.html');
    }
  });

  it('holt Navigationen mit Netz frisch (eigene CSP-Nonce je Antwort)', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    const response = await worker.dispatch('fetch', { request: worker.request('/plans', 'navigate') });
    assert.equal(await response.text(), `network ${ORIGIN}/plans`);
  });

  it('startet die gespeicherte Shell, wenn der Server schon eine neuere Version liefert', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    const html = (script) =>
      new Response(`<!doctype html><base href="/"><link rel="modulepreload" href="${script}"><script src="${script}" type="module"></script>`, {
        headers: { 'Content-Type': 'text/html;charset=UTF-8' },
      });

    worker.state.responses['/plans'] = () => html('main-NEUNEU12.js');
    const newer = await worker.dispatch('fetch', { request: worker.request('/plans', 'navigate') });
    assert.equal(await newer.text(), 'network /index.html');

    worker.state.responses['/plans'] = () => html('main-XI23RQDE.js');
    const same = await worker.dispatch('fetch', { request: worker.request('/plans', 'navigate') });
    assert.match(await same.text(), /main-XI23RQDE\.js/);
  });

  it('startet die gespeicherte Shell bei Serverfehlern, leitet Anmeldungen aber weiter', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    worker.state.responses['/'] = () => new Response('Bad Gateway', { status: 502 });
    const failed = await worker.dispatch('fetch', { request: worker.request('/', 'navigate') });
    assert.equal(await failed.text(), 'network /index.html');

    worker.state.responses['/'] = () => new Response(null, { status: 302, headers: { Location: '/oauth2/authorization/keycloak' } });
    const redirect = await worker.dispatch('fetch', { request: worker.request('/', 'navigate') });
    assert.equal(redirect.status, 302);
  });

  it('liefert gespeicherte Dateien ohne Netz und lässt API, Anmeldung und fremde Ziele durch', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    worker.state.online = false;
    const script = await worker.dispatch('fetch', { request: worker.request('/main-XI23RQDE.js') });
    assert.equal(await script.text(), 'network /main-XI23RQDE.js');
    for (const request of [
      worker.request('/api/account'),
      worker.request('/oauth2/authorization/keycloak', 'navigate'),
      worker.request('/main-XI23RQDE.js', 'cors', 'POST'),
      { url: 'https://cdn.example/x.js', mode: 'cors', method: 'GET' },
    ]) {
      assert.equal(await worker.dispatch('fetch', { request }), undefined, request.url);
    }
  });
});
