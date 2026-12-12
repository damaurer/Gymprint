// Tests für Service Worker und Build-Schritt (#38): Auswahl der Dateien, Platzhalter und das
// Verhalten des übersetzten sw.js in einer nachgebauten Service-Worker-Umgebung.
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, it } from 'node:test';
import vm from 'node:vm';

import { IDBFactory } from 'fake-indexeddb';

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
function runWorker(
  entries,
  { online = true, indexedDB = new IDBFactory(), windows = [], pushStatus = 200 } = {},
) {
  const listeners = {};
  const stores = new Map();
  // `responses`: feste Antworten des Netzes je Pfad, z. B. eine index.html einer anderen Version
  const state = {
    online,
    skipWaiting: 0,
    claimed: 0,
    fetched: [],
    pushed: [],
    responses: {},
    notifications: [],
    opened: [],
    matchAll: [],
  };
  const cacheFor = (name) => {
    if (!stores.has(name)) stores.set(name, new Map());
    const store = stores.get(name);
    return {
      put: async (url, response) => store.set(url, response),
      match: async (url) => store.get(url)?.clone(),
      delete: async (url) => store.delete(url),
      keys: async () => [...store.keys()].map((url) => ({ url: ORIGIN + url })),
    };
  };
  const caches = {
    open: async (name) => cacheFor(name),
    keys: async () => [...stores.keys()],
    delete: async (name) => stores.delete(name),
    match: async (url, { cacheName }) =>
      stores.has(cacheName) ? cacheFor(cacheName).match(url) : undefined,
  };
  const fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : input.url;
    state.fetched.push(url);
    if (!state.online) throw new TypeError('Failed to fetch');
    if (url === '/api/push/subscriptions') {
      state.pushed.push({ url, headers: init.headers, body: JSON.parse(init.body) });
      return new Response('{}', { status: state.subscriptionStatus ?? 200 });
    }
    if (url === '/api/sync/push') {
      state.pushed.push({ headers: init.headers, body: JSON.parse(init.body) });
      return new Response('[]', { status: pushStatus });
    }
    const fixed = state.responses[new URL(url, ORIGIN).pathname];
    if (fixed) return fixed();
    return new Response(`network ${url}`, { status: url.includes('missing') ? 404 : 200 });
  };
  const self = {
    location: new URL(ORIGIN),
    addEventListener: (type, listener) => (listeners[type] = listener),
    skipWaiting: async () => state.skipWaiting++,
    clients: {
      claim: async () => state.claimed++,
      matchAll: async (options) => {
        state.matchAll.push(options);
        return windows;
      },
      openWindow: async (url) => state.opened.push(url),
    },
    registration: {
      showNotification: async (title, options) => state.notifications.push({ title, options }),
    },
  };
  const { code, version } = injectManifest(COMPILED, entries);
  vm.runInNewContext(code, {
    self,
    caches,
    fetch,
    indexedDB,
    URL,
    Response,
    Request,
    Headers,
    Blob,
    setTimeout,
    clearTimeout,
    Promise,
    Set,
    Error,
    String,
    JSON,
    crypto: globalThis.crypto,
  });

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
    const second = injectManifest(code, [
      { url: '/index.html', revision: 'bbb' },
      ENTRIES[1],
    ]).version;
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
    assert.deepEqual([...worker.stores.keys()].sort(), [
      'andere-app',
      `gp-precache-${worker.version}`,
    ]);
    assert.equal(worker.state.claimed, 1);
  });

  it('startet ohne Netz mit der gespeicherten Shell, auch für tiefe Links', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    worker.state.online = false;
    for (const path of ['/', '/plans/42', '/settings']) {
      const response = await worker.dispatch('fetch', {
        request: worker.request(path, 'navigate'),
      });
      assert.equal(await response.text(), 'network /index.html');
    }
  });

  it('holt Navigationen mit Netz frisch (eigene CSP-Nonce je Antwort)', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    const response = await worker.dispatch('fetch', {
      request: worker.request('/plans', 'navigate'),
    });
    assert.equal(await response.text(), `network ${ORIGIN}/plans`);
  });

  it('startet die gespeicherte Shell, wenn der Server schon eine neuere Version liefert', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    const html = (script) =>
      new Response(
        `<!doctype html><base href="/"><link rel="modulepreload" href="${script}"><script src="${script}" type="module"></script>`,
        {
          headers: { 'Content-Type': 'text/html;charset=UTF-8' },
        },
      );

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

    worker.state.responses['/'] = () =>
      new Response(null, { status: 302, headers: { Location: '/oauth2/authorization/keycloak' } });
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

/** Legt eine Datenbank mit Inhalt an, wie sie Dexie bzw. csrf-store.ts in der App anlegen. */
function createDb(factory, name, stores) {
  return new Promise((resolve, reject) => {
    const request = factory.open(name, 1);
    request.onupgradeneeded = () => {
      for (const [store, { keyPath, rows }] of Object.entries(stores)) {
        const created = request.result.createObjectStore(
          store,
          keyPath ? { keyPath, autoIncrement: true } : undefined,
        );
        for (const [key, value] of rows) keyPath ? created.add(value) : created.put(value, key);
      }
    };
    request.onsuccess = () => {
      request.result.close();
      resolve();
    };
    request.onerror = () => reject(request.error);
  });
}

function outboxOf(factory) {
  return new Promise((resolve, reject) => {
    const request = factory.open('gymprint-data-abc');
    request.onerror = () => reject(request.error);
    request.onsuccess = () => {
      const db = request.result;
      const all = db.transaction('outbox').objectStore('outbox').getAll();
      all.onsuccess = () => {
        db.close();
        resolve(all.result);
      };
      all.onerror = () => reject(all.error);
    };
  });
}

const outboxRow = (seq, id, status = 'pending') => [
  null,
  {
    idempotencyKey: `k${seq}`,
    entity: 'example-note',
    id,
    op: 'UPDATE',
    patch: { text: `t${seq}` },
    fieldClock: {},
    clientTs: '2026-11-26T08:00:00Z',
    status,
    attempts: 0,
  },
];

async function signedInDevice(rows) {
  const factory = new IDBFactory();
  await createDb(factory, 'gymprint-session', {
    csrf: {
      rows: [
        ['token', 'csrf-123'],
        ['dataDb', 'gymprint-data-abc'],
      ],
    },
  });
  await createDb(factory, 'gymprint-data-abc', { outbox: { keyPath: 'seq', rows } });
  return factory;
}

describe('Share Target', () => {
  const share = (form) => ({
    request: new Request(ORIGIN + '/share-target', { method: 'POST', body: form }),
  });

  it('legt die geteilte Plandatei im eigenen Cache ab und öffnet den Import der Planliste', async () => {
    const worker = runWorker(ENTRIES);
    const form = new FormData();
    form.append(
      'file',
      new Blob(['{"type":"gymprint-plan"}'], { type: 'application/json' }),
      'Push A.gymprint.json',
    );

    const response = await worker.dispatch('fetch', share(form));

    assert.equal(response.status, 303);
    assert.equal(response.headers.get('Location'), ORIGIN + '/plans?import=shared');
    const stored = worker.stores.get('gp-share-target').get('/share-target/file');
    assert.equal(await stored.text(), '{"type":"gymprint-plan"}');
    assert.equal(decodeURIComponent(stored.headers.get('X-Gp-File-Name')), 'Push A.gymprint.json');
    assert.deepEqual(worker.state.fetched, [], 'die Datei geht nie an den Server');
  });

  it('leert den Cache, wenn keine oder eine zu große Datei ankommt', async () => {
    const worker = runWorker(ENTRIES);
    const first = new FormData();
    first.append('file', new Blob(['{}']), 'a.json');
    await worker.dispatch('fetch', share(first));

    const big = new FormData();
    big.append('file', new Blob(['x'.repeat(1024 * 1024 + 1)]), 'big.json');
    const response = await worker.dispatch('fetch', share(big));
    assert.equal(response.status, 303);
    assert.equal(worker.stores.get('gp-share-target').size, 0);

    await worker.dispatch('fetch', share(new FormData()));
    assert.equal(worker.stores.get('gp-share-target').size, 0);
  });
});

describe('Background Sync', () => {
  it('überträgt die Warteschlange ohne offene App mit CSRF-Token und ohne Operationen hinter einer Ablehnung', async () => {
    const indexedDB = await signedInDevice([
      outboxRow(1, 'n1', 'failed'),
      outboxRow(2, 'n1'),
      outboxRow(3, 'n2'),
    ]);
    const worker = runWorker(ENTRIES, { indexedDB });
    await worker.dispatch('sync', { tag: 'gymprint-sync' });
    assert.equal(worker.state.pushed.length, 1);
    assert.equal(worker.state.pushed[0].headers['X-XSRF-TOKEN'], 'csrf-123');
    assert.deepEqual(
      worker.state.pushed[0].body.operations.map((op) => [op.idempotencyKey, op.id]),
      [['k3', 'n2']],
    );
    assert.equal(worker.state.pushed[0].body.operations[0].status, undefined);
    // Gesendet heißt „sending“: Die App fasst spätere Änderungen nicht mehr hinein (sonst gingen sie verloren)
    const rows = await outboxOf(indexedDB);
    assert.deepEqual(
      rows.map((row) => [row.idempotencyKey, row.status, row.attempts]),
      [
        ['k1', 'failed', 0],
        ['k2', 'pending', 0],
        ['k3', 'sending', 1],
      ],
    );
  });

  it('überlässt den Abgleich auch einer App, die er noch nicht steuert', async () => {
    const indexedDB = await signedInDevice([outboxRow(1, 'n1')]);
    const worker = runWorker(ENTRIES, { indexedDB });
    await worker.dispatch('sync', { tag: 'gymprint-sync' });
    assert.deepEqual(JSON.parse(JSON.stringify(worker.state.matchAll)), [
      { type: 'window', includeUncontrolled: true },
    ]);
  });

  it('überlässt den Abgleich der offenen App', async () => {
    const messages = [];
    const indexedDB = await signedInDevice([outboxRow(1, 'n1')]);
    const worker = runWorker(ENTRIES, {
      indexedDB,
      windows: [{ postMessage: (data) => messages.push(data) }],
    });
    await worker.dispatch('sync', { tag: 'gymprint-sync' });
    assert.deepEqual(JSON.parse(JSON.stringify(messages)), [{ type: 'SYNC' }]);
    assert.equal(worker.state.pushed.length, 0);
  });

  it('tut nichts ohne Anmeldung und legt keine Datenbank an', async () => {
    const indexedDB = new IDBFactory();
    const worker = runWorker(ENTRIES, { indexedDB });
    await worker.dispatch('sync', { tag: 'gymprint-sync' });
    assert.equal(worker.state.pushed.length, 0);
    assert.deepEqual(await indexedDB.databases(), []);
  });

  it('meldet Serverfehler, damit der Browser es später erneut versucht', async () => {
    const indexedDB = await signedInDevice([outboxRow(1, 'n1')]);
    const worker = runWorker(ENTRIES, { indexedDB, pushStatus: 503 });
    await assert.rejects(worker.dispatch('sync', { tag: 'gymprint-sync' }), /push 503/);
  });
});

describe('Pausen-Benachrichtigung', () => {
  const REST_STARTED = '2026-11-26T10:00:00.000Z';
  const loggedSet = { id: 's1', weightKg: 60, reps: 10, setType: 'normal', inputMethod: 'tap' };
  const before = {
    exercises: [
      { id: 'x1', loggedSets: [{ ...loggedSet, completedAt: REST_STARTED }] },
      { id: 'x2', loggedSets: [] },
    ],
    currentIndex: 0,
    rest: { startedAt: REST_STARTED, endsAt: '2026-11-26T10:01:30.000Z', seconds: 90 },
  };
  const data = {
    kind: 'rest',
    workoutId: 'w1',
    guard: { exerciseIndex: 0, setIndex: 1, restStartedAt: REST_STARTED },
    setId: 's2',
    state: {
      exercises: [
        {
          id: 'x1',
          loggedSets: [
            { ...loggedSet, completedAt: REST_STARTED },
            {
              ...loggedSet,
              id: 's2',
              inputMethod: 'notification',
              completedAt: '1970-01-01T00:00:00.000Z',
            },
          ],
        },
        { id: 'x2', loggedSets: [] },
      ],
      currentIndex: 1,
      rest: {
        startedAt: '1970-01-01T00:00:00.000Z',
        endsAt: '1970-01-01T00:01:30.000Z',
        seconds: 90,
      },
      lastInputAt: '1970-01-01T00:00:00.000Z',
    },
    restSeconds: 90,
    language: 'de',
    followUp: {
      title: 'Satz 2 erfasst · 60 kg × 10',
      body: 'Pause bis {end} · Nächster Satz: Latzug',
    },
  };

  async function deviceWithWorkout(workoutState = before) {
    const factory = new IDBFactory();
    await createDb(factory, 'gymprint-session', {
      csrf: {
        rows: [
          ['token', 'csrf-123'],
          ['dataDb', 'gymprint-data-abc'],
        ],
      },
    });
    await createDb(factory, 'gymprint-data-abc', {
      outbox: { keyPath: 'seq', rows: [] },
      'active-workout': {
        keyPath: 'id',
        rows: [
          [null, { id: 'w1', version: 3, fieldClock: { planName: 'x' }, state: workoutState }],
        ],
      },
    });
    return factory;
  }

  function readStore(factory, store) {
    return new Promise((resolve, reject) => {
      const open = factory.open('gymprint-data-abc');
      open.onsuccess = () => {
        const request = open.result.transaction(store).objectStore(store).getAll();
        request.onsuccess = () => {
          open.result.close();
          resolve(JSON.parse(JSON.stringify(request.result)));
        };
        request.onerror = () => reject(request.error);
      };
    });
  }

  const click = (action, notificationData = data) => {
    let closed = false;
    return {
      init: { action, notification: { data: notificationData, close: () => (closed = true) } },
      closed: () => closed,
    };
  };

  it('schließt den Satz ohne offene App ab: Stand und Operation in IndexedDB, danach Übertragung', async () => {
    const indexedDB = await deviceWithWorkout();
    const worker = runWorker(ENTRIES, { indexedDB });
    const event = click('complete-set');
    await worker.dispatch('notificationclick', event.init);

    assert.equal(event.closed(), true);
    const [record] = await readStore(indexedDB, 'active-workout');
    const sets = record.state.exercises[0].loggedSets;
    assert.equal(sets.length, 2);
    assert.equal(sets[1].inputMethod, 'notification');
    assert.notEqual(sets[1].completedAt, '1970-01-01T00:00:00.000Z');
    assert.equal(record.state.lastInputAt, sets[1].completedAt);
    assert.equal(record.state.currentIndex, 1);
    assert.equal(record.expandedExerciseId, 'x2');
    assert.equal(record.state.rest.startedAt, sets[1].completedAt);
    assert.equal(
      Date.parse(record.state.rest.endsAt) - Date.parse(record.state.rest.startedAt),
      90_000,
    );
    assert.equal(record.fieldClock.planName, 'x');
    assert.equal(record.fieldClock.state, sets[1].completedAt);

    const [entry] = await readStore(indexedDB, 'outbox');
    assert.equal(entry.entity, 'active-workout');
    assert.equal(entry.id, 'w1');
    assert.equal(entry.op, 'UPDATE');
    assert.equal(entry.baseVersion, 3);
    // Background Sync ohne offene App überträgt gleich und markiert die Operation als gesendet
    assert.equal(entry.status, 'sending');
    assert.equal(entry.attempts, 1);
    assert.deepEqual(entry.patch.state, record.state);

    assert.equal(worker.state.pushed.length, 1);
    assert.equal(worker.state.pushed[0].body.operations[0].id, 'w1');
    assert.equal(worker.state.notifications.length, 1);
    assert.equal(worker.state.notifications[0].title, 'Satz 2 erfasst · 60 kg × 10');
    assert.match(
      worker.state.notifications[0].options.body,
      /^Pause bis \d\d:\d\d · Nächster Satz: Latzug$/,
    );
    assert.deepEqual(worker.state.opened, []);
  });

  it('meldet der offenen App die Änderung, damit sie den Stand neu liest', async () => {
    const indexedDB = await deviceWithWorkout();
    const messages = [];
    const worker = runWorker(ENTRIES, {
      indexedDB,
      windows: [{ postMessage: (message) => messages.push(message) }],
    });
    await worker.dispatch('notificationclick', click('complete-set').init);
    assert.deepEqual(JSON.parse(JSON.stringify(messages)), [
      { type: 'WORKOUT_CHANGED', id: 'w1' },
      { type: 'SYNC' },
    ]);
  });

  it('schreibt nichts und öffnet die App, wenn das Training nicht mehr in dieser Pause steht', async () => {
    const indexedDB = await deviceWithWorkout({ ...before, rest: undefined });
    const worker = runWorker(ENTRIES, { indexedDB });
    await worker.dispatch('notificationclick', click('complete-set').init);
    const [record] = await readStore(indexedDB, 'active-workout');
    assert.equal(record.state.exercises[0].loggedSets.length, 1);
    assert.deepEqual(await readStore(indexedDB, 'outbox'), []);
    assert.deepEqual(worker.state.opened, [ORIGIN + '/workout']);
  });

  it('öffnet beim Tippen auf die Benachrichtigung das Training bzw. das Ziel', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('notificationclick', click('', data).init);
    await worker.dispatch(
      'notificationclick',
      click('', { kind: 'open', url: '/history/s1' }).init,
    );
    assert.deepEqual(worker.state.opened, [ORIGIN + '/workout', ORIGIN + '/history/s1']);
  });
});

