import type { PlanExercise } from '../plans/plan';
import {
  changedEntries,
  cleanEntries,
  equipmentSettingId,
  equipmentText,
  exerciseSettingId,
  newPlanSets,
  resolveExercise,
  toEquipmentSetting,
  toExerciseSetting,
  type ExerciseSetting,
} from './exercise-settings';

const OWNER = '11111111-1111-4111-8111-111111111111';
const EXERCISE = '22222222-2222-4222-8222-222222222222';

function plan(overrides: Partial<PlanExercise> = {}): PlanExercise {
  return {
    id: 'pe1',
    exerciseId: 'rower',
    trackingType: 'interval',
    sets: [{ durationSeconds: 40, restSeconds: 20, rounds: 10 }],
    ...overrides,
  };
}

function setting(overrides: Partial<ExerciseSetting> = {}): ExerciseSetting {
  return { id: 's1', exerciseId: 'rower', ...overrides };
}

describe('exercise settings', () => {
  it('derives the same ids as the server (ExerciseSettingIdsTest)', async () => {
    expect(await exerciseSettingId(OWNER, EXERCISE)).toBe('e8a191fc-bfbc-88bb-8dbe-310c050e778c');
    expect(await equipmentSettingId(OWNER, EXERCISE)).toBe('f9c571c0-6263-8e20-8abd-776d3472a40c');
  });

  describe('resolveExercise (FA-SET-EX-05, FR-26)', () => {
    it('keeps the plan without a setting', () => {
      expect(resolveExercise(plan(), undefined)).toEqual({
        trackingType: 'interval',
        sets: [{ durationSeconds: 40, restSeconds: 20, rounds: 10 }],
      });
    });

    it('takes interval phases from the setting of the same type (Abnahmekriterium 19)', () => {
      const resolved = resolveExercise(
        plan(),
        setting({ trackingType: 'interval', params: { intervalWork: 30, intervalRest: 30 } }),
      );
      expect(resolved.sets).toEqual([{ durationSeconds: 30, restSeconds: 30, rounds: 10 }]);
    });

    it('ignores parameters of another tracking type', () => {
      const resolved = resolveExercise(
        plan(),
        setting({ trackingType: 'endurance', params: { intervalWork: 30 } }),
      );
      expect(resolved.trackingType).toBe('interval');
      expect(resolved.sets[0]!.durationSeconds).toBe(40);
    });

    it('uses the type of the plan before the setting, and the setting before the library', () => {
      const own = setting({ trackingType: 'interval' });
      expect(resolveExercise(plan({ trackingType: 'endurance', sets: [] }), own).trackingType).toBe(
        'endurance',
      );
      const resolved = resolveExercise(
        plan({ trackingType: undefined, sets: [{ durationSeconds: 1200 }] }),
        own,
        'endurance',
      );
      expect(resolved.trackingType).toBe('interval');
      expect(resolved.sets).toHaveLength(1);
      expect(resolved.sets[0]).toMatchObject({ durationSeconds: 1200, rounds: 8 });
    });

    it('keeps target values from the plan and applies sides and timer mode from the setting', () => {
      const resolved = resolveExercise(
        plan({
          exerciseId: 'plank',
          trackingType: 'hold_time',
          sets: [{ durationSeconds: 45, restSeconds: 60 }],
        }),
        setting({
          trackingType: 'hold_time',
          params: { unilateral: true, timerMode: 'stopwatch' },
        }),
      );
      expect(resolved.timerMode).toBe('stopwatch');
      expect(resolved.sets).toEqual([
        { durationSeconds: 45, restSeconds: 0, side: 'left' },
        { durationSeconds: 45, restSeconds: 60, side: 'right' },
      ]);
    });

    it('overrides the rest intensity of an interval', () => {
      const resolved = resolveExercise(
        plan({ params: { restIntensity: 3 } }),
        setting({ trackingType: 'interval', params: { restIntensity: 2 } }),
      );
      expect(resolved.params).toEqual({ restIntensity: 2 });
    });

    it('fills a plan exercise without sets from set count and rest', () => {
      const resolved = resolveExercise(
        plan({ trackingType: 'reps_weight', sets: [] }),
        setting({ setCount: 2, restSeconds: 120 }),
      );
      expect(resolved.sets).toEqual([
        { reps: 10, restSeconds: 120 },
        { reps: 10, restSeconds: 120 },
      ]);
    });
  });

  it('creates new plan sets from the setting', () => {
    expect(newPlanSets('reps_weight', setting({ setCount: 4, restSeconds: 60 }))).toHaveLength(4);
    expect(newPlanSets('interval', setting({ restSeconds: 60 }))[0]).toEqual({
      durationSeconds: 20,
      restSeconds: 10,
      rounds: 8,
    });
  });

  it('cleans, compares and shows machine settings', () => {
    const entries = cleanEntries([
      { name: ' Sitz ', value: '5' },
      { name: 'sitz', value: '6' },
      { name: 'Polster', value: '' },
      { name: 'Griff', value: 'breit' },
    ]);
    expect(entries).toEqual([
      { name: 'Sitz', value: '5' },
      { name: 'Griff', value: 'breit' },
    ]);
    expect(equipmentText(entries)).toBe('Sitz 5 · Griff breit');
    expect([...changedEntries([{ name: 'Sitz', value: '4' }], entries)]).toEqual(['Sitz', 'Griff']);
  });

  it('reads local records leniently', () => {
    expect(
      toExerciseSetting({
        id: 's1',
        exerciseId: 'e1',
        trackingType: 'nope',
        params: { intervalWork: 30, timerMode: 'x' },
        setCount: null,
        fieldClock: {},
      }),
    ).toEqual({ id: 's1', exerciseId: 'e1', params: { intervalWork: 30 } });
    expect(
      toEquipmentSetting({ id: 'q', exerciseId: 'e1', entries: null, fieldClock: {} }),
    ).toEqual({
      id: 'q',
      exerciseId: 'e1',
      entries: [],
      gymId: null,
      gymEquipmentId: null,
    });
  });
});
