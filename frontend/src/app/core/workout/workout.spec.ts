import {
  type ActiveWorkout,
  type WorkoutExercise,
  type WorkoutState,
  activeSet,
  addSet,
  adjust,
  canAddSet,
  countVoice,
  lastLoggedSet,
  loggedSetIds,
  markVoiceSets,
  changeExerciseType,
  completeSet,
  correctSet,
  deleteSet,
  doneCount,
  extendRest,
  isExerciseDone,
  isResting,
  lastInput,
  markSet,
  metricsOf,
  neighbour,
  nextSetType,
  phaseOf,
  plannedCount,
  prefill,
  progressOf,
  readState,
  restAfter,
  restRemaining,
  selectExercise,
  sessionPatch,
  setLabels,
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
    // Unterstützung beginnt mit dem Standard der Art (#68)
    expect(prefill('reps_assisted', { target: { reps: 8 } })).toEqual({ weightKg: 20, reps: 8 });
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
  it('gibt Programmtag und geplanten Tag an die Einheit weiter (#106)', () => {
    const workout: ActiveWorkout = {
      id: 'w1',
      startedAt: '2026-11-26T09:00:00.000Z',
      planId: 'p1',
      planName: 'Push',
      programDayId: 'da',
      plannedFor: '2026-11-23',
      state: complete(state(exercise()), 2),
    };
    expect(sessionPatch(workout, AT)).toMatchObject({
      programDayId: 'da',
      plannedFor: '2026-11-23',
    });
  });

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

describe('Satzart, Anstrengung und Notiz (FA-LOG-04, FA-LOG-05, #68)', () => {
  it('schaltet die Satzart mit einem Tippen weiter und speichert sie mit Anstrengung und Notiz am Satz', () => {
    expect(nextSetType('normal')).toBe('warmup');
    expect(nextSetType('failure')).toBe('normal');
    let current = markSet(state(exercise()), { setType: 'drop', effort: 8.5, note: 'Griff eng' });
    expect(activeSet(current)).toMatchObject({ setType: 'drop', effort: 8.5, note: 'Griff eng' });
    current = markSet(current, { effort: undefined });
    expect(activeSet(current)!.effort).toBeUndefined();
    const result = completeSet(current, 'a', AT)!;
    expect(result.set).toMatchObject({ setType: 'drop', note: 'Griff eng' });
    // Kennzeichen gelten nur für diesen Satz
    expect(activeSet(result.state)).toMatchObject({ setType: 'normal' });
    expect(result.state.exercises[0]!.mark).toBeUndefined();
    // Rückgängig stellt sie wieder ein
    expect(activeSet(undoSet(result.state, 'a'))).toMatchObject({
      setType: 'drop',
      note: 'Griff eng',
    });
  });

  it('zählt Aufwärmsätze nicht gegen die Zielsätze: sie erscheinen in der Einheit ohne Nummer', () => {
    let current = markSet(state(exercise()), { setType: 'warmup' });
    current = completeSet(current, 'w', AT)!.state;
    expect(activeSet(current)).toMatchObject({ setIndex: 0, number: 1, setType: 'normal' });
    current = complete(current, 2);
    const done = current.exercises[0]!;
    expect(done.loggedSets).toHaveLength(3);
    expect(phaseOf(current)).toBe('finished');
    expect(setLabels(done)).toEqual([
      { warmup: true },
      { number: 1, warmup: false },
      { number: 2, warmup: false },
    ]);
    expect(progressOf(current)).toEqual({ done: 2, total: 2 });
    // Volumen ohne Aufwärmsatz (Rechenregeln aus metrics.ts)
    expect(metricsOf(current.exercises)[0]!.sets[0]!.setType).toBe('warmup');
  });

  it('korrigiert Satzart, Anstrengung und Notiz eines erfassten Satzes', () => {
    const current = complete(state(exercise()), 1);
    const corrected = correctSet(current, 's0', { reps: 9 }, { setType: 'failure', effort: 9 });
    expect(corrected.exercises[0]!.loggedSets[0]).toMatchObject({
      reps: 9,
      setType: 'failure',
      effort: 9,
    });
    const cleared = correctSet(corrected, 's0', {}, { setType: 'normal' });
    expect(cleared.exercises[0]!.loggedSets[0]!.effort).toBeUndefined();
    expect(cleared.exercises[0]!.loggedSets[0]!.setType).toBe('normal');
  });

  it('schickt Anstrengung, Notiz und Seite mit der Einheit', () => {
    const current = completeSet(
      markSet(state(exercise()), { effort: 8, note: 'leicht' }),
      'a',
      AT,
    )!.state;
    const patch = sessionPatch(
      { id: 'w', startedAt: AT, planId: null, planName: null, state: current },
      AT,
    );
    const sets = (patch['exercises'] as { sets: Record<string, unknown>[] }[])[0]!.sets;
    expect(sets[0]).toMatchObject({ setType: 'normal', effort: 8, note: 'leicht' });
  });
});

describe('Einseitig (FA-TYPE-07, #68)', () => {
  const lunge = () =>
    exercise({
      exerciseId: 'lunge',
      targets: [
        { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
        { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
        { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
        { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
      ],
    });

  it('erfasst je Seite: links ohne Pause, rechts schließt den Satz ab und startet die Pause', () => {
    let current = state(lunge());
    expect(activeSet(current)).toMatchObject({
      side: 'left',
      number: 1,
      partner: { side: 'right', done: false, values: { weightKg: 20, reps: 10 } },
    });
    expect(plannedCount(current.exercises[0]!)).toBe(2);
    current = adjust(current, 'reps', 9);
    const left = completeSet(current, 'l1', AT)!;
    expect(left.restSeconds).toBe(0);
    expect(left.set.side).toBe('left');
    expect(doneCount(left.state.exercises[0]!)).toBe(0);
    // Rechts mit den links geänderten Werten, links als erledigt daneben
    expect(activeSet(left.state)).toMatchObject({
      side: 'right',
      number: 1,
      values: { weightKg: 20, reps: 9 },
      partner: { side: 'left', done: true, values: { weightKg: 20, reps: 9 } },
    });
    const right = completeSet(left.state, 'r1', AT)!;
    expect(right.number).toBe(1);
    expect(right.restSeconds).toBe(90);
    expect(doneCount(right.state.exercises[0]!)).toBe(1);
    expect(activeSet(right.state)).toMatchObject({ side: 'left', number: 2 });
    expect(setLabels(right.state.exercises[0]!)).toEqual([
      { number: 1, side: 'left', warmup: false },
      { number: 1, side: 'right', warmup: false },
    ]);
  });

  it('hält auch Aufwärmsätze als Paar zusammen, ohne Zielsatz zu verbrauchen', () => {
    let current = completeSet(markSet(state(lunge()), { setType: 'warmup' }), 'w1', AT)!.state;
    // Die rechte Seite erbt die Satzart der linken
    expect(activeSet(current)).toMatchObject({ side: 'right', setType: 'warmup', setIndex: 0 });
    current = completeSet(current, 'w2', AT)!.state;
    expect(activeSet(current)).toMatchObject({ side: 'left', setType: 'normal', setIndex: 0 });
    expect(doneCount(current.exercises[0]!)).toBe(0);
  });
});

describe('Erfassungsart im Training wechseln (FA-TYPE-03, #68)', () => {
  it('stellt eine Übung ohne erfasste Sätze ganz auf die neue Art um', () => {
    const next = changeExerciseType(
      state(exercise({ previous: [{ weightKg: 50, reps: 8 }] })),
      0,
      'reps_assisted',
      false,
      'new',
    );
    expect(next.exercises).toHaveLength(1);
    expect(next.exercises[0]).toMatchObject({ trackingType: 'reps_assisted', previous: [] });
    expect(next.exercises[0]!.targets).toHaveLength(2);
  });

  it('lässt erfasste Sätze in ihrer Art stehen und führt die offenen als neue Übung fort', () => {
    const current = complete(state(exercise()), 1);
    const next = changeExerciseType(current, 0, 'reps_weight', true, 'new');
    expect(next.exercises).toHaveLength(2);
    expect(next.exercises[0]!.targets).toHaveLength(1);
    expect(next.exercises[0]!.loggedSets).toHaveLength(1);
    expect(next.exercises[1]).toMatchObject({ id: 'new', exerciseId: 'bench', loggedSets: [] });
    // Der offene Satz wird ein Paar links/rechts
    expect(next.exercises[1]!.targets.map((target) => target.side)).toEqual(['left', 'right']);
    expect(next.currentIndex).toBe(1);
    expect(activeSet(next)).toMatchObject({ side: 'left' });
  });

  it('schließt eine Übung mit nur Aufwärmsätzen ab, statt sie offen zu lassen', () => {
    const warmedUp = completeSet(
      markSet(state(exercise()), { setType: 'warmup' }),
      'w1',
      AT,
    )!.state;
    const next = changeExerciseType(warmedUp, 0, 'reps_bodyweight', false, 'new');
    expect(next.exercises).toHaveLength(2);
    expect(next.exercises[0]!.loggedSets.map((set) => set.setType)).toEqual(['warmup']);
    expect(isExerciseDone(next.exercises[0]!)).toBe(true);
    expect(next.currentIndex).toBe(1);
    // Fortschritt und Abschluss zählen nur die zwei offenen Sätze in der neuen Art
    expect(progressOf(next)).toEqual({ done: 0, total: 2 });
    expect(
      summarize({ id: 'w', startedAt: AT, planId: null, planName: null, state: next }, AT),
    ).toMatchObject({ openExercises: 1, openSets: 2 });
  });

  it('beendet einen angefangenen einseitigen Satz noch in der bisherigen Art', () => {
    const lunge = exercise({
      exerciseId: 'lunge',
      targets: [
        { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
        { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
        { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
        { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
      ],
    });
    const left = complete(state(lunge), 1);
    const next = changeExerciseType(left, 0, 'reps_weight', false, 'new');
    expect(next.exercises).toHaveLength(2);
    // Die rechte Seite des ersten Satzes bleibt bei der bisherigen Übung und ist als Nächstes dran
    expect(next.exercises[0]!.targets.map((target) => target.side)).toEqual(['left', 'right']);
    expect(next.currentIndex).toBe(0);
    expect(activeSet(next)).toMatchObject({ exerciseIndex: 0, side: 'right', number: 1 });
    // Der zweite Satz folgt beidseitig in der neuen Übung
    expect(next.exercises[1]!.targets).toEqual([{ weightKg: 20, reps: 10, restSeconds: 90 }]);
    const done = completeSet(next, 'r1', AT)!;
    expect(done.advanced).toBe(true);
    expect(done.state.currentIndex).toBe(1);
    expect(progressOf(done.state)).toEqual({ done: 1, total: 2 });
  });

  it('ändert nichts bei gleicher Wahl', () => {
    const current = state(exercise());
    expect(changeExerciseType(current, 0, 'reps_weight', false, 'new')).toBe(current);
  });
});

describe('Satz hinzufügen und Sprachbefehle (#74)', () => {
  function done(): WorkoutState {
    let current = state(
      exercise(),
      exercise({ id: 'x2', exerciseId: 'row', exerciseName: 'Rudern' }),
    );
    current = adjust(current, 'weightKg', 62.5);
    current = completeSet(current, 's1', AT)!.state;
    current = completeSet(current, 's2', '2026-11-26T10:02:00.000Z')!.state;
    return current;
  }

  it('fügt einer fertigen Übung einen Satz hinzu, vorbelegt mit dem letzten Satz', () => {
    const before = done();
    expect(before.currentIndex).toBe(1);
    const next = addSet(before, 0, AT);
    expect(next.currentIndex).toBe(0);
    expect(next.exercises[0]!.extraSets).toBe(1);
    expect(isExerciseDone(next.exercises[0]!)).toBe(false);
    expect(plannedCount(next.exercises[0]!)).toBe(3);
    expect(activeSet(next)).toMatchObject({ number: 3, values: { weightKg: 62.5, reps: 10 } });
    const after = completeSet(next, 's3', AT)!;
    expect(isExerciseDone(after.state.exercises[0]!)).toBe(true);
    expect(after.set.adjusted).toBeUndefined();
  });

  it('fügt einseitig ein Paar hinzu und nicht in Gruppen oder übersprungenen Übungen', () => {
    const sided = exercise({
      targets: [
        { reps: 10, side: 'left' },
        { reps: 10, side: 'right' },
      ],
    });
    expect(addSet(state(sided), 0, AT).exercises[0]!.extraSets).toBe(2);
    expect(canAddSet(exercise({ groupId: 'g1', groupType: 'superset' }))).toBe(false);
    expect(canAddSet(exercise({ skipped: { reason: 'other', at: AT } }))).toBe(false);
    const grouped = state(exercise({ groupId: 'g1', groupType: 'superset' }));
    expect(addSet(grouped, 0, AT)).toBe(grouped);
  });

  it('kennzeichnet neue Sätze als Sprache, findet den letzten Satz und zählt Befehle', () => {
    const before = done();
    const known = loggedSetIds(before);
    expect(known).toEqual(new Set(['s1', 's2']));
    const next = completeSet(addSet(before, 0, AT), 's3', '2026-11-26T10:05:00.000Z')!.state;
    const marked = markVoiceSets(next, known);
    expect(marked.exercises[0]!.loggedSets.map((set) => set.inputMethod)).toEqual([
      'tap',
      'tap',
      'voice',
    ]);
    expect(markVoiceSets(marked, known)).toBe(marked);
    expect(lastLoggedSet(marked)).toMatchObject({ exerciseIndex: 0, set: { id: 's3' } });
    expect(lastLoggedSet(state(exercise()))).toBeNull();

    const counted = countVoice(countVoice(marked, 'commands'), 'notUnderstood');
    expect(counted.voiceStats).toEqual({ commands: 1, undone: 0, notUnderstood: 1 });
    expect(readState(JSON.parse(JSON.stringify(counted))).voiceStats).toEqual(counted.voiceStats);
    expect(
      readState({ exercises: [], voiceStats: { commands: -1, undone: 'x' } }).voiceStats,
    ).toEqual({
      commands: 0,
      undone: 0,
      notUnderstood: 0,
    });
    const workout: ActiveWorkout = {
      id: 'w1',
      startedAt: AT,
      planId: null,
      planName: null,
      state: counted,
    };
    expect(sessionPatch(workout, '2026-11-26T11:00:00.000Z')['clientMetrics']).toMatchObject({
      voiceCommands: 1,
      voiceUndone: 0,
      voiceNotUnderstood: 1,
    });
  });
});
