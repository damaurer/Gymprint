// Verhalten der virtuellen Personen (#126, Lastprofil in docs/betrieb/leistung.md). Jede Funktion ist eine Iteration.
import { check, sleep } from 'k6';
import http from 'k6/http';

import { AI_STUB, BASE, CURSORS, FIXTURES, between, loggedSet, operation, pick, push, read, uuidv4, workoutExercise, write } from './lib.js';

const SET_PAUSE = [Number(__ENV.SET_PAUSE_MIN || 60), Number(__ENV.SET_PAUSE_MAX || 120)];
const SETS_PER_EXERCISE = 3;
const EXERCISES_PER_WORKOUT = 5;

/** Zustand der laufenden Iteration je VU (k6 hält Module je VU getrennt). */
const local = { since: 0, ready: false };

/** Änderungen seit dem letzten Abgleich, wie der Client nach jedem Senden und beim Öffnen. */
export function syncChanges(entry) {
  // Stand wie ein Gerät, das zuletzt vor dem Lauf abgeglichen hat
  if (!local.ready) {
    local.since = CURSORS[entry.index] ?? 0;
    local.ready = true;
  }
  const response = read(entry, `/api/sync/changes?since=${local.since}&limit=500`, '/api/sync/changes');
  if (response.status === 200) local.since = response.json('next') ?? local.since;
}

/** 60 %: eine Trainingseinheit mit 15 Sätzen, ein Satz alle 60 bis 120 Sekunden, gebündelt übertragen. */
export function training(entry) {
  read(entry, '/api/dashboard?zone=Europe/Berlin', '/api/dashboard');
  syncChanges(entry);
  const workoutId = uuidv4();
  const startedAt = new Date().toISOString();
  const exercises = [];
  for (let i = 0; i < EXERCISES_PER_WORKOUT; i++) exercises.push(workoutExercise(pick(FIXTURES.exercises)));
  const state = () => ({ exercises, currentIndex: 0 });
  push(entry, [
    operation('active-workout', workoutId, 'CREATE', {
      startedAt,
      planName: 'Lasttest',
      state: state(),
      deviceId: `loadtest-${__VU}`,
      withoutGym: true,
    }),
  ]);
  for (const exercise of exercises) {
    for (let s = 0; s < SETS_PER_EXERCISE; s++) {
      sleep(between(SET_PAUSE[0], SET_PAUSE[1]));
      exercise.loggedSets.push(loggedSet(40 + 2.5 * Math.floor(Math.random() * 20), 8 + Math.floor(Math.random() * 5)));
      push(entry, [operation('active-workout', workoutId, 'UPDATE', { state: state() })]);
      if (s === SETS_PER_EXERCISE - 1) syncChanges(entry);
    }
  }
  const endedAt = new Date().toISOString();
  push(entry, [
    operation('workout-session', uuidv4(), 'CREATE', {
      activeWorkoutId: workoutId,
      planName: 'Lasttest',
      startedAt,
      endedAt,
      exercises: exercises.map((e) => ({
        id: e.id,
        exerciseId: e.exerciseId,
        exerciseName: e.exerciseName,
        trackingType: e.trackingType,
        sets: e.loggedSets.map((set, position) => ({ ...set, position })),
      })),
    }),
    operation('active-workout', workoutId, 'DELETE'),
  ]);
  read(entry, '/api/dashboard?zone=Europe/Berlin', '/api/dashboard');
}

const PERIODS = ['4w', '3m', '6m', '1y', 'all'];

/** 20 %: Dashboard, Historie und Statistik, Pläne (über den Abgleich), Gym-Ansicht. Pause 5 bis 20 Sekunden. */
export function browse(entry) {
  const action = Math.floor(Math.random() * 7);
  switch (action) {
    case 0:
      read(entry, '/api/dashboard?zone=Europe/Berlin', '/api/dashboard');
      break;
    case 1:
      read(entry, `/api/statistics?period=${pick(PERIODS)}`, '/api/statistics');
      break;
    case 2:
      read(entry, `/api/statistics/exercises/${pick(FIXTURES.exercises).id}?period=${pick(PERIODS)}`, '/api/statistics/exercises/{exerciseId}');
      break;
    case 3:
      read(entry, '/api/statistics/records', '/api/statistics/records');
      break;
    case 4:
      read(entry, `/api/statistics/calendar?period=1y`, '/api/statistics/calendar');
      break;
    case 5:
      if (FIXTURES.gyms.length > 0) read(entry, `/api/gyms/${pick(FIXTURES.gyms)}`, '/api/gyms/{id}');
      break;
    default:
      syncChanges(entry);
  }
  sleep(between(5, 20));
}

/** 10 %: eine Frage an den KI-Trainer, Antwort über den Ereignisstrom bis zum Ende; danach Lesepause. */
export function chat(entry) {
  // Ohne KI-Stub (z. B. wöchentlicher Kurzlauf auf staging mit echtem Modell) lesen diese Personen nur
  if (!AI_STUB && __ENV.LOADTEST_CHAT !== 'on') return browse(entry);
  const started = write(entry, 'POST', `/api/ai/conversations/${uuidv4()}/messages`, { text: 'Wie steigere ich mein Bankdrücken?' }, '/api/ai/conversations/{id}/messages', [409, 429]);
  if (started.status === 202) {
    const runId = started.json('runId');
    // Der Strom endet mit `done` oder `error`; die Dauer bis zum ersten Zeichen misst der Server (gymprint.ai.run.first-token)
    const stream = http.get(`${BASE}/api/ai/runs/${runId}/events`, {
      headers: { accept: 'text/event-stream' },
      tags: { kind: 'stream', name: '/api/ai/runs/{runId}/events' },
      timeout: '180s',
    });
    check(stream, {
      'chat stream ended': (r) => r.status === 200 && /event:\s*(done|error)/.test(r.body),
      'chat answered': (r) => /event:\s*done/.test(r.body),
    });
  }
  sleep(between(20, 60));
}

/** 5 %: Gym-Pflege nebenbei: Gym ansehen, ein Gerät bestätigen. */
export function gymCare(entry) {
  if (FIXTURES.gyms.length === 0) return sleep(30);
  const gymId = pick(FIXTURES.gyms);
  const gym = read(entry, `/api/gyms/${gymId}`, '/api/gyms/{id}');
  const equipment = gym.status === 200 ? gym.json('equipment') || [] : [];
  if (equipment.length > 0) {
    const item = pick(equipment);
    write(entry, 'POST', '/api/sync/push', { operations: [operation('gym-equipment', item.id, 'COMMUNITY', { action: 'confirm', gymId })] }, '/api/sync/push');
  }
  sleep(between(20, 60));
}

/** 5 %: Kontrahenten-Übersicht und Verlauf. */
export function rivals(entry) {
  read(entry, '/api/rivals', '/api/rivals');
  read(entry, '/api/rivals/history', '/api/rivals/history');
  sleep(between(10, 40));
}

/** Stub-Einstellungen ändern (nur Szenario KI). */
export function stubConfig(settings) {
  if (!AI_STUB) return;
  http.post(`${AI_STUB}/__stub/config`, JSON.stringify(settings), { headers: { 'content-type': 'application/json' }, tags: { kind: 'stub' } });
}
