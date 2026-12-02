// KI-Überlast und Ausfall (#126, TNFA-03): doppelt so viele Chats wie Plätze im Executor. Wartende Läufe bekommen
// `queued` mit Position, sofort gestartete zeigen erste Zeichen unter 3 Sekunden (am Server: gymprint.ai.run.first-token
// mit queued="no"). Danach fällt der Anbieter aus (Stub antwortet 503); die übrige API hält ihre Schwellen.
// Braucht den KI-Stub (LOADTEST_AI_STUB_PUBLIC_URL) und die Konfiguration aus `loadtest.mjs ai-config`.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter } from 'k6/metrics';

import { account, BASE, CLIENT_THRESHOLDS, uuidv4, write } from '../lib.js';
import { stubConfig } from '../roles.js';
import { role } from './mix.js';

const SLOTS = Number(__ENV.AI_SLOTS || 8);
const BACKGROUND = Number(__ENV.USERS || 100);
const PHASE = __ENV.AI_PHASE_DURATION || '5m';
const queuedSeen = new Counter('ai_queued_seen');
const answered = new Counter('ai_answered');
const failedFast = new Counter('ai_failed_during_outage');

export const options = {
  scenarios: {
    background: { executor: 'constant-vus', vus: BACKGROUND, duration: __ENV.DURATION || '12m', exec: 'background', gracefulStop: '30s' },
    overload: { executor: 'constant-vus', vus: 2 * SLOTS, duration: PHASE, startTime: '1m', exec: 'chat', tags: { phase: 'overload' } },
    outage: { executor: 'constant-vus', vus: 2 * SLOTS, duration: PHASE, startTime: '6m30s', exec: 'outage', tags: { phase: 'outage' } },
  },
  thresholds: {
    'http_req_failed{scenario:background}': ['rate<0.005'],
    ai_queued_seen: ['count>0'],
    ai_answered: ['count>0'],
  },
};

export function setup() {
  stubConfig({ down: false, ttftMs: Number(__ENV.AI_STUB_TTFT_MS || 800), tokensPerSecond: 40, answerTokens: 120 });
}

export function teardown() {
  stubConfig({ down: false });
}

export function background() {
  role(__VU)(account());
}

function ask(entry) {
  const started = write(entry, 'POST', `/api/ai/conversations/${uuidv4()}/messages`, { text: 'Lasttest: Wie oft soll ich trainieren?' }, '/api/ai/conversations/{id}/messages', [409, 429, 503]);
  if (started.status !== 202) return null;
  return http.get(`${BASE}/api/ai/runs/${started.json('runId')}/events`, {
    headers: { accept: 'text/event-stream' },
    tags: { kind: 'stream', name: '/api/ai/runs/{runId}/events' },
    timeout: '300s',
  });
}

/** Ohne Pause: so bleiben ständig doppelt so viele Läufe offen wie Plätze. */
export function chat() {
  const stream = ask(account(BACKGROUND + 10));
  if (!stream) return sleep(1);
  if (/event:\s*queued[\s\S]*?"position":\s*\d+/.test(stream.body)) queuedSeen.add(1);
  if (/event:\s*done/.test(stream.body)) answered.add(1);
  check(stream, { 'overload: stream ended': (r) => /event:\s*(done|error)/.test(r.body) });
}

/** Anbieter fällt aus: Läufe enden mit Fehler statt zu hängen. */
export function outage() {
  if (__ITER === 0 && __VU === 1) stubConfig({ down: true });
  const stream = ask(account(BACKGROUND + 10));
  if (stream && /event:\s*error/.test(stream.body)) failedFast.add(1);
  check(stream, { 'outage: run ends with error': (r) => r === null || /event:\s*(error|done)/.test(r.body) });
  sleep(2);
}
