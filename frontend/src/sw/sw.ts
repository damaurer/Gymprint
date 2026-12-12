/**
 * Service Worker von Gymprint (#38, ADR 0013). Bewusst ohne Bibliothek: Vorab-Cache, Navigation
 * mit Rückfall auf die App-Shell, Update nur auf Wunsch der Seite und Background Sync der Warteschlange (#50).
 * Share Target für Plandateien (#63), Aktion „Satz abschließen“ der Pausen-Benachrichtigung (#66), Web Push
 * (#91, ADR 0064), Reaktionen aus der Benachrichtigung (#119, ADR 0092) und Animationen der Übungen (ADR 0118).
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
  const url = new URL(request.url);
  if (
    request.method === 'POST' &&
    url.origin === sw.location.origin &&
    url.pathname === SHARE_TARGET
  ) {
    event.respondWith(receiveSharedFile(request));
    return;
  }
  if (request.method !== 'GET') return;
  if (url.origin !== sw.location.origin || isServerPath(url.pathname)) return;

  if (isVoiceFile(url)) {
    event.respondWith(fromVoiceCache(request, url.pathname));
  } else if (url.pathname.startsWith(EXERCISE_MEDIA)) {
    event.respondWith(exerciseMedia(request, url.pathname));
  } else if (request.mode === 'navigate') {
    event.respondWith(navigate(request));
  } else if (precached.has(url.pathname)) {
    event.respondWith(fromPrecache(request, url.pathname));
  }
});

/**
 * Netz zuerst (frische CSP-Nonce), ohne Netz, nach Zeitlimit oder bei Serverfehlern die gespeicherte Shell.
 * Gehört die Antwort des Netzes schon zu einer neueren Version, startet ebenfalls die gespeicherte Shell: Sonst liefe
 * neuer Code mit den gespeicherten Übersetzungen und Symbolen der alten Version, und die neue Version wäre ohne
 * Bestätigung und ohne die Sicherung aus `beforeActivate` aktiv (ADR 0013).
 */
async function navigate(request: Request): Promise<Response> {
  const network = fetch(request);
  let response: Response;
  try {
    response = await withTimeout(network, NAVIGATION_TIMEOUT_MS);
  } catch {
    return (await cachedShell()) ?? network;
  }
  if (response.status >= 500 || !(await belongsToThisVersion(response))) {
    return (await cachedShell()) ?? response;
  }
  return response;
}

function cachedShell(): Promise<Response | undefined> {
  return caches.match(SHELL, { cacheName: CACHE_NAME });
}

/** Ob alle Skripte und Stile, die eine HTML-Antwort lädt, zu dieser Version gehören. */
async function belongsToThisVersion(response: Response): Promise<boolean> {
  if (!response.ok || !(response.headers.get('Content-Type') ?? '').startsWith('text/html'))
    return true;
  const html = await response.clone().text();
  // index.html hat `<base href="/">`; relative Pfade gelten deshalb ab der Wurzel.
  const base = sw.location.origin + '/';
  return [...html.matchAll(/<(?:script|link)\b[^>]*?\b(?:src|href)="([^"]+\.(?:js|css))"/g)]
    .map((match) => new URL(match[1], base))
    .filter((url) => url.origin === sw.location.origin)
    .every((url) => precached.has(url.pathname));
}

async function fromPrecache(request: Request, path: string): Promise<Response> {
  const cached = await caches.match(path, { cacheName: CACHE_NAME });
  return cached ?? fetch(request);
}

// --- Sprachpaket (#73, ADR 0046) ------------------------------------------------------------------------------------

/** Ablage des Sprachpakets; schreibt nur `VoicePackageStore` der Seite, die Aktivierung räumt sie nicht auf. */
const VOICE_CACHE = 'gp-voice';
/** Die Listen fragt die Seite immer beim Server ab (neue Fassung erkennen). */
const VOICE_LISTS = new Set(['/voice/runtime.json', '/voice/models/model.json']);

/** Dateien des Pakets ohne Abfrageteil; mit `?sha=` lädt die Seite selbst und geht am Cache vorbei. */
function isVoiceFile(url: URL): boolean {
  return url.pathname.startsWith('/voice/') && !url.search && !VOICE_LISTS.has(url.pathname);
}

