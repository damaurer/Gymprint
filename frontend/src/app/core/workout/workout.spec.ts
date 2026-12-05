import {
  type ActiveWorkout,
  type WorkoutExercise,
  type WorkoutState,
  activeSet,
  adjust,
  completeSet,
  correctSet,
  deleteSet,
  extendRest,
  isResting,
  lastInput,
  neighbour,
  phaseOf,
  prefill,
  progressOf,
  readState,
  restAfter,
  restRemaining,
  selectExercise,
  sessionPatch,
  skipRest,
  suggestedEnd,
  summarize,
  undoSet,
  valueFields,
} from './workout';

const AT = '2026-11-26T10:00:00.000Z';

function exercise(overrides: Partial<WorkoutExercise> = {}): WorkoutExercise {
  return {
    id: 'x1',
    exerciseId: 'bench',
    exerciseName: 'Bankdrücken',
    trackingType: 'reps_weight',
    equipment: 'barbell',
    planExerciseId: 'pe1',
    targets: [
      { weightKg: 60, reps: 10, restSeconds: 90 },
      { weightKg: 60, reps: 10, restSeconds: 90 },
    ],
    previous: [],
    loggedSets: [],
    ...overrides,
  };
}

function state(...exercises: WorkoutExercise[]): WorkoutState {
  return { exercises, currentIndex: 0 };
}

/** Schließt nacheinander Sätze mit fortlaufenden IDs ab. */
function complete(start: WorkoutState, count: number): WorkoutState {
  let current = start;
  for (let i = 0; i < count; i++) current = completeSet(current, `s${i}`, AT)!.state;
  return current;
}

describe('prefill (FR-26)', () => {
  it('nimmt je Feld zuerst den im Training geänderten Wert, dann Ziel, dann letzten Wert, dann Standard', () => {
    expect(prefill('reps_weight', {})).toEqual({ weightKg: 20, reps: 10 });
    expect(prefill('reps_weight', { previous: { weightKg: 55, reps: 9 } })).toEqual({
      weightKg: 55,
      reps: 9,
    });
    expect(
      prefill('reps_weight', { target: { reps: 8 }, previous: { weightKg: 55, reps: 9 } }),
    ).toEqual({ weightKg: 55, reps: 8 });
    expect(
      prefill('reps_weight', {
        carry: { weightKg: 62.5 },
        target: { weightKg: 60, reps: 8 },
        previous: { weightKg: 55, reps: 9 },
      }),
    ).toEqual({ weightKg: 62.5, reps: 8 });
    expect(
      prefill('reps_weight', {
        draft: { reps: 6 },
        carry: { weightKg: 62.5, reps: 7 },
        target: { weightKg: 60, reps: 8 },
      }),
    ).toEqual({ weightKg: 62.5, reps: 6 });
  });

  it('lässt Zusatzgewicht ohne Quelle leer und kennt nur die Felder der Erfassungsart', () => {
    expect(prefill('reps_bodyweight', { target: { reps: 12 } })).toEqual({ reps: 12 });
    expect(prefill('reps_bodyweight', { previous: { reps: 12, weightKg: 5 } })).toEqual({
      reps: 12,
      weightKg: 5,
    });
    expect(prefill('hold_time', { target: { durationSeconds: 45, reps: 3 } })).toEqual({
      durationSeconds: 45,
    });
  });

  it('rundet Gewichte auf 0,1 kg', () => {
    expect(prefill('reps_weight', { draft: { weightKg: 22.6796 } }).weightKg).toBe(22.7);
  });

  it('zeigt das Gewicht zuerst', () => {
    expect(valueFields('reps_bodyweight')).toEqual(['weightKg', 'reps']);
    expect(valueFields('interval')).toEqual(['durationSeconds', 'rounds', 'intensityValue']);
  });
});