describe('Service Worker: Sprachpaket (#73)', () => {
  it('liefert geladene Dateien des Sprachpakets aus der Ablage, auch offline', async () => {
    const worker = runWorker(ENTRIES, { online: false });
    await worker.dispatch('install').catch(() => undefined);
    const voice = new Map([['/voice/models/a/onnx/model.onnx', new Response('modell')]]);
    worker.stores.set('gp-voice', voice);
    const response = await worker.dispatch('fetch', {
      request: worker.request('/voice/models/a/onnx/model.onnx'),
    });
    assert.equal(await response.text(), 'modell');
  });

  it('lädt fehlende Dateien, Downloads mit Prüfsumme und die Listen vom Netz', async () => {
    const worker = runWorker(ENTRIES);
    worker.stores.set('gp-voice', new Map([['/voice/runtime/w.js', new Response('alt')]]));
    const missing = await worker.dispatch('fetch', {
      request: worker.request('/voice/runtime/x.js'),
    });
    assert.equal(await missing.text(), `network ${ORIGIN}/voice/runtime/x.js`);
    // Mit ?sha= lädt die Seite selbst, am Cache vorbei
    assert.equal(
      await worker.dispatch('fetch', { request: worker.request('/voice/runtime/w.js?sha=1') }),
      undefined,
    );
    assert.equal(
      await worker.dispatch('fetch', { request: worker.request('/voice/runtime.json') }),
      undefined,
    );
    assert.equal(
      await worker.dispatch('fetch', { request: worker.request('/voice/models/model.json') }),
      undefined,
    );
  });

  it('räumt beim Aktivieren das Sprachpaket nicht auf', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('install');
    worker.stores.set('gp-voice', new Map());
    await worker.dispatch('activate');
    assert.ok(worker.stores.has('gp-voice'));
  });
});

