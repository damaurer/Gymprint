import type { Plan } from '../plans/plan';
import { trackingTypeOf } from '../plans/set-fields';
import {
  type ActiveWorkout,
  type WorkoutExercise,
  type WorkoutState,
  adjust,
  adjustIntervalRest,
  changeEquipmentSettings,
  changeExerciseType,
  completeSet,
  intervalPlanOf,
  activeSet,
} from './workout';
import { applyTargetChanges, candidateOf, settingUpdates, targetChanges } from './workout-settings';

const AT = '2026-11-27T10:00:00.000Z';

function rower(overrides: Partial<WorkoutExercise> = {}): WorkoutExercise {
  const base: WorkoutExercise = {
    id: 'x1',
    exerciseId: 'rower',
    exerciseName: 'Rudergerät',
    trackingType: 'interval',
    planExerciseId: 'pe1',
    targets: [{ durationSeconds: 40, restSeconds: 20, rounds: 10 }],
    previous: [],
    loggedSets: [],
    ...overrides,
  };
  return { ...base, settingBase: candidateOf(base) };
}

function legPress(overrides: Partial<WorkoutExercise> = {}): WorkoutExercise {
  const base: WorkoutExercise = {
    id: 'x2',
    exerciseId: 'leg-press',
    exerciseName: 'Beinpresse',
    trackingType: 'reps_weight',
    planExerciseId: 'pe2',
    targets: [
      { weightKg: 100, reps: 10, restSeconds: 90 },
      { weightKg: 100, reps: 10, restSeconds: 90 },
    ],
    previous: [],
    loggedSets: [],
    ...overrides,
  };
  return { ...base, settingBase: candidateOf(base) };
}

function workout(state: WorkoutState): ActiveWorkout {
  return { id: 'w1', startedAt: AT, planId: 'p1', planName: 'Plan', state };
}

function complete(state: WorkoutState, id: string): WorkoutState {
  return completeSet(state, id, AT)!.state;
}

describe('workout settings (#71)', () => {
  it('saves changed interval phases and machine settings (Abnahmekriterium 19)', () => {
    let state: WorkoutState = { exercises: [rower(), legPress()], currentIndex: 0 };
    state = adjust(state, 'durationSeconds', 30);
    state = adjustIntervalRest(state, 30);
    expect(intervalPlanOf(activeSet(state)!, state.exercises[0])).toEqual({
      workSeconds: 30,
      restSeconds: 30,
      rounds: 10,
    });
    state = complete(state, 's1');
    state = changeEquipmentSettings(state, 'leg-press', [{ name: 'Sitz', value: '5' }]);

    expect(settingUpdates(workout(state))).toEqual([
      {
        exerciseId: 'rower',
        setting: { trackingType: 'interval', params: { intervalWork: 30, intervalRest: 30 } },
      },
      { exerciseId: 'leg-press', entries: [{ name: 'Sitz', value: '5' }] },
    ]);
  });

  it('saves nothing without changes and keeps other stored parameters', () => {
    const untouched = { exercises: [rower(), legPress()], currentIndex: 0 };
    expect(settingUpdates(workout(untouched))).toEqual([]);

    const state = adjust(untouched, 'rounds', 8);
    const stored = new Map([
      [
        'rower',
        {
          id: 's',
          exerciseId: 'rower',
          trackingType: 'interval' as const,
          params: { intervalWork: 30, restIntensity: 2 },
        },
      ],
    ]);
    expect(settingUpdates(workout(state), stored)[0]!.setting).toEqual({
      trackingType: 'interval',
      params: { intervalWork: 30, intervalRounds: 8, restIntensity: 2 },
    });
  });

  it('saves a changed tracking type with the last exercise of the same kind', () => {
    let state: WorkoutState = { exercises: [legPress()], currentIndex: 0 };
    state = complete(state, 's1');
    state = changeExerciseType(state, 0, 'reps_weight', true, 'x3');
    expect(settingUpdates(workout(state))).toEqual([
      {
        exerciseId: 'leg-press',
        setting: { trackingType: 'reps_weight', params: { unilateral: true } },
      },
    ]);
  });

  it('compares every occurrence with its own start, not differently planned occurrences', () => {
    // Rudergerät zweimal im Plan: zum Aufwärmen 40/20, zum Schluss 30/30 (Prüfung #71)
    const finisher = () =>
      rower({
        id: 'x3',
        planExerciseId: 'pe3',
        targets: [{ durationSeconds: 30, restSeconds: 30, rounds: 6 }],
      });
    const untouched: WorkoutState = {
      exercises: [rower(), legPress(), finisher()],
      currentIndex: 0,
    };
    expect(settingUpdates(workout(untouched))).toEqual([]);

    // Geändert wird nur das erste Vorkommen: das zählt, auch wenn das letzte unverändert ist
    const changed = adjustIntervalRest(untouched, 25);
    expect(settingUpdates(workout(changed))).toEqual([
      { exerciseId: 'rower', setting: { trackingType: 'interval', params: { intervalRest: 25 } } },
    ]);
  });

  it('records changed target values for the plan question only when they differ (E-35)', () => {
    let state: WorkoutState = { exercises: [legPress()], currentIndex: 0 };
    state = complete(state, 's1');
    expect(targetChanges(workout(state))).toEqual([]);
    state = adjust(state, 'weightKg', 105);
    state = complete(state, 's2');
    const changes = targetChanges(workout(state));
    expect(changes).toEqual([
      {
        planExerciseId: 'pe2',
        exerciseId: 'leg-press',
        exerciseName: 'Beinpresse',
        trackingType: 'reps_weight',
        targetCount: 2,
        sets: [{ index: 1, values: { weightKg: 105 } }],
      },
    ]);

    const plan: Plan = {
      id: 'p1',
      name: 'Plan',
      tags: [],
      origin: 'own',
      archived: false,
      exercises: [
        {
          id: 'pe2',
          exerciseId: 'leg-press',
          sets: [
            { weightKg: 100, reps: 10, restSeconds: 90 },
            { weightKg: 100, reps: 10, restSeconds: 90 },
          ],
        },
      ],
    };
    const typeOf = (item: Plan['exercises'][number]) => trackingTypeOf(item, 'reps_weight');
    expect(applyTargetChanges(plan, changes, typeOf)![0]!.sets[1]).toEqual({
      weightKg: 105,
      reps: 10,
      restSeconds: 90,
    });
    // Seitdem anders geplant: nichts übernehmen
    const changed = {
      ...plan,
      exercises: [{ ...plan.exercises[0]!, sets: [plan.exercises[0]!.sets[0]!] }],
    };
    expect(applyTargetChanges(changed, changes, typeOf)).toBeNull();
  });

  it('counts the interval rest phase as a changed target', () => {
    let state: WorkoutState = { exercises: [rower()], currentIndex: 0 };
    state = adjustIntervalRest(state, 30);
    state = complete(state, 's1');
    expect(targetChanges(workout(state))[0]!.sets).toEqual([
      { index: 0, values: { restSeconds: 30 } },
    ]);
  });
});
