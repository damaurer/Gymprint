// Kontrahenten-Mitteilungen (#126, TNFA-15): 20 Personen mit je 100 Kontrahenten beginnen innerhalb einer Minute ein
// Training. 95 % der Mitteilungen erreichen den Push-Stub innerhalb von 10 Sekunden, keine kommt doppelt; die Outbox
// ist nie länger als 1 Minute im Rückstand (am Server: gymprint_rival_outbox_oldest_seconds, evaluate.mjs).
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

import { CLIENT_THRESHOLDS, FIXTURES, PUSH_STUB, SESSIONS, operation, pick, push, uuidv4, workoutExercise } from '../lib.js';

const HUBS = FIXTURES.rivalHubs || [];
const latency = new Trend('rival_push_latency', true);
const duplicates = new Counter('rival_push_duplicates');
const received = new Counter('rival_push_received');

export const options = {
  scenarios: {
    start: { executor: 'per-vu-iterations', vus: Math.max(1, HUBS.length), iterations: 1, maxDuration: '2m' },
  },
  thresholds: {
    http_req_failed: CLIENT_THRESHOLDS.http_req_failed,
    rival_push_latency: ['p(95)<10000'],
    rival_push_duplicates: ['count==0'],
    rival_push_received: ['count>0'],
  },
};

export function setup() {
  if (!PUSH_STUB) throw new Error('LOADTEST_PUSH_STUB_PUBLIC_URL fehlt');
  http.post(`${PUSH_STUB}/__stub/reset`, null, { tags: { kind: 'stub' } });
}

export default function () {
  const hub = HUBS[__VU - 1];
  const entry = SESSIONS.find((s) => s.index === hub);
  const jar = http.cookieJar();
  for (const [name, value] of Object.entries(entry.cookies)) jar.set(__ENV.GYMPRINT_URL || 'http://localhost:8080', name, value);
  // Start innerhalb einer Minute
  sleep(Math.random() * 60);
  const startedAt = Date.now();
  http.post(`${PUSH_STUB}/__stub/mark`, JSON.stringify({ sender: hub, at: startedAt }), { headers: { 'content-type': 'application/json' }, tags: { kind: 'stub' } });
  push(entry, [
    operation('active-workout', uuidv4(), 'CREATE', {
      startedAt: new Date(startedAt).toISOString(),
      planName: 'Lasttest Kontrahenten',
      state: { exercises: [workoutExercise(pick(FIXTURES.exercises))], currentIndex: 0 },
      deviceId: `rivals-${__VU}`,
      withoutGym: true,
    }),
  ]);
}

/** Wartet, bis die Mitteilungen angekommen sind, und überträgt die Messwerte des Stubs nach k6. */
export function teardown() {
  sleep(Number(__ENV.RIVAL_SETTLE_SECONDS || 30));
  const report = http.get(`${PUSH_STUB}/__stub/report`, { tags: { kind: 'stub' } }).json();
  for (const message of report.messages) {
    if (message.sender === null || message.latencyMs === null) continue;
    received.add(1);
    latency.add(message.latencyMs);
    if (message.duplicate) duplicates.add(1);
  }
  check(report, { 'push stub decrypted every message': (r) => r.undecryptable === 0 });
}