describe('Service Worker: Animationen der Übungen (ADR 0118)', () => {
  const media = (path, range) => ({
    url: ORIGIN + path,
    mode: 'no-cors',
    method: 'GET',
    headers: new Headers(range ? { Range: range } : {}),
  });

  it('lädt einen Clip einmal ganz, legt ihn ab und liefert danach auch offline', async () => {
    const worker = runWorker(ENTRIES);
    const first = await worker.dispatch('fetch', {
      request: media('/exercise-media/ex-squat-1a2b3c4d.mp4'),
    });
    assert.equal(await first.text(), `network /exercise-media/ex-squat-1a2b3c4d.mp4`);
    assert.ok(worker.stores.get('gp-exercise-media').has('/exercise-media/ex-squat-1a2b3c4d.mp4'));
    worker.state.online = false;
    const again = await worker.dispatch('fetch', {
      request: media('/exercise-media/ex-squat-1a2b3c4d.mp4'),
    });
    assert.equal(await again.text(), `network /exercise-media/ex-squat-1a2b3c4d.mp4`);
    await worker.dispatch('activate');
    assert.ok(worker.stores.has('gp-exercise-media'), 'Aktivierung räumt die Ablage nicht auf');
  });

  it('beantwortet Range-Anfragen mit einem Stück der ganzen Datei', async () => {
    const worker = runWorker(ENTRIES);
    worker.stores.set(
      'gp-exercise-media',
      new Map([['/exercise-media/ex-curl-0000abcd.mp4', new Response('0123456789')]]),
    );
    const part = await worker.dispatch('fetch', {
      request: media('/exercise-media/ex-curl-0000abcd.mp4', 'bytes=2-5'),
    });
    assert.equal(part.status, 206);
    assert.equal(part.headers.get('Content-Range'), 'bytes 2-5/10');
    assert.equal(await part.text(), '2345');
    const open = await worker.dispatch('fetch', {
      request: media('/exercise-media/ex-curl-0000abcd.mp4', 'bytes=7-'),
    });
    assert.equal(await open.text(), '789');
    const tail = await worker.dispatch('fetch', {
      request: media('/exercise-media/ex-curl-0000abcd.mp4', 'bytes=-3'),
    });
    assert.equal(await tail.text(), '789');
    const outside = await worker.dispatch('fetch', {
      request: media('/exercise-media/ex-curl-0000abcd.mp4', 'bytes=20-'),
    });
    assert.equal(outside.status, 416);
  });

  it('fragt das Manifest zuerst beim Netz und nimmt offline das gespeicherte', async () => {
    const worker = runWorker(ENTRIES);
    const fresh = await worker.dispatch('fetch', {
      request: media('/exercise-media/manifest.json'),
    });
    assert.equal(await fresh.text(), 'network /exercise-media/manifest.json');
    worker.state.online = false;
    const cached = await worker.dispatch('fetch', {
      request: media('/exercise-media/manifest.json'),
    });
    assert.equal(await cached.text(), 'network /exercise-media/manifest.json');
  });

  it('legt fehlende Dateien nicht ab', async () => {
    const worker = runWorker(ENTRIES);
    const response = await worker.dispatch('fetch', {
      request: media('/exercise-media/missing-00000000.mp4'),
    });
    assert.equal(response.status, 404);
    assert.equal(worker.stores.get('gp-exercise-media').size, 0);
  });
});

