// Sync-Sturm (#126): Das WLAN im Studio fällt aus und kommt zurück. 100 Geräte senden gleichzeitig je 50 gesammelte
// Operationen (ein ganzes Training offline), danach denselben Stapel ein zweites Mal (verlorene Antwort). Nichts darf
// verloren gehen, nichts doppelt angewendet werden; die übrige Last (Grundlast-Mischung) hält ihre Schwellen.
import { check, sleep } from 'k6';
import { Counter } from 'k6/metrics';

import { account, CLIENT_THRESHOLDS, FIXTURES, latestCursor, loggedSet, operation, pick, read, uuidv4, workoutExercise, write } from '../lib.js';
import { role } from './mix.js';

const DEVICES = Number(__ENV.DEVICES || 100);
const BACKGROUND = Number(__ENV.USERS || 100);
const lost = new Counter('storm_lost');
const duplicated = new Counter('storm_duplicated');

export const options = {
  scenarios: {
    background: { executor: 'constant-vus', vus: BACKGROUND, duration: __ENV.DURATION || '10m', exec: 'background', gracefulStop: '30s' },
    storm: { executor: 'per-vu-iterations', vus: DEVICES, iterations: 1, startTime: __ENV.STORM_AT || '3m', exec: 'storm', maxDuration: '5m' },
  },
  thresholds: {
    ...CLIENT_THRESHOLDS,
    storm_lost: ['count==0'],
    storm_duplicated: ['count==0'],
  },
};

export function background() {
  role(__VU)(account());
}

/** 50 Operationen eines Trainings ohne Verbindung: Start, 47 Zwischenstände, Abschluss, Löschen des laufenden Trainings. */
function offlineTraining() {
  const workoutId = uuidv4();
  const sessionId = uuidv4();
  const begin = Date.now() - 50 * 60_000;
  const exercises = [0, 1, 2, 3, 4].map(() => workoutExercise(pick(FIXTURES.exercises)));
  const at = (minutes) => new Date(begin + minutes * 60_000).toISOString();
  const operations = [operation('active-workout', workoutId, 'CREATE', { startedAt: at(0), planName: 'Lasttest offline', state: { exercises, currentIndex: 0 }, deviceId: `storm-${__VU}`, withoutGym: true })];
  for (let i = 0; i < 47; i++) {
    exercises[i % 5].loggedSets.push({ ...loggedSet(50, 10), completedAt: at(1 + i) });
    operations.push({ ...operation('active-workout', workoutId, 'UPDATE', { state: { exercises: JSON.parse(JSON.stringify(exercises)), currentIndex: i % 5 } }), clientTs: at(1 + i) });
  }
  operations.push(
    {
      ...operation('workout-session', sessionId, 'CREATE', {
        activeWorkoutId: workoutId,
        planName: 'Lasttest offline',
        startedAt: at(0),
        endedAt: at(49),
        exercises: exercises.map((e) => ({ id: e.id, exerciseId: e.exerciseId, exerciseName: e.exerciseName, trackingType: e.trackingType, sets: e.loggedSets.map((s, position) => ({ ...s, position })) })),
      }),
      clientTs: at(49),
    },
    { ...operation('active-workout', workoutId, 'DELETE'), clientTs: at(49) },
  );
  return { sessionId, operations };
}

export function storm() {
  // Konten getrennt von der Hintergrundlast
  const entry = account(BACKGROUND);
  const latest = latestCursor(entry);
  const { sessionId, operations } = offlineTraining();
  // Alle Geräte innerhalb von 2 Sekunden wieder online
  sleep(Math.random() * 2);
  const first = write(entry, 'POST', '/api/sync/push', { operations }, '/api/sync/push');
  const replay = write(entry, 'POST', '/api/sync/push', { operations }, '/api/sync/push');
  const applied = (r) => r.status === 200 && (r.json('results') || []).length === operations.length && r.json('results').every((x) => x.status === 'APPLIED');
  check(first, { 'storm: all applied': applied });
  check(replay, {
    'storm: replay answered from idempotency store': (r) => applied(r) && JSON.stringify(r.json('results').map((x) => x.version)) === JSON.stringify(first.json('results').map((x) => x.version)),
  });
  const changes = read(entry, `/api/sync/changes?since=${latest}&limit=1000`, '/api/sync/changes').json('changes') || [];
  const created = changes.filter((c) => c.entity === 'workout-session' && c.id === sessionId && c.kind === 'CREATED').length;
  if (created === 0) lost.add(1);
  if (created > 1) duplicated.add(created - 1);
  check(null, { 'storm: session stored exactly once': () => created === 1 });
}
