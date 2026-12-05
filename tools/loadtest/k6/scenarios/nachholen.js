// Nachholen der Änderungsfolge (#257): Geräte, die lange nicht abgeglichen haben (zweites Gerät, lange offline, nach
// einem Import), lesen die ganze Folge ab 0 in Seiten zu 500, so wie der Client (`CHANGES_PAGE_SIZE`). Am Server
// (evaluate.mjs) brauchen 95 % dieser Seiten unter 300 ms; jede Seite muss den Stand jedes Objekts enthalten.
import { check } from 'k6';

import { account, CLIENT_THRESHOLDS, read } from '../lib.js';

const DEVICES = Number(__ENV.DEVICES || 5);
const PAGE = 500;

export const options = {
  scenarios: {
    nachholen: { executor: 'constant-vus', vus: DEVICES, duration: __ENV.DURATION || '3m' },
  },
  thresholds: CLIENT_THRESHOLDS,
};

/** Eine vollständige Runde ab 0, Seite für Seite, wie `SyncService` beim Nachholen. */
export default function () {
  const entry = account();
  let since = 0;
  for (let more = true; more; ) {
    const page = read(entry, `/api/sync/changes?since=${since}&limit=${PAGE}`, '/api/sync/changes');
    if (page.status !== 200) return;
    check(page, {
      'jede Änderung mit Stand': (r) => r.json('changes').every((c) => c.kind === 'DELETED' || c.data !== null),
    });
    since = page.json('next');
    more = page.json('more');
  }
}