describe('Ablauf des Trainings', () => {
  it('erfasst einen planmäßigen Satz mit genau einem Aufruf (Abnahmekriterium 18)', () => {
    const start = state(exercise({ previous: [{ weightKg: 57.5, reps: 10 }] }));
    expect(phaseOf(start)).toBe('ready');
    expect(activeSet(start)?.values).toEqual({ weightKg: 60, reps: 10 });

    const result = completeSet(start, 'a', AT)!;
    expect(result.set).toEqual({
      id: 'a',
      weightKg: 60,
      reps: 10,
      setType: 'normal',
      inputMethod: 'tap',
      completedAt: AT,
    });
    expect(result.number).toBe(1);
    expect(result.advanced).toBe(false);
    expect(phaseOf(result.state)).toBe('set');
    expect(activeSet(result.state)?.setIndex).toBe(1);
  });

  it('übernimmt geänderte Werte in die folgenden Sätze der Übung', () => {
    let current = adjust(state(exercise()), 'weightKg', 62.5);
    current = adjust(current, 'reps', 9);
    expect(activeSet(current)?.values).toEqual({ weightKg: 62.5, reps: 9 });
    const result = completeSet(current, 'a', AT)!;
    expect(result.set).toMatchObject({ weightKg: 62.5, reps: 9 });
    expect(result.state.exercises[0]!.draft).toBeUndefined();
    expect(activeSet(result.state)?.values).toEqual({ weightKg: 62.5, reps: 9 });
  });

  it('wechselt nach dem letzten Satz zur nächsten offenen Übung und meldet das Ende', () => {
    const second = exercise({ id: 'x2', exerciseId: 'row', targets: [{ reps: 12 }] });
    let current = complete(state(exercise(), second), 1);
    const last = completeSet(current, 'b', AT)!;
    expect(last.advanced).toBe(true);
    expect(last.state.currentIndex).toBe(1);
    current = completeSet(last.state, 'c', AT)!.state;
    expect(phaseOf(current)).toBe('finished');
    expect(activeSet(current)).toBeNull();
    expect(completeSet(current, 'd', AT)).toBeNull();
  });

  it('springt beim Abschluss zu einer früheren offenen Übung zurück, wenn danach alles erledigt ist', () => {
    let current = selectExercise(
      state(exercise(), exercise({ id: 'x2', targets: [{ reps: 5 }] })),
      1,
    );
    const result = completeSet(current, 'a', AT)!;
    expect(result.advanced).toBe(true);
    expect(result.state.currentIndex).toBe(0);
    current = result.state;
    expect(neighbour(current, -1)).toBe(0);
    expect(neighbour(current, 1)).toBe(1);
  });

  it('nimmt mit Rückgängig den Satz zurück und stellt seine Werte wieder ein', () => {
    const second = exercise({ id: 'x2', targets: [{ reps: 12 }] });
    const before = adjust(complete(state(exercise(), second), 1), 'reps', 8);
    const result = completeSet(before, 'b', AT)!;
    expect(result.state.currentIndex).toBe(1);
    const undone = undoSet(result.state, 'b');
    expect(undone.currentIndex).toBe(0);
    expect(undone.exercises[0]!.loggedSets.map((set) => set.id)).toEqual(['s0']);
    expect(activeSet(undone)?.values).toMatchObject({ reps: 8 });
    expect(undoSet(undone, 'unbekannt')).toBe(undone);
  });

  it('korrigiert und löscht erfasste Sätze, auch nach dem Wechsel zur nächsten Übung (FA-LOG-03)', () => {
    const second = exercise({ id: 'x2', targets: [{ reps: 12 }] });
    let current = complete(state(exercise(), second), 2);
    expect(current.currentIndex).toBe(1);
    current = correctSet(current, 's1', { weightKg: 61.25, reps: 7 });
    expect(current.exercises[0]!.loggedSets[1]).toMatchObject({ weightKg: 61.3, reps: 7 });
    current = deleteSet(current, 's0');
    expect(current.exercises[0]!.loggedSets.map((set) => set.id)).toEqual(['s1']);
    // Die aktuelle Übung ist noch offen und bleibt aktuell
    expect(current.currentIndex).toBe(1);

    // Nach der letzten Übung führt der Ablauf zur wieder offenen zurück
    const back = completeSet(current, 'x', AT)!.state;
    expect(back.currentIndex).toBe(0);

    // Ist alles erledigt, macht Löschen die betroffene Übung aktuell
    const all = complete(state(exercise(), second), 3);
    expect(phaseOf(all)).toBe('finished');
    const reopened = deleteSet(all, 's0');
    expect(reopened.currentIndex).toBe(0);
    expect(phaseOf(reopened)).toBe('set');
  });

  it('zählt den Fortschritt über alle Übungen (FA-WORK-05)', () => {
    const current = complete(state(exercise(), exercise({ id: 'x2', targets: [] })), 1);
    expect(progressOf(current)).toEqual({ done: 1, total: 3 });
  });

  it('übernimmt Seite und Intensitätseinheit aus dem Ziel', () => {
    const intervals = exercise({
      trackingType: 'interval',
      targets: [{ durationSeconds: 20, rounds: 8, intensityValue: 200, intensityUnit: 'watt' }],
    });
    expect(completeSet(state(intervals), 'a', AT)!.set).toMatchObject({
      durationSeconds: 20,
      rounds: 8,
      intensityValue: 200,
      intensityUnit: 'watt',
    });
    const sides = exercise({
      targets: [
        { reps: 8, side: 'left' },
        { reps: 8, side: 'right' },
      ],
    });
    expect(completeSet(state(sides), 'a', AT)!.set.side).toBe('left');
  });

  it('ergänzt beim Nachtragen einer Intensität die Einheit, damit der Server die Einheit annimmt', () => {
    const intervals = exercise({
      trackingType: 'interval',
      targets: [{ durationSeconds: 20, rounds: 8 }],
    });
    const logged = completeSet(state(intervals), 'a', AT)!.state;
    expect(logged.exercises[0]!.loggedSets[0]!.intensityValue).toBeUndefined();

    const corrected = correctSet(logged, 'a', { intensityValue: 6 });
    expect(corrected.exercises[0]!.loggedSets[0]).toMatchObject({
      intensityValue: 6,
      intensityUnit: 'level',
    });
    const workout: ActiveWorkout = {
      id: 'w1',
      startedAt: AT,
      planId: null,
      planName: null,
      state: corrected,
    };
    const sets = (sessionPatch(workout, AT)['exercises'] as { sets: object[] }[])[0]!.sets;
    expect(sets[0]).toMatchObject({ intensityValue: 6, intensityUnit: 'level' });

    // Eine vorhandene Einheit bleibt
    const watts = completeSet(
      state(
        exercise({
          trackingType: 'interval',
          targets: [{ rounds: 8, intensityValue: 200, intensityUnit: 'watt' }],
        }),
      ),
      'b',
      AT,
    )!.state;
    expect(
      correctSet(watts, 'b', { intensityValue: 220 }).exercises[0]!.loggedSets[0],
    ).toMatchObject({
      intensityValue: 220,
      intensityUnit: 'watt',
    });
  });

  it('liest unvollständige Stände von anderen Geräten ohne Fehler', () => {
    expect(readState(undefined)).toEqual({ exercises: [], currentIndex: 0 });
    expect(phaseOf(readState({}))).toBe('finished');
    const read = readState({
      exercises: [{ id: 'a', exerciseId: 'e', trackingType: 'reps_weight' }],
      currentIndex: 4,
    });
    expect(read.currentIndex).toBe(0);
    expect(read.exercises[0]).toMatchObject({ targets: [], previous: [], loggedSets: [] });
  });
});

