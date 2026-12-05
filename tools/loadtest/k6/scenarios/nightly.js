// Nachtlauf (#126, TNFA-11): läuft im Nachtfenster aus docs/03 B4, während die Programmautomatik (#109) alle Sportler
// prüft. Gemessen: Chat bis zu den ersten Zeichen unter 3 Sekunden (Priorität aus #98) und 10 gleichzeitig manuell
// angeforderte Programmvorschläge, jeder unter 2 Minuten fertig. Ob der Nachtlauf vor 7 Uhr fertig ist, zeigen die
// Messwerte am Server (gymprint_program_nightly_late_total, gymprint_program_nightly_margin_minutes; evaluate.mjs).
import { check, sleep } from 'k6';
import { Trend } from 'k6/metrics';

import { account, latestCursor, read, write } from '../lib.js';
import { chat } from '../roles.js';

const ready = new Trend('proposal_ready_ms', true);

export const options = {
  scenarios: {
    chat: { executor: 'constant-vus', vus: Number(__ENV.CHAT_USERS || 5), duration: __ENV.DURATION || '20m', exec: 'chatting' },
    proposals: { executor: 'per-vu-iterations', vus: 10, iterations: 1, startTime: '2m', exec: 'proposal', maxDuration: '5m' },
  },
  thresholds: {
    proposal_ready_ms: ['max<120000'],
    'checks{check:proposal ready}': ['rate==1'],
  },
};

export function chatting() {
  chat(account(200));
}

/** Manuell angeforderter Vorschlag: anfordern und warten, bis er offen (fertig) ist. */
export function proposal() {
  const entry = account(300);
  const since = latestCursor(entry);
  const started = Date.now();
  const requested = write(entry, 'POST', '/api/program/proposals', { source: 'manual', withoutGym: true }, '/api/program/proposals', [409, 429]);
  const id = requested.json('proposalId');
  let status = requested.json('status');
  while (id && status === 'generating' && Date.now() - started < 150_000) {
    sleep(2);
    const changes = read(entry, `/api/sync/changes?since=${since}&limit=1000`, '/api/sync/changes').json('changes') || [];
    status = changes.filter((c) => c.entity === 'plan-proposal' && c.id === id).map((c) => c.data && c.data.status).pop() || status;
  }
  ready.add(Date.now() - started);
  check(status, { 'proposal ready': (s) => s === 'open' });
}