/** Geladene Dateien aus der Ablage (offline), sonst vom Netz (Sprachpaket noch nicht oder nur teilweise geladen). */
async function fromVoiceCache(request: Request, path: string): Promise<Response> {
  const cached = await caches.match(path, { cacheName: VOICE_CACHE });
  return cached ?? fetch(request);
}

// --- Animationen der Übungen (ADR 0118) -----------------------------------------------------------------------------

/** Ordner der Animationen (`EXERCISE_MEDIA_BASE` im Client). */
const EXERCISE_MEDIA = '/exercise-media/';
const EXERCISE_MEDIA_MANIFEST = EXERCISE_MEDIA + 'manifest.json';
/** Eigene Ablage; die Aktivierung einer neuen Version räumt sie nicht auf, Dateinamen tragen ihre Prüfsumme. */
const EXERCISE_MEDIA_CACHE = 'gp-exercise-media';
/** Obergrenze der Ablage in Dateien (Clip und Standbild je Übung, etwa 60 KB je Clip); die ältesten gehen zuerst. */
const EXERCISE_MEDIA_MAX_FILES = 600;

/**
 * Manifest: Netz zuerst, offline das gespeicherte. Clips und Standbilder: gespeichert zuerst, sonst einmal ganz laden
 * und ablegen. Browser fragen Videos in Stücken (`Range`); die Antwort schneidet das Stück aus der ganzen Datei, weil
 * der Cache keine Teilantworten (206) aufnimmt.
 */
async function exerciseMedia(request: Request, path: string): Promise<Response> {
  const cache = await caches.open(EXERCISE_MEDIA_CACHE);
  if (path === EXERCISE_MEDIA_MANIFEST) {
    try {
      const response = await fetch(path, { cache: 'no-cache', credentials: 'same-origin' });
      if (response.ok) await cache.put(path, response.clone());
      return response;
    } catch (error) {
      const cached = await cache.match(path);
      if (cached) return cached;
      throw error;
    }
  }
  let file = await cache.match(path);
  if (!file) {
    const response = await fetch(path, { credentials: 'same-origin' });
    if (response.status !== 200) return response;
    await cache.put(path, response.clone());
    void trimExerciseMedia(cache);
    file = response;
  }
  return partial(request, file);
}