describe('sessionPatch', () => {
  it('legt die Einheit mit Übungen, Zielsätzen, Sätzen und eigenen Kennzahlen wie WorkoutSessionSyncHandler an', () => {
    const workout: ActiveWorkout = {
      id: 'w1',
      startedAt: '2026-11-26T09:00:00.000Z',
      planId: 'p1',
      planName: 'Push',
      state: complete(state(exercise()), 2),
    };
    expect(sessionPatch(workout, AT)).toEqual({
      activeWorkoutId: 'w1',
      planId: 'p1',
      planName: 'Push',
      startedAt: '2026-11-26T09:00:00.000Z',
      endedAt: AT,
      exercises: [
        {
          id: 'x1',
          exerciseId: 'bench',
          exerciseName: 'Bankdrücken',
          trackingType: 'reps_weight',
          planExerciseId: 'pe1',
          // Zielsätze ohne Pause: nur, was für die Planerfüllung zählt (#67)
          targets: [
            { weightKg: 60, reps: 10 },
            { weightKg: 60, reps: 10 },
          ],
          sets: [
            {
              id: 's0',
              position: 0,
              setType: 'normal',
              weightKg: 60,
              reps: 10,
              inputMethod: 'tap',
              completedAt: AT,
            },
            {
              id: 's1',
              position: 1,
              setType: 'normal',
              weightKg: 60,
              reps: 10,
              inputMethod: 'tap',
              completedAt: AT,
            },
          ],
        },
      ],
      clientMetrics: {
        durationSeconds: 3600,
        activeSeconds: 90,
        pauseSeconds: 3510,
        setCount: 2,
        volumeKg: 1200,
        workSeconds: 0,
        distanceMeters: 0,
        planFulfillmentPercent: 100,
      },
    });
  });
});