describe('Web Push (#91)', () => {
  const push = (payload) => ({
    data: {
      json: () => (typeof payload === 'string' ? JSON.parse(payload) : payload),
      text: () => String(payload),
    },
  });

  it('zeigt jede Nachricht an, mit interner Ziel-Route und Aktionen', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch(
      'push',
      push({
        kind: 'reminder',
        title: 'Zeit fürs Training',
        body: 'Push A wartet',
        url: '/workout',
        tag: 'gp-reminder',
        actions: [{ action: 'later', title: 'Später', url: '/settings/devices' }],
      }),
    );
    const [shown] = worker.state.notifications;
    assert.equal(shown.title, 'Zeit fürs Training');
    assert.equal(shown.options.body, 'Push A wartet');
    assert.equal(shown.options.tag, 'gp-reminder');
    assert.equal(shown.options.data.url, '/workout');
    assert.deepEqual(JSON.parse(JSON.stringify(shown.options.actions)), [
      { action: 'later', title: 'Später' },
    ]);
  });

  it('zeigt auch bei unlesbarer Nutzlast eine Benachrichtigung und öffnet fremde Ziele nie', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('push', push('kein json'));
    await worker.dispatch('push', push({ title: 'X', url: 'https://evil.example/' }));
    await worker.dispatch('push', push({ title: 'Y', url: '//evil.example/workout' }));
    assert.deepEqual(
      worker.state.notifications.map((n) => [n.title, n.options.data.url]),
      [
        ['Gymprint', '/'],
        ['X', '/'],
        ['Y', '/'],
      ],
    );
  });

  it('öffnet beim Antippen den Bereich der Nachricht oder der Aktion', async () => {
    const worker = runWorker(ENTRIES);
    const data = {
      kind: 'push',
      type: 'test',
      url: '/settings/devices',
      actions: [{ action: 'history', url: '/history' }],
    };
    const notification = { data, close: () => undefined };
    await worker.dispatch('notificationclick', { action: '', notification });
    await worker.dispatch('notificationclick', { action: 'history', notification });
    await worker.dispatch('notificationclick', {
      action: '',
      notification: { data: { ...data, url: '/admin' }, close: () => undefined },
    });
    assert.deepEqual(worker.state.opened, [
      ORIGIN + '/settings/devices',
      ORIGIN + '/history',
      ORIGIN + '/',
    ]);
  });

  it('meldet ein erneuertes Abonnement mit altem Endpoint und CSRF-Token', async () => {
    const indexedDB = await signedInDevice([]);
    const worker = runWorker(ENTRIES, { indexedDB });
    const subscription = (endpoint) => ({
      endpoint,
      options: { applicationServerKey: new Uint8Array([4]).buffer },
      toJSON: () => ({ endpoint, keys: { p256dh: 'p-' + endpoint, auth: 'a' } }),
      unsubscribe: async () => (worker.state.unsubscribed = endpoint),
    });
    await worker.dispatch('pushsubscriptionchange', {
      oldSubscription: subscription('https://fcm.googleapis.com/alt'),
      newSubscription: subscription('https://fcm.googleapis.com/neu'),
    });
    assert.equal(worker.state.pushed.length, 1);
    assert.equal(worker.state.pushed[0].headers['X-XSRF-TOKEN'], 'csrf-123');
    assert.deepEqual(worker.state.pushed[0].body, {
      endpoint: 'https://fcm.googleapis.com/neu',
      keys: { p256dh: 'p-https://fcm.googleapis.com/neu', auth: 'a' },
      previousEndpoint: 'https://fcm.googleapis.com/alt',
    });

    // Gerät woanders entfernt: das neue Abonnement wieder aufgeben
    worker.state.subscriptionStatus = 404;
    await worker.dispatch('pushsubscriptionchange', {
      oldSubscription: subscription('https://fcm.googleapis.com/neu'),
      newSubscription: subscription('https://fcm.googleapis.com/dritt'),
    });
    assert.equal(worker.state.unsubscribed, 'https://fcm.googleapis.com/dritt');
  });
});