/** Teilantwort für `Range: bytes=a-b` (auch `a-` und `-n`), sonst die ganze Datei. */
async function partial(request: Request, file: Response): Promise<Response> {
  const range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get('Range') ?? '');
  if (!range) return file;
  const body = await file.arrayBuffer();
  const size = body.byteLength;
  let start = range[1] ? Number(range[1]) : size - Number(range[2]);
  let end = range[1] && range[2] ? Number(range[2]) : size - 1;
  start = Math.max(0, start);
  end = Math.min(end, size - 1);
  if (!(start <= end) || start >= size) {
    return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${size}` } });
  }
  const headers = new Headers(file.headers);
  headers.set('Content-Range', `bytes ${start}-${end}/${size}`);
  headers.set('Content-Length', String(end - start + 1));
  return new Response(body.slice(start, end + 1), { status: 206, headers });
}

async function trimExerciseMedia(cache: Cache): Promise<void> {
  const keys = await cache.keys();
  const files = keys.filter((key) => !key.url.endsWith(EXERCISE_MEDIA_MANIFEST));
  await Promise.all(
    files
      .slice(0, Math.max(0, files.length - EXERCISE_MEDIA_MAX_FILES))
      .map((key) => cache.delete(key)),
  );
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

// --- Share Target (#63) -------------------------------------------------------------------------------------------

/** `share_target.action` im Manifest. */
const SHARE_TARGET = '/share-target';
/** Eigener Cache für die übergebene Datei; `PlanFileService.takeSharedFile` liest und leert ihn. */
const SHARE_CACHE = 'gp-share-target';
const SHARE_ENTRY = '/share-target/file';
const SHARE_REDIRECT = '/plans?import=shared';
/** Größer ist keine Plandatei (`PLAN_FILE_MAX_BYTES`). */
const SHARE_MAX_BYTES = 1024 * 1024;

/**
 * „Teilen → Gymprint“: Das System schickt die Datei per POST (`multipart/form-data`, Feld `file`). Sie landet nur im
 * Cache dieses Geräts, nie beim Server; dann öffnet die Planliste den Import-Dialog. Fehlt die Datei oder ist sie zu
 * groß, bleibt der Cache leer und der Dialog meldet das.
 */
async function receiveSharedFile(request: Request): Promise<Response> {
  const cache = await caches.open(SHARE_CACHE);
  await cache.delete(SHARE_ENTRY);
  try {
    const form = await request.formData();
    const file = form.get('file');
    if (file instanceof Blob && typeof file !== 'string' && file.size <= SHARE_MAX_BYTES) {
      const name = 'name' in file && typeof file.name === 'string' ? file.name : 'plan.json';
      await cache.put(
        SHARE_ENTRY,
        new Response(file, {
          headers: {
            'Content-Type': 'application/json',
            'X-Gp-File-Name': encodeURIComponent(name),
          },
        }),
      );
    }
  } catch {
    // Kein lesbares Formular: Der Dialog meldet, dass keine Datei ankam
  }
  return Response.redirect(new URL(SHARE_REDIRECT, sw.location.origin).href, 303);
}

// --- Background Sync (#50, ADR 0025) -------------------------------------------------------------------------------

/** Tag aus `sync.service.ts`; die App meldet ihn nach jeder lokalen Änderung an. */
const SYNC_TAG = 'gymprint-sync';
/** Kleine Datenbank mit CSRF-Token und dem Namen der Datenbank der angemeldeten Person (`csrf-store.ts`). */
const SESSION_DB = 'gymprint-session';
const SESSION_STORE = 'csrf';
const PUSH_BATCH_SIZE = 200;

interface SyncEventLike extends ExtendableEvent {
  readonly tag: string;
}

interface OutboxRow {
  idempotencyKey: string;
  entity: string;
  id: string;
  baseVersion?: number;
  op: string;
  patch?: unknown;
  fieldClock?: unknown;
  clientTs: string;
  status: string;
  attempts?: number;
}

sw.addEventListener('sync' as 'message', (event: Event) => {
  const sync = event as unknown as SyncEventLike;
  if (sync.tag === SYNC_TAG) sync.waitUntil(backgroundSync());
});

/**
 * Ist die App offen, gleicht sie selbst ab, auch wenn dieser Service Worker sie (noch) nicht steuert. Sonst überträgt
 * der Service Worker die Warteschlange und markiert die gesendeten Operationen wie die App als „sending“, damit die
 * App spätere Änderungen nicht mehr in sie zusammenfasst (der Server wiederholt zu einem Schlüssel nur das gespeicherte
 * Ergebnis, die zusammengefasste Änderung ginge verloren). Die Antworten wertet die App beim nächsten Öffnen aus, wenn
 * sie dieselben Operationen erneut sendet (Idempotenz, ADR 0023). Bei 5xx versucht es der Browser später erneut.
 */
async function backgroundSync(): Promise<void> {
  const windows = await sw.clients.matchAll({ type: 'window', includeUncontrolled: true });
  if (windows.length > 0) {
    for (const client of windows) client.postMessage({ type: 'SYNC' });
    return;
  }
  const session = await openExisting(SESSION_DB);
  if (!session) return;
  const [token, dataDb] = await Promise.all([
    read<string>(session, SESSION_STORE, 'token'),
    read<string>(session, SESSION_STORE, 'dataDb'),
  ]).finally(() => session.close());
  if (typeof token !== 'string' || typeof dataDb !== 'string') return;

  const data = await openExisting(dataDb);
  if (!data) return;
  const rows = await takeOutbox(data).finally(() => data.close());
  const operations = rows.map(
    ({ idempotencyKey, entity, id, baseVersion, op, patch, fieldClock, clientTs }) => ({
      idempotencyKey,
      entity,
      id,
      baseVersion,
      op,
      patch,
      fieldClock,
      clientTs,
    }),
  );
  if (operations.length === 0) return;

  const response = await fetch('/api/sync/push', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token },
    body: JSON.stringify({ operations }),
  });
  if (response.status >= 500) throw new Error(`push ${response.status}`);
}

/** In Reihenfolge, aber nichts hinter einer abgelehnten Operation am selben Objekt (wie in der App). */
function sendable(rows: OutboxRow[]): OutboxRow[] {
  const blocked = new Set<string>();
  return rows.filter((row) => {
    const object = row.entity + '/' + row.id;
    if (row.status === 'failed') blocked.add(object);
    return !blocked.has(object);
  });
}

/** Öffnet eine vorhandene Datenbank, ohne sie anzulegen; `null`, wenn es sie nicht gibt. */
function openExisting(name: string): Promise<IDBDatabase | null> {
  return new Promise((resolve, reject) => {
    let created = false;
    const request = indexedDB.open(name);
    request.onupgradeneeded = () => {
      created = true;
      request.transaction?.abort();
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => (created ? resolve(null) : reject(request.error));
  });
}

function read<T>(db: IDBDatabase, store: string, key: string): Promise<T | undefined> {
  return new Promise((resolve, reject) => {
    if (!db.objectStoreNames.contains(store)) return resolve(undefined);
    const request = db.transaction(store, 'readonly').objectStore(store).get(key);
    request.onsuccess = () => resolve(request.result as T | undefined);
    request.onerror = () => reject(request.error);
  });
}

/**
 * Liest die nächsten Operationen der Warteschlange und markiert sie in derselben Transaktion als „sending“ mit einem
 * Versuch mehr (wie `SyncService.push`), damit keine lokale Änderung dazwischen in sie zusammengefasst wird.
 */
function takeOutbox(db: IDBDatabase): Promise<OutboxRow[]> {
  return new Promise((resolve, reject) => {
    if (!db.objectStoreNames.contains('outbox')) return resolve([]);
    const tx = db.transaction('outbox', 'readwrite');
    const store = tx.objectStore('outbox');
    let rows: OutboxRow[] = [];
    const request = store.getAll();
    request.onsuccess = () => {
      rows = sendable(request.result as OutboxRow[]).slice(0, PUSH_BATCH_SIZE);
      for (const row of rows)
        store.put({ ...row, status: 'sending', attempts: (row.attempts ?? 0) + 1 });
    };
    tx.oncomplete = () => resolve(rows);
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

// --- Pausen-Benachrichtigung (#66, FA-LOG-07, E-32) ----------------------------------------------------------------

/** Wie in `rest-notification.service.ts`. */
const REST_TAG = 'gp-rest';
const COMPLETE_SET_ACTION = 'complete-set';
const ACTIVE_WORKOUT = 'active-workout';
const WORKOUT_URL = '/workout';

interface RestNotificationData {
  kind: 'rest';
  workoutId: string;
  guard: { exerciseIndex: number; setIndex: number; restStartedAt: string };
  setId: string;
  state: WorkoutStateLike;
  restSeconds: number;
  language: string;
  followUp: { title: string; body: string };
}

interface LoggedSetLike {
  id: string;
  completedAt?: string;
  [field: string]: unknown;
}

interface WorkoutStateLike {
  exercises: { id: string; loggedSets?: LoggedSetLike[]; [field: string]: unknown }[];
  currentIndex: number;
  rest?: { startedAt: string; endsAt: string; seconds: number };
  lastInputAt?: string;
}

interface WorkoutRecord {
  id: string;
  version?: number;
  fieldClock?: Record<string, string>;
  state?: WorkoutStateLike;
  [field: string]: unknown;
}

interface NotificationEventLike extends ExtendableEvent {
  readonly action: string;
  readonly notification: Notification;
}

sw.addEventListener('notificationclick' as 'message', (event: Event) => {
  const click = event as unknown as NotificationEventLike;
  const data = click.notification.data as
    RestNotificationData | { kind?: string; url?: string } | null;
  click.notification.close();
  if (click.action === COMPLETE_SET_ACTION && data?.kind === 'rest') {
    click.waitUntil(
      completeFromNotification(data as RestNotificationData).then((done) =>
        done ? undefined : openApp(WORKOUT_URL),
      ),
    );
  } else if (data?.kind === 'push' && parseReactAction(click.action)) {
    // Reaktion aus der Benachrichtigung (#119): ohne die App zu öffnen; geht das nicht, das Reaktionsblatt
    const push = data as PushNotificationData;
    click.waitUntil(
      reactFromNotification(parseReactAction(click.action)!).then((done) =>
        done ? undefined : openApp(pushTarget(push.url)),
      ),
    );
  } else if (data?.kind === 'push') {
    // Web Push (#91): Ziel der Aktion oder der Nachricht, nur interne Routen aus der Erlaubnisliste
    const push = data as PushNotificationData;
    const action = push.actions?.find((entry) => entry.action === click.action);
    click.waitUntil(openApp(pushTarget(action?.url ?? push.url)));
  } else {
    const url = data && 'url' in data && typeof data.url === 'string' ? data.url : WORKOUT_URL;
    click.waitUntil(openApp(url));
  }
});

/** Holt ein offenes Fenster der App nach vorn oder öffnet eins. */
async function openApp(url: string): Promise<void> {
  const windows = await sw.clients.matchAll({ type: 'window', includeUncontrolled: true });
  const target = new URL(url, sw.location.origin).href;
  const existing = windows[0] as WindowClient | undefined;
  if (existing) {
    const focused = await existing.focus().catch(() => existing);
    if (focused.url !== target) await focused.navigate(target).catch(() => undefined);
    return;
  }
  await sw.clients.openWindow(target);
}

/**
 * „Satz abschließen“ aus der Benachrichtigung: Der nächste Stand kommt fertig aus der App (gleiche Fachlogik wie beim
 * Tippen); hier wird nur geprüft, ob das Training noch in derselben Pause steht, dann werden Abschlusszeit, letzte
 * Eingabe und die neue Pause gesetzt und Stand und Operation in einer Transaktion geschrieben, wie `LocalStore.write`
 * es tut. Danach überträgt der Background Sync bzw. die offene App. `false`, wenn nicht geschrieben wurde.
 */
async function completeFromNotification(data: RestNotificationData): Promise<boolean> {
  const session = await openExisting(SESSION_DB);
  if (!session) return false;
  const dataDb = await read<string>(session, SESSION_STORE, 'dataDb').finally(() =>
    session.close(),
  );
  if (typeof dataDb !== 'string') return false;
  const db = await openExisting(dataDb);
  if (!db) return false;
  if (!db.objectStoreNames.contains(ACTIVE_WORKOUT) || !db.objectStoreNames.contains('outbox')) {
    db.close();
    return false;
  }

  const at = new Date();
  const now = at.toISOString();
  const state = completedState(data, at);
  const written = await new Promise<boolean>((resolve, reject) => {
    const tx = db.transaction([ACTIVE_WORKOUT, 'outbox'], 'readwrite');
    let ok = false;
    const request = tx.objectStore(ACTIVE_WORKOUT).get(data.workoutId);
    request.onsuccess = () => {
      const record = request.result as WorkoutRecord | undefined;
      if (!record || !stillResting(record.state, data)) {
        tx.abort();
        return;
      }
      const expandedExerciseId = state.exercises[state.currentIndex]?.id ?? null;
      const clocks = { state: now, expandedExerciseId: now };
      tx.objectStore(ACTIVE_WORKOUT).put({
        ...record,
        state,
        expandedExerciseId,
        fieldClock: { ...record.fieldClock, ...clocks },
      });
      const entry: Record<string, unknown> = {
        idempotencyKey: crypto.randomUUID(),
        entity: ACTIVE_WORKOUT,
        id: data.workoutId,
        op: 'UPDATE',
        patch: { state, expandedExerciseId },
        fieldClock: clocks,
        clientTs: now,
        status: 'pending',
        attempts: 0,
      };
      if (record.version !== undefined) entry['baseVersion'] = record.version;
      tx.objectStore('outbox').add(entry);
      ok = true;
    };
    tx.oncomplete = () => resolve(ok);
    tx.onabort = () => resolve(false);
    tx.onerror = () => reject(tx.error);
  }).finally(() => db.close());
  if (!written) return false;

  await sw.registration
    .showNotification(data.followUp.title, {
      tag: REST_TAG,
      body: data.followUp.body.replace('{end}', clockTime(state.rest?.endsAt, data.language)),
      icon: '/icons/icon-192.png',
      silent: true,
      data: { kind: 'open', url: WORKOUT_URL },
    })
    .catch(() => undefined);
  const windows = await sw.clients.matchAll({ type: 'window' });
  for (const client of windows) client.postMessage({ type: 'WORKOUT_CHANGED', id: data.workoutId });
  await backgroundSync().catch(() => undefined);
  return true;
}

/** Steht das Training noch in der Pause, für die die Benachrichtigung galt, und ist der Satz noch offen? */
function stillResting(state: WorkoutStateLike | undefined, data: RestNotificationData): boolean {
  const exercise = state?.exercises?.[data.guard.exerciseIndex];
  const sets = exercise?.loggedSets ?? [];
  return (
    state?.rest?.startedAt === data.guard.restStartedAt &&
    sets.length === data.guard.setIndex &&
    !sets.some((set) => set.id === data.setId)
  );
}

/** Der vorberechnete Stand mit den echten Zeitpunkten; Eingabeweg „Benachrichtigung“ setzt schon die App. */
function completedState(data: RestNotificationData, at: Date): WorkoutStateLike {
  const now = at.toISOString();
  const exercises = data.state.exercises.map((exercise) => ({
    ...exercise,
    loggedSets: (exercise.loggedSets ?? []).map((set) =>
      set.id === data.setId ? { ...set, completedAt: now } : set,
    ),
  }));
  const state: WorkoutStateLike = { ...data.state, exercises, lastInputAt: now };
  delete state.rest;
  if (data.restSeconds > 0) {
    state.rest = {
      startedAt: now,
      endsAt: new Date(at.getTime() + data.restSeconds * 1000).toISOString(),
      seconds: data.restSeconds,
    };
  }
  return state;
}

function clockTime(iso: string | undefined, language: string): string {
  if (!iso) return '';
  try {
    return new Intl.DateTimeFormat(language, { hour: '2-digit', minute: '2-digit' }).format(
      new Date(iso),
    );
  } catch {
    return new Date(iso).toISOString().slice(11, 16);
  }
}

// --- Web Push (#91, ADR 0064) --------------------------------------------------------------------------------------

/** Wie `PUSH_ROUTES` in `core/notifications/push.ts`: Bereiche, die eine Benachrichtigung öffnen darf. */
const PUSH_ROUTES = [
  '',
  'workout',
  'history',
  'coach',
  'plans',
  'program',
  'rivals',
  'statistics',
  'gyms',
  'settings',
];

interface PushPayload {
  kind?: string;
  title?: string;
  body?: string;
  url?: string;
  tag?: string;
  actions?: { action: string; title: string; url?: string | null }[];
}

interface PushNotificationData {
  kind: 'push';
  type: string;
  url: string;
  actions?: { action: string; url?: string | null }[];
}

interface PushEventLike extends ExtendableEvent {
  readonly data: { json(): unknown; text(): string } | null;
}

interface PushSubscriptionChangeEventLike extends ExtendableEvent {
  readonly oldSubscription: PushSubscription | null;
  readonly newSubscription: PushSubscription | null;
}

/** Interne Route aus der Erlaubnisliste, sonst die Startseite (wie `pushTarget`). */
function pushTarget(url: unknown): string {
  if (typeof url !== 'string' || !url.startsWith('/') || url.startsWith('//') || url.includes('\\'))
    return '/';
  const area = url.slice(1).split(/[/?#]/)[0];
  return PUSH_ROUTES.includes(area) ? url : '/';
}

/**
 * Eine Nachricht vom Server. Bei `userVisibleOnly` muss jede Nachricht eine Benachrichtigung zeigen; ist die Nutzlast
 * unlesbar, erscheint deshalb ein allgemeiner Hinweis, der die App öffnet.
 */
sw.addEventListener('push' as 'message', (event: Event) => {
  const push = event as unknown as PushEventLike;
  push.waitUntil(receivePush(readPush(push)));
});

/**
 * Reaktionen während des Trainings (#119, docs/04 §5.7): Ist die App im Vordergrund im Training, zeigt sie die Reaktion
 * als kurzen Toast oben, ohne Ton und ohne Systembenachrichtigung (die Erfassung bleibt frei). Sonst wie jede Nachricht.
 */
async function receivePush(payload: PushPayload): Promise<void> {
  if (payload.kind === RIVAL_REACTION_KIND) {
    const windows = (await sw.clients.matchAll({ type: 'window' })) as readonly WindowClient[];
    const training = windows.find(
      (client) =>
        client.focused &&
        client.visibilityState === 'visible' &&
        new URL(client.url).pathname.startsWith(WORKOUT_URL),
    );
    if (training) {
      training.postMessage({
        type: RIVAL_REACTION_MESSAGE,
        title: payload.title,
        body: payload.body,
      });
      return;
    }
  }
  await showPush(payload);
}

function readPush(event: PushEventLike): PushPayload {
  try {
    const value = event.data?.json();
    return value && typeof value === 'object' ? (value as PushPayload) : {};
  } catch {
    return {};
  }
}

async function showPush(payload: PushPayload): Promise<void> {
  const options: NotificationOptions & { actions?: { action: string; title: string }[] } = {
    body: typeof payload.body === 'string' ? payload.body : '',
    tag: typeof payload.tag === 'string' ? payload.tag : 'gp-push',
    icon: '/icons/icon-192.png',
    badge: '/icons/badge-72.png',
    data: {
      kind: 'push',
      type: typeof payload.kind === 'string' ? payload.kind : 'unknown',
      url: pushTarget(payload.url),
      actions: payload.actions?.map(({ action, url }) => ({ action, url })),
    } satisfies PushNotificationData,
  };
  if (Array.isArray(payload.actions) && payload.actions.length > 0) {
    options.actions = payload.actions.map(({ action, title }) => ({ action, title }));
  }
  await sw.registration.showNotification(
    typeof payload.title === 'string' && payload.title ? payload.title : 'Gymprint',
    options,
  );
}

// --- Reaktionen aus der Benachrichtigung (#119, ADR 0092) ---------------------------------------------------------

/** Wie `REACT_ACTION`, `RIVAL_REACTION_ENTITY` und die Nachrichten in `core/rivals/`. */
const REACT_ACTION = 'rival-react';
const RIVAL_REACTION = 'rival-reaction';
const RIVAL_REACTION_KIND = 'rival-reaction';
const RIVAL_REACTION_MESSAGE = 'RIVAL_REACTION';
const RIVAL_REACTION_CHANGED = 'RIVAL_REACTION_CHANGED';
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** `rival-react:<Mitteilung>:<Vorlage>` wie `parseReactAction`. */
function parseReactAction(action: string): { eventId: string; templateId: string } | null {
  const parts = typeof action === 'string' ? action.split(':') : [];
  if (parts.length !== 3 || parts[0] !== REACT_ACTION) return null;
  return UUID_PATTERN.test(parts[1]!) && UUID_PATTERN.test(parts[2]!)
    ? { eventId: parts[1]!, templateId: parts[2]! }
    : null;
}

interface ReactionRecord {
  id: string;
  templateId?: string;
  version?: number;
  fieldClock?: Record<string, string>;
  [field: string]: unknown;
}

/**
 * Schreibt die Reaktion wie `LocalStore.write` (Stand und Operation in einer Transaktion) in die Datenbank der
 * angemeldeten Person und sendet die Warteschlange sofort, mit Sitzungscookie und CSRF-Token (`backgroundSync`). Ohne
 * Netz oder mit abgelaufener Sitzung bleibt sie in der Warteschlange und geht beim nächsten Öffnen bzw. über Background
 * Sync hinaus. `false`, wenn nichts geschrieben wurde (abgemeldet, ältere App).
 */
async function reactFromNotification(choice: {
  eventId: string;
  templateId: string;
}): Promise<boolean> {
  const session = await openExisting(SESSION_DB);
  if (!session) return false;
  const dataDb = await read<string>(session, SESSION_STORE, 'dataDb').finally(() =>
    session.close(),
  );
  if (typeof dataDb !== 'string') return false;
  const db = await openExisting(dataDb);
  if (!db) return false;
  if (!db.objectStoreNames.contains(RIVAL_REACTION) || !db.objectStoreNames.contains('outbox')) {
    db.close();
    return false;
  }
  const now = new Date().toISOString();
  const written = await new Promise<boolean>((resolve, reject) => {
    const tx = db.transaction([RIVAL_REACTION, 'outbox'], 'readwrite');
    let ok = false;
    const request = tx.objectStore(RIVAL_REACTION).get(choice.eventId);
    request.onsuccess = () => {
      const existing = request.result as ReactionRecord | undefined;
      ok = true;
      if (existing?.templateId === choice.templateId) return;
      tx.objectStore(RIVAL_REACTION).put({
        ...existing,
        id: choice.eventId,
        templateId: choice.templateId,
        fieldClock: { ...existing?.fieldClock, templateId: now },
      });
      const entry: Record<string, unknown> = {
        idempotencyKey: crypto.randomUUID(),
        entity: RIVAL_REACTION,
        id: choice.eventId,
        op: existing ? 'UPDATE' : 'CREATE',
        patch: { templateId: choice.templateId },
        fieldClock: { templateId: now },
        clientTs: now,
        status: 'pending',
        attempts: 0,
      };
      if (existing?.version !== undefined) entry['baseVersion'] = existing.version;
      tx.objectStore('outbox').add(entry);
    };
    tx.oncomplete = () => resolve(ok);
    tx.onabort = () => resolve(false);
    tx.onerror = () => reject(tx.error);
  }).finally(() => db.close());
  if (!written) return false;

  const windows = await sw.clients.matchAll({ type: 'window' });
  for (const client of windows)
    client.postMessage({ type: RIVAL_REACTION_CHANGED, id: choice.eventId });
  try {
    await backgroundSync();
  } catch {
    // Kein Netz: später über Background Sync, spätestens beim nächsten Öffnen der App
    const registration = sw.registration as ServiceWorkerRegistration & {
      sync?: { register(tag: string): Promise<void> };
    };
    await registration.sync?.register(SYNC_TAG).catch(() => undefined);
  }
  return true;
}

/**
 * Der Browser hat das Abonnement erneuert oder verloren: neu abonnieren (gleicher VAPID-Schlüssel) und dem Server mit
 * dem alten Endpoint melden, damit das Gerät seine Bezeichnung behält (CSRF aus `gymprint-session`, #42). Kennt der
 * Server den alten Endpoint nicht mehr (Gerät entfernt), bleibt es abgemeldet.
 */
sw.addEventListener('pushsubscriptionchange' as 'message', (event: Event) => {
  const change = event as unknown as PushSubscriptionChangeEventLike;
  change.waitUntil(renewSubscription(change).catch(() => undefined));
});

async function renewSubscription(change: PushSubscriptionChangeEventLike): Promise<void> {
  const previous = change.oldSubscription;
  const key = previous?.options.applicationServerKey;
  const renewed =
    change.newSubscription ??
    (key
      ? await sw.registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: key,
        })
      : null);
  if (!renewed || !previous) return;

  const session = await openExisting(SESSION_DB);
  if (!session) return;
  const token = await read<string>(session, SESSION_STORE, 'token').finally(() => session.close());
  if (typeof token !== 'string') return;
  const keys = renewed.toJSON().keys ?? {};
  const response = await fetch('/api/push/subscriptions', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token },
    body: JSON.stringify({
      endpoint: renewed.endpoint,
      keys: { p256dh: keys['p256dh'], auth: keys['auth'] },
      previousEndpoint: previous.endpoint,
    }),
  });
  if (response.status === 404) await renewed.unsubscribe();
}
