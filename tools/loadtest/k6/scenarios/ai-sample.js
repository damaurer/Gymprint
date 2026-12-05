// Stichprobe mit dem echten Anbieter (#126, NFA-03): wenige Chats und Pläne bei Standardlast, Ende zu Ende. Die
// Kosten begrenzt die Zahl der Läufe (SAMPLE_CHATS, SAMPLE_PLANS) und das Tageskontingent der Modellkonfiguration.
// Erste Zeichen misst der Server (gymprint.ai.run.first-token), die Planzeit misst dieses Skript bis `done`.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend } from 'k6/metrics';

import { account, BASE, uuidv4, write } from '../lib.js';

const plan = new Trend('plan_ready_ms', true);
const chat = new Trend('chat_done_ms', true);

export const options = {
  scenarios: {
    chats: { executor: 'shared-iterations', vus: 2, iterations: Number(__ENV.SAMPLE_CHATS || 10), exec: 'chats', maxDuration: '15m' },
    plans: { executor: 'shared-iterations', vus: 1, iterations: Number(__ENV.SAMPLE_PLANS || 3), exec: 'plans', maxDuration: '15m' },
  },
  thresholds: { plan_ready_ms: ['max<30000'], 'checks{check:answered}': ['rate==1'] },
};

function run(entry, text, trend) {
  const started = Date.now();
  const response = write(entry, 'POST', `/api/ai/conversations/${uuidv4()}/messages`, { text }, '/api/ai/conversations/{id}/messages');
  const stream = http.get(`${BASE}/api/ai/runs/${response.json('runId')}/events`, { headers: { accept: 'text/event-stream' }, tags: { kind: 'stream' }, timeout: '180s' });
  trend.add(Date.now() - started);
  check(stream, { answered: (r) => /event:\s*done/.test(r.body) });
}

export function chats() {
  run(account(400), 'Wie viele Sätze pro Muskel und Woche sind sinnvoll?', chat);
  sleep(5);
}

export function plans() {
  run(account(450), 'Erstelle mir einen Ganzkörperplan für 45 Minuten mit Langhantel.', plan);
  sleep(5);
}
