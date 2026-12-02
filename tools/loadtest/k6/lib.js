// Gemeinsame Bausteine der k6-Szenarien (#126, ADR 0099). Jede virtuelle Person (VU) nutzt ein Testkonto aus
// state/sessions.json (Sitzungscookie und CSRF-Token aus `loadtest.mjs login`), es gibt keine Anmeldung im Lasttest.
// Anfragen tragen die Tags `kind` (read/write) und `name` (Routen-Vorlage), damit die Auswertung im Generator nach
// Lesen und Schreiben trennt; maßgeblich ist trotzdem die Messung am Server (evaluate.mjs).
import http from 'k6/http';
import { check } from 'k6';

export const BASE = (__ENV.GYMPRINT_URL || 'http://localhost:8080').replace(/\/$/, '');
const STATE = __ENV.LOADTEST_STATE || '../state';
export const SESSIONS = JSON.parse(open(`${STATE}/sessions.json`));
export const FIXTURES = JSON.parse(open(`${STATE}/fixtures.json`));
/** Folge-Nummer je Konto aus `loadtest.mjs cursors` (läuft vor jedem Lauf). */
export const CURSORS = (() => {
  try {
    return JSON.parse(open(`${STATE}/cursors.json`));
  } catch {
    return {};
  }
})();
export const PUSH_STUB = (__ENV.LOADTEST_PUSH_STUB_PUBLIC_URL || '').replace(/\/$/, '');
export const AI_STUB = (__ENV.LOADTEST_AI_STUB_PUBLIC_URL || '').replace(/\/$/, '');
/** UUID Version 4 (WebCrypto in k6). */
export const uuidv4 = () => crypto.randomUUID();

/**
 * Schwellen im Generator: nur Fehler und Prüfungen. Die Zeitziele aus TNFA-02 prüft `evaluate.mjs` am Server; die
 * Zeiten im Generator enthalten den Netzweg und stehen nur in der Zusammenfassung (Tags `kind:read`/`kind:write`).
 */
export const CLIENT_THRESHOLDS = {
  http_req_failed: ['rate<0.005'],
  checks: ['rate>0.99'],
};

/** Konto einer VU; `offset` verteilt Szenarien auf verschiedene Konten. */
export function account(offset = 0) {
  const entry = SESSIONS[(__VU - 1 + offset) % SESSIONS.length];
  const jar = http.cookieJar();
  if (!jar.cookiesForURL(BASE).SESSION) {
    for (const [name, value] of Object.entries(entry.cookies)) jar.set(BASE, name, value);
  }
  return entry;
}

function headers(entry) {
  return { 'content-type': 'application/json', accept: 'application/json', 'x-xsrf-token': entry.cookies['XSRF-TOKEN'] };
}

/** Lesen (GET) mit Routen-Vorlage als Name. */
export function read(entry, path, name, params = {}) {
  const response = http.get(`${BASE}${path}`, { headers: headers(entry), tags: { kind: 'read', name: name || path }, ...params });
  check(response, { [`${name || path} 2xx`]: (r) => r.status >= 200 && r.status < 300 });
  return response;
}

/** Schreiben (POST/PUT/DELETE) mit JSON. `expected` erlaubt weitere Statuscodes ohne Fehlerzählung. */
export function write(entry, method, path, body, name, expected = []) {
  const response = http.request(method, `${BASE}${path}`, body === undefined ? null : JSON.stringify(body), {
    headers: headers(entry),
    tags: { kind: 'write', name: name || path },
    responseCallback: http.expectedStatuses({ min: 200, max: 299 }, ...expected),
  });
  check(response, { [`${name || path} ok`]: (r) => (r.status >= 200 && r.status < 300) || expected.includes(r.status) });
  return response;
}

/** Operation für /api/sync/push wie aus der Warteschlange des Clients. */
export function operation(entity, id, op, patch) {
  return { idempotencyKey: uuidv4(), entity, id, op, patch, clientTs: new Date().toISOString() };
}

/** Stapel an /api/sync/push; prüft, dass jede Operation angewendet oder schon bekannt ist. */
export function push(entry, operations) {
  const response = write(entry, 'POST', '/api/sync/push', { operations }, '/api/sync/push');
  const ok = check(response, {
    'sync applied': (r) => {
      if (r.status !== 200) return false;
      const results = r.json('results') || [];
      return results.length === operations.length && results.every((x) => x.status === 'APPLIED');
    },
  });
  if (!ok && response.status === 200) {
    // Nur Status und Fehlerschlüssel, nie Inhalte
    const odd = (response.json('results') || []).filter((x) => x.status !== 'APPLIED').map((x) => `${x.status} ${x.errorKey || ''}`);
    console.warn(`sync: ${operations.map((o) => `${o.entity}/${o.op}`).join(',')} -> ${odd.join('; ')}`);
  }
  return response;
}

export const pick = (list) => list[Math.floor(Math.random() * list.length)];
export const between = (min, max) => min + Math.random() * (max - min);

/** Ein Satz, wie ihn der Client im Zustand des laufenden Trainings speichert. */
export function loggedSet(weightKg, reps) {
  return { id: uuidv4(), weightKg, reps, setType: 'normal', inputMethod: 'tap', completedAt: new Date().toISOString() };
}

export function workoutExercise(exercise, sets = []) {
  return { id: uuidv4(), exerciseId: exercise.id, exerciseName: exercise.name, trackingType: 'reps_weight', targets: [], loggedSets: sets };
}

/** Aktuelle Folge-Nummer der Änderungen, ab dem Stand aus `cursors.json`, damit danach nur neue gelesen werden. */
export function latestCursor(entry) {
  let since = CURSORS[entry.index] ?? 0;
  for (let more = true; more; ) {
    const page = read(entry, `/api/sync/changes?since=${since}&limit=1000`, '/api/sync/changes');
    since = page.json('next');
    more = page.json('more');
  }
  return since;
}