describe('Pause (FA-WORK-04)', () => {
  const t = (iso: string) => Date.parse(iso);

  it('startet nach jedem Satz die Pause aus dem Plan, als Zeitstempel', () => {
    const result = completeSet(state(exercise(), exercise({ id: 'x2' })), 'a', AT)!;
    expect(result.restSeconds).toBe(90);
    expect(result.state.rest).toEqual({
      startedAt: AT,
      endsAt: '2026-11-26T10:01:30.000Z',
      seconds: 90,
    });
    expect(result.state.lastInputAt).toBe(AT);
    expect(restRemaining(result.state, t('2026-11-26T10:01:00.000Z'))).toBe(30_000);
    expect(isResting(result.state, t('2026-11-26T10:01:30.000Z'))).toBe(false);
  });

  it('nimmt ohne Planwert den Standard der Art und kennt keine Satzpause bei Intervall und Ausdauer', () => {
    expect(restAfter('reps_weight', { reps: 8 })).toBe(90);
    expect(restAfter('hold_time', undefined)).toBe(60);
    expect(restAfter('reps_weight', { reps: 8, restSeconds: 0 })).toBe(0);
    expect(restAfter('interval', { restSeconds: 10 })).toBe(0);
    expect(restAfter('endurance', undefined)).toBe(0);
  });

  it('startet nach dem letzten Satz des Trainings keine Pause', () => {
    const done = complete(state(exercise()), 2);
    expect(phaseOf(done)).toBe('finished');
    expect(done.rest).toBeUndefined();
  });

  it('verlängert um 30 s, überspringt und verliert die Pause beim Rückgängig', () => {
    const resting = completeSet(state(exercise()), 'a', AT)!.state;
    const later = '2026-11-26T10:00:40.000Z';
    const extended = extendRest(resting, later);
    expect(extended.rest).toEqual({
      startedAt: AT,
      endsAt: '2026-11-26T10:02:00.000Z',
      seconds: 120,
    });
    // Abgelaufen: „+30 s“ beginnt eine neue kurze Pause
    expect(extendRest(resting, '2026-11-26T10:05:00.000Z').rest).toEqual({
      startedAt: '2026-11-26T10:05:00.000Z',
      endsAt: '2026-11-26T10:05:30.000Z',
      seconds: 30,
    });
    const skipped = skipRest(extended, later);
    expect(skipped.rest).toBeUndefined();
    expect(skipped.lastInputAt).toBe(later);
    expect(undoSet(resting, 'a').rest).toBeUndefined();
  });

  it('liest die Pause von anderen Geräten und verwirft unbrauchbare', () => {
    const rest = { startedAt: AT, endsAt: '2026-11-26T10:01:30.000Z', seconds: 90 };
    expect(readState({ exercises: [], currentIndex: 0, rest, lastInputAt: AT })).toEqual({
      exercises: [],
      currentIndex: 0,
      rest,
      lastInputAt: AT,
    });
    expect(readState({ exercises: [], rest: { startedAt: 'x' }, lastInputAt: 3 })).toEqual({
      exercises: [],
      currentIndex: 0,
    });
  });
});

describe('Training beenden', () => {
  const workout = (overrides: Partial<WorkoutState> = {}): ActiveWorkout => ({
    id: 'w1',
    startedAt: '2026-11-26T09:30:00.000Z',
    planId: 'p1',
    planName: 'Push',
    state: { ...complete(state(exercise(), exercise({ id: 'x2' })), 3), ...overrides },
  });

  it('fasst Zeit, Sätze, Volumen, aktive Zeit und Pausenzeit nach FR-28 zusammen', () => {
    expect(summarize(workout(), AT)).toEqual({
      durationSeconds: 1800,
      activeSeconds: 135,
      pauseSeconds: 1665,
      sets: 3,
      volumeKg: 1800,
      openExercises: 1,
      openSets: 1,
    });
    // Aktive Zeit nie länger als die Dauer
    expect(summarize(workout(), '2026-11-26T09:31:00.000Z').activeSeconds).toBe(60);
  });

  it('schlägt nach mehr als 30 Minuten ohne Eingabe das Ende nach der letzten Eingabe vor (FA-RES-01)', () => {
    const w = workout({ lastInputAt: '2026-11-26T10:02:00.000Z' });
    expect(lastInput(w)).toBe('2026-11-26T10:02:00.000Z');
    expect(suggestedEnd(w, Date.parse('2026-11-26T10:32:00.000Z'))).toBeNull();
    expect(suggestedEnd(w, Date.parse('2026-11-26T10:32:01.000Z'))).toBe(
      '2026-11-26T10:02:00.000Z',
    );
    // Ohne Satz zählt der Start
    const empty: ActiveWorkout = { ...w, state: state(exercise()) };
    expect(lastInput(empty)).toBe('2026-11-26T09:30:00.000Z');
  });

  it('kennzeichnet ein korrigiertes Ende in der Einheit', () => {
    expect(sessionPatch(workout(), AT, true)).toMatchObject({ endedAt: AT, endCorrected: true });
    expect(sessionPatch(workout(), AT)).not.toHaveProperty('endCorrected');
  });
});