describe('Reaktionen aus der Benachrichtigung (#119)', () => {
  const EVENT = '11111111-1111-4111-8111-111111111111';
  const TEMPLATE = '5a1c0002-0000-4000-8000-000000000001';
  const OTHER = '5a1c0002-0000-4000-8000-000000000003';
  const data = { kind: 'push', type: 'rival-record', url: '/rivals?event=' + EVENT };

  async function deviceWithReactions(rows = []) {
    const factory = new IDBFactory();
    await createDb(factory, 'gymprint-session', {
      csrf: {
        rows: [
          ['token', 'csrf-123'],
          ['dataDb', 'gymprint-data-abc'],
        ],
      },
    });
    await createDb(factory, 'gymprint-data-abc', {
      outbox: { keyPath: 'seq', rows: [] },
      'rival-reaction': { keyPath: 'id', rows: rows.map((row) => [null, row]) },
    });
    return factory;
  }

  function reactionsOf(factory) {
    return new Promise((resolve, reject) => {
      const open = factory.open('gymprint-data-abc');
      open.onsuccess = () => {
        const request = open.result
          .transaction('rival-reaction')
          .objectStore('rival-reaction')
          .getAll();
        request.onsuccess = () => {
          open.result.close();
          resolve(JSON.parse(JSON.stringify(request.result)));
        };
        request.onerror = () => reject(request.error);
      };
    });
  }

  const click = (action) => ({ action, notification: { data, close: () => undefined } });

  it('sendet die Reaktion ohne offene App direkt: Stand und Operation in einer Transaktion', async () => {
    const indexedDB = await deviceWithReactions();
    const worker = runWorker(ENTRIES, { indexedDB });
    await worker.dispatch('notificationclick', click(`rival-react:${EVENT}:${TEMPLATE}`));

    assert.deepEqual(worker.state.opened, []);
    const [record] = await reactionsOf(indexedDB);
    assert.equal(record.id, EVENT);
    assert.equal(record.templateId, TEMPLATE);
    assert.equal(worker.state.pushed.length, 1);
    assert.equal(worker.state.pushed[0].headers['X-XSRF-TOKEN'], 'csrf-123');
    const [op] = worker.state.pushed[0].body.operations;
    assert.deepEqual(
      [op.entity, op.id, op.op, op.patch],
      ['rival-reaction', EVENT, 'CREATE', { templateId: TEMPLATE }],
    );
  });

  it('ändert eine vorhandene Reaktion und lässt sie offline in der Warteschlange', async () => {
    const indexedDB = await deviceWithReactions([{ id: EVENT, templateId: TEMPLATE, version: 2 }]);
    const worker = runWorker(ENTRIES, { indexedDB, online: false });
    await worker.dispatch('notificationclick', click(`rival-react:${EVENT}:${OTHER}`));

    assert.deepEqual(worker.state.opened, []);
    const [record] = await reactionsOf(indexedDB);
    assert.equal(record.templateId, OTHER);
    const rows = await outboxOf(indexedDB);
    assert.equal(rows.length, 1);
    assert.deepEqual(
      [rows[0].op, rows[0].baseVersion, rows[0].patch],
      ['UPDATE', 2, { templateId: OTHER }],
    );
    assert.notEqual(rows[0].status, 'done');
  });

  it('überlässt das Senden der offenen App und meldet ihr die neue Reaktion', async () => {
    const messages = [];
    const indexedDB = await deviceWithReactions();
    const worker = runWorker(ENTRIES, {
      indexedDB,
      windows: [{ url: ORIGIN + '/rivals', postMessage: (message) => messages.push(message) }],
    });
    await worker.dispatch('notificationclick', click(`rival-react:${EVENT}:${TEMPLATE}`));
    assert.deepEqual(JSON.parse(JSON.stringify(messages)), [
      { type: 'RIVAL_REACTION_CHANGED', id: EVENT },
      { type: 'SYNC' },
    ]);
    assert.equal(worker.state.pushed.length, 0);
  });

  it('öffnet ohne Anmeldung oder bei ungültiger Aktion das Reaktionsblatt', async () => {
    const worker = runWorker(ENTRIES);
    await worker.dispatch('notificationclick', click(`rival-react:${EVENT}:${TEMPLATE}`));
    await worker.dispatch('notificationclick', click(`rival-react:${EVENT}:kein-uuid`));
    assert.deepEqual(worker.state.opened, [
      ORIGIN + '/rivals?event=' + EVENT,
      ORIGIN + '/rivals?event=' + EVENT,
    ]);
  });

  it('zeigt eine Reaktion während des Trainings als Toast in der App statt als Benachrichtigung', async () => {
    const messages = [];
    const reaction = {
      kind: 'rival-reaction',
      title: 'Sam',
      body: 'reagiert: 👏 Respekt!',
      tag: 'gp-rival-x',
      url: '/rivals',
    };
    const pushOf = (payload) => ({ data: { json: () => payload, text: () => '' } });
    const training = {
      url: ORIGIN + '/workout',
      focused: true,
      visibilityState: 'visible',
      postMessage: (message) => messages.push(message),
    };
    const worker = runWorker(ENTRIES, { windows: [training] });
    await worker.dispatch('push', pushOf(reaction));
    assert.deepEqual(JSON.parse(JSON.stringify(messages)), [
      { type: 'RIVAL_REACTION', title: 'Sam', body: 'reagiert: 👏 Respekt!' },
    ]);
    assert.equal(worker.state.notifications.length, 0);

    // Im Hintergrund oder außerhalb des Trainings: normale Benachrichtigung mit gleichem Tag
    training.focused = false;
    await worker.dispatch('push', pushOf(reaction));
    assert.equal(worker.state.notifications.length, 1);
    assert.equal(worker.state.notifications[0].options.tag, 'gp-rival-x');
  });
});
