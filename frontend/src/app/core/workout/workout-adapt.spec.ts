import type { LibraryExercise } from '../exercises/exercise-library';
import { planFulfillment } from './metrics';
import { replacementCandidates } from './replacements';
import {
  type ActiveWorkout,
  type Replacement,
  type WorkoutExercise,
  type WorkoutState,
  activeSet,
  addExercises,
  canSkip,
  completeSet,
  deleteSet,
  groupRange,
  groupRound,
  isExerciseDone,
  keepDuplicates,
  metricsOf,
  phaseOf,
  possibleDuplicates,
  progressOf,
  readState,
  sessionPatch,
  skipExercise,
  substituteExercise,
  toActiveWorkout,
  undoSet,
  unskipExercise,
} from './workout';
import { targetChanges } from './workout-settings';

const AT = '2026-11-27T10:00:00.000Z';

function exercise(overrides: Partial<WorkoutExercise> = {}): WorkoutExercise {
  return {
    id: 'x1',
    exerciseId: 'bench',
    exerciseName: 'Bankdrücken',
    trackingType: 'reps_weight',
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

function workout(current: WorkoutState): ActiveWorkout {
  return { id: 'w1', startedAt: AT, planId: 'p1', planName: 'Push', state: current };
}

const ROW: Replacement = {
  exerciseId: 'row',
  exerciseName: 'Rudern',
  trackingType: 'reps_weight',
  targets: [{ reps: 10, restSeconds: 90 }],
  previous: [{ weightKg: 50, reps: 10 }],
};

describe('Überspringen (#72)', () => {
  it('überspringt mit Grund und Notiz, die nächste offene Übung wird aktuell', () => {
    const start = state(exercise(), exercise({ id: 'x2', exerciseId: 'squat' }));
    const next = skipExercise(start, 0, 'equipment_broken', '  Seil gerissen ', AT);
    expect(next.exercises[0]!.skipped).toEqual({
      reason: 'equipment_broken',
      note: 'Seil gerissen',
      at: AT,
    });
    expect(isExerciseDone(next.exercises[0]!)).toBe(true);
    expect(next.currentIndex).toBe(1);
    expect(activeSet(next)?.exerciseIndex).toBe(1);
    // Fortschritt: offene Sätze der übersprungenen Übung zählen nicht mehr mit
    expect(progressOf(next)).toEqual({ done: 0, total: 2 });
  });

  it('behält erfasste Sätze; die Planerfüllung zählt die übersprungene Übung nicht als erfüllt (FR-29)', () => {
    const logged = completeSet(state(exercise()), 's1', AT)!.state;
    const skipped = skipExercise(logged, 0, 'no_time', undefined, AT);
    expect(skipped.exercises[0]!.loggedSets).toHaveLength(1);
    expect(skipped.exercises[0]!.skipped?.note).toBeUndefined();
    expect(phaseOf(skipped)).toBe('finished');
    const metrics = metricsOf(skipped.exercises);
    expect(metrics[0]!.status).toBe('skipped');
    expect(planFulfillment(metrics)).toBe(0);
  });

  it('„Doch trainieren“ nimmt das Überspringen zurück', () => {
    const skipped = skipExercise(state(exercise()), 0, 'pain', undefined, AT);
    const back = unskipExercise(skipped, 0, AT);
    expect(back.exercises[0]!.skipped).toBeUndefined();
    expect(activeSet(back)?.exerciseIndex).toBe(0);
  });

  it('gilt nicht für AMRAP und EMOM und hält die Runde eines Supersatzes nicht auf', () => {
    expect(canSkip(exercise({ groupId: 'g', groupType: 'amrap' }))).toBe(false);
    const superset = state(
      exercise({ groupId: 'g', groupType: 'superset' }),
      exercise({ id: 'x2', exerciseId: 'row', groupId: 'g', groupType: 'superset' }),
    );
    const afterFirst = completeSet(superset, 's1', AT)!.state;
    const skipped = skipExercise(afterFirst, 1, 'equipment_busy', undefined, AT);
    expect(groupRound(skipped, groupRange(skipped, 0)!)).toBe(2);
    expect(activeSet(skipped)?.exerciseIndex).toBe(0);
  });

  it('geht mit Grund und Notiz in die Einheit', () => {
    const skipped = skipExercise(state(exercise()), 0, 'equipment_missing', 'weg', AT);
    const patch = sessionPatch(workout(skipped), AT);
    const sent = (patch['exercises'] as Record<string, unknown>[])[0]!;
    expect(sent['status']).toBe('skipped');
    expect(sent['skipReason']).toBe('equipment_missing');
    expect(sent['skipNote']).toBe('weg');
    expect(sent['replacedExerciseName']).toBeUndefined();
  });
});

describe('Ersetzen nur für heute (#72)', () => {
  it('ersetzt eine Übung ohne Sätze an derselben Stelle und merkt die Übung aus dem Plan', () => {
    const next = substituteExercise(state(exercise()), 0, ROW, 'new');
    const replaced = next.exercises[0]!;
    expect(next.exercises).toHaveLength(1);
    expect(replaced).toMatchObject({
      id: 'x1',
      exerciseId: 'row',
      exerciseName: 'Rudern',
      planExerciseId: 'pe1',
      replacedFrom: { exerciseId: 'bench', exerciseName: 'Bankdrücken' },
      loggedSets: [],
    });
    expect(activeSet(next)?.values.weightKg).toBe(50);
  });

  it('lässt erfasste Sätze bei der bisherigen Übung und setzt die offenen mit der neuen fort', () => {
    const logged = completeSet(state(exercise()), 's1', AT)!.state;
    const next = substituteExercise(logged, 0, ROW, 'new');
    expect(next.exercises.map((item) => item.id)).toEqual(['x1', 'new']);
    expect(next.exercises[0]!.targets).toHaveLength(1);
    expect(isExerciseDone(next.exercises[0]!)).toBe(true);
    expect(next.currentIndex).toBe(1);
    expect(next.exercises[1]!.replacedFrom?.exerciseName).toBe('Bankdrücken');
  });

  it('zählt als erfüllt (FR-29) und geht mit der ersetzten Übung in die Einheit', () => {
    const next = substituteExercise(state(exercise()), 0, ROW, 'new');
    expect(planFulfillment(metricsOf(next.exercises))).toBe(100);
    const sent = (sessionPatch(workout(next), AT)['exercises'] as Record<string, unknown>[])[0]!;
    expect(sent).toMatchObject({
      status: 'replaced',
      exerciseId: 'row',
      replacedExerciseId: 'bench',
      replacedExerciseName: 'Bankdrücken',
    });
  });

  it('zurück zur Übung aus dem Plan ist kein Ersatz mehr; ersetzte Werte gehen nicht in den Plan', () => {
    const replaced = substituteExercise(state(exercise()), 0, ROW, 'new');
    expect(targetChanges(workout(replaced))).toEqual([]);
    const back = substituteExercise(
      replaced,
      0,
      { ...ROW, exerciseId: 'bench', exerciseName: 'Bankdrücken' },
      'new2',
    );
    expect(back.exercises[0]!.replacedFrom).toBeUndefined();
  });
});

describe('Hinzufügen (#72)', () => {
  it('hängt Übungen an die Einheit an; sie zählen nicht zur Planerfüllung und haben keine Zielsätze aus dem Plan', () => {
    const done = skipExercise(state(exercise()), 0, 'other', undefined, AT);
    expect(phaseOf(done)).toBe('finished');
    const added = exercise({ id: 'x2', exerciseId: 'plank', planExerciseId: undefined });
    const next = addExercises(done, [added], AT);
    expect(next.exercises[1]!.added).toBe(true);
    expect(next.currentIndex).toBe(1);
    expect(phaseOf(next)).not.toBe('finished');
    expect(metricsOf(next.exercises)[1]!.targets).toEqual([]);
    const sent = (sessionPatch(workout(next), AT)['exercises'] as Record<string, unknown>[])[1]!;
    expect(sent['status']).toBe('added');
    expect(sent['targets']).toBeUndefined();
  });

  it('lässt die aktuelle Übung, solange sie offen ist', () => {
    const next = addExercises(state(exercise()), [exercise({ id: 'x2' })], AT);
    expect(next.currentIndex).toBe(0);
  });
});

describe('Zurückgenommene Sätze für das Zusammenführen (#72)', () => {
  it('merkt Rückgängig und Löschen in removedSetIds und liest sie wieder', () => {
    const logged = completeSet(completeSet(state(exercise()), 's1', AT)!.state, 's2', AT)!.state;
    const undone = undoSet(logged, 's2');
    expect(undone.removedSetIds).toEqual(['s2']);
    const deleted = deleteSet(undone, 's1');
    expect(deleted.removedSetIds).toEqual(['s2', 's1']);
    expect(readState(JSON.parse(JSON.stringify(deleted))).removedSetIds).toEqual(['s2', 's1']);
  });

  it('liest Gerätekennung und letzte Übertragung', () => {
    const read = toActiveWorkout({
      id: 'w1',
      fieldClock: {},
      startedAt: AT,
      state: {},
      deviceId: 'tablet',
      lastUpdatedAt: AT,
    });
    expect(read.deviceId).toBe('tablet');
    expect(read.lastUpdatedAt).toBe(AT);
    expect(toActiveWorkout({ id: 'w1', fieldClock: {}, startedAt: AT }).deviceId).toBeNull();
  });
});

describe('Vielleicht doppelt erfasst (#72, ADR 0045)', () => {
  const set = (id: string) =>
    ({
      id,
      setType: 'normal',
      inputMethod: 'tap',
      completedAt: AT,
      reps: 10,
      weightKg: 60,
    }) as const;
  const merged = (): WorkoutState =>
    readState({
      exercises: [
        exercise({
          loggedSets: [set('s1'), set('p2'), set('t2')],
          possibleDuplicateSetIds: ['p2', 't2'],
        }),
      ],
      currentIndex: 0,
    });

  it('liest das Kennzeichen vom Server und zeigt nur Sätze mit Gegenüber', () => {
    expect([...possibleDuplicates(merged().exercises[0]!)]).toEqual(['p2', 't2']);
    expect(
      possibleDuplicates(
        exercise({ loggedSets: [set('p2')], possibleDuplicateSetIds: ['p2', 't2'] }),
      ).size,
    ).toBe(0);
  });

  it('Löschen eines der beiden nimmt das Kennzeichen weg; der Satz bleibt zurückgenommen', () => {
    const deleted = deleteSet(merged(), 'p2');
    expect(deleted.exercises[0]!.possibleDuplicateSetIds).toBeUndefined();
    expect(deleted.exercises[0]!.loggedSets.map((item) => item.id)).toEqual(['s1', 't2']);
    expect(deleted.removedSetIds).toEqual(['p2']);
  });

  it('„Beide behalten“ lässt alle Sätze stehen und nimmt nur das Kennzeichen weg', () => {
    const kept = keepDuplicates(merged(), 0);
    expect(kept.exercises[0]!.loggedSets).toHaveLength(3);
    expect(kept.exercises[0]!.possibleDuplicateSetIds).toBeUndefined();
    expect(JSON.stringify(kept)).not.toContain('possibleDuplicateSetIds');
  });

  it('geht nicht in die Einheit', () => {
    expect(JSON.stringify(sessionPatch(workout(merged()), AT))).not.toContain('possibleDuplicate');
  });
});

describe('Ersatzvorschläge (FR-16)', () => {
  function lib(
    id: string,
    pattern: string,
    muscles: string[],
    extra: Partial<LibraryExercise> = {},
  ) {
    return {
      id,
      nameDe: id,
      nameEn: id,
      movementPattern: pattern,
      muscleGroups: muscles,
      equipment: 'barbell',
      active: true,
      reviewStatus: 'reviewed',
      ...extra,
    } as LibraryExercise;
  }

  it('schlägt gleiches Muster und gleiche primäre Muskelgruppe vor, beides zuerst', () => {
    const bench = lib('bench', 'horizontal_press', ['chest', 'triceps']);
    const all = [
      bench,
      lib('dips', 'vertical_press', ['chest', 'triceps']),
      lib('pushup', 'horizontal_press', ['chest']),
      lib('floor', 'horizontal_press', ['triceps']),
      lib('curl', 'elbow_flexion', ['biceps']),
      lib('gone', 'horizontal_press', ['chest'], { active: false }),
      lib('in-workout', 'horizontal_press', ['chest']),
    ];
    const result = replacementCandidates(
      bench,
      all,
      new Set(['in-workout']),
      (item) => item.nameDe,
    );
    expect(result.map((item) => item.id)).toEqual(['pushup', 'floor', 'dips']);
  });

  it('stellt im eigenen Gym ausführbare Vorschläge vor die übrigen (#85)', () => {
    const bench = lib('bench', 'horizontal_press', ['chest', 'triceps']);
    const all = [
      bench,
      lib('dips', 'vertical_press', ['chest', 'triceps']),
      lib('pushup', 'horizontal_press', ['chest']),
      lib('floor', 'horizontal_press', ['triceps']),
    ];
    const result = replacementCandidates(
      bench,
      all,
      new Set(),
      (item) => item.nameDe,
      new Set(['dips', 'floor']),
    );
    expect(result.map((item) => item.id)).toEqual(['floor', 'dips', 'pushup']);
  });
});
