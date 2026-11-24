/**
 * Service Worker von Gymprint (#38, ADR 0013). Bewusst ohne Bibliothek: Vorab-Cache, Navigation
 * mit Rückfall auf die App-Shell und Update nur auf Wunsch der Seite. Synchronisation (#50),
 * Web Push und Share Target (#63) bauen hierauf auf.
 *
 * `tools/sw-build.mjs` übersetzt diese Datei und ersetzt die Platzhalter durch die Liste der
 * Dateien des Builds und deren Version.
 */

interface PrecacheEntry {
  /** Pfad ab Wurzel, z. B. `/main-XI23RQDE.js`. */
  readonly url: string;
  /** Inhaltsprüfsumme; bei Dateien mit Hash im Namen `null`. */
  readonly revision: string | null;
}

const sw = self as unknown as ServiceWorkerGlobalScope;

const PRECACHE = '__GP_PRECACHE__' as unknown as readonly PrecacheEntry[];
const VERSION = '__GP_VERSION__';

const CACHE_PREFIX = 'gp-precache-';
const CACHE_NAME = CACHE_PREFIX + VERSION;
/** App-Shell für alle Navigationen ohne Netz. */
const SHELL = '/index.html';
/** So lange wartet eine Navigation auf das Netz, bevor die gespeicherte Shell startet. */
const NAVIGATION_TIMEOUT_MS = 3000;
/** Pfade, die immer der Server beantwortet (API, Anmeldung, Betrieb). */
const SERVER_PREFIXES = ['/api', '/oauth2', '/login', '/logout', '/management', '/error'];

const precached = new Set(PRECACHE.map((entry) => entry.url));

function isServerPath(path: string): boolean {
  return SERVER_PREFIXES.some((prefix) => path === prefix || path.startsWith(prefix + '/'));
}

sw.addEventListener('install', (event) => {
  // Kein skipWaiting: Die neue Version wartet, bis die Seite sie freigibt (Update-Hinweis).
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        PRECACHE.map(async ({ url }) => {
          const response = await fetch(url, { cache: 'no-cache', credentials: 'same-origin' });
          if (!response.ok) throw new Error(`Precache ${url}: ${response.status}`);
          await cache.put(url, response);
        }),
      ),
    ),
  );
});

sw.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
            .map((key) => caches.delete(key)),
        ),
      )
      .then(() => sw.clients.claim()),
  );
});

sw.addEventListener('message', (event) => {
  const data = event.data as { type?: string } | null;
  if (data?.type === 'SKIP_WAITING') {
    void sw.skipWaiting();
  } else if (data?.type === 'GET_VERSION') {
    event.ports[0]?.postMessage({ version: VERSION });
  }
});

sw.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== sw.location.origin || isServerPath(url.pathname)) return;

  if (request.mode === 'navigate') {
    event.respondWith(navigate(request));
  } else if (precached.has(url.pathname)) {
    event.respondWith(fromPrecache(request, url.pathname));
  }
});

/** Netz zuerst (frische CSP-Nonce, neue Version), ohne Netz oder nach Zeitlimit die Shell. */
async function navigate(request: Request): Promise<Response> {
  const network = fetch(request);
  try {
    return await withTimeout(network, NAVIGATION_TIMEOUT_MS);
  } catch {
    const shell = await caches.match(SHELL, { cacheName: CACHE_NAME });
    return shell ?? network;
  }
}

async function fromPrecache(request: Request, path: string): Promise<Response> {
  const cached = await caches.match(path, { cacheName: CACHE_NAME });
  return cached ?? fetch(request);
}

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('timeout')), ms);
    promise.then(
      (value) => {
        clearTimeout(timer);
        resolve(value);
      },
      (error: unknown) => {
        clearTimeout(timer);
        reject(error instanceof Error ? error : new Error(String(error)));
      },
    );
  });
}
