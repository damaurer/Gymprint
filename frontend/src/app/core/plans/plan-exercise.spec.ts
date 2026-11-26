import { moveItem, newPlanExercise, summarizeSets } from './plan-exercise';

describe('plan exercise helpers', () => {
  it('starts a new plan exercise with its own id and sets for the tracking type', () => {
    const reps = newPlanExercise({ id: 'e1', defaultTrackingType: 'reps_weight' });
    expect(reps.id).toMatch(/^[0-9a-f-]{36}$/);
    expect(reps).toMatchObject({ exerciseId: 'e1', trackingType: 'reps_weight' });
    expect(reps.sets).toEqual([
      { reps: 10, restSeconds: 90 },
      { reps: 10, restSeconds: 90 },
      { reps: 10, restSeconds: 90 },
    ]);
    expect(reps.sets[0]).not.toBe(reps.sets[1]);
    expect(newPlanExercise({ id: 'e2', defaultTrackingType: 'hold_time' }).sets[0]).toEqual({
      durationSeconds: 30,
      restSeconds: 60,
    });
    expect(newPlanExercise({ id: 'e3', defaultTrackingType: 'unknown' }).sets).toHaveLength(3);
    expect(newPlanExercise({ id: 'e1', defaultTrackingType: 'reps_weight' }).id).not.toBe(reps.id);
  });

  it('summarizes only values that all sets share', () => {
    expect(
      summarizeSets([
        { reps: 10, restSeconds: 90 },
        { reps: 10, restSeconds: 90 },
      ]),
    ).toEqual({
      sets: 2,
      reps: 10,
      durationSeconds: undefined,
      rounds: undefined,
      restSeconds: 90,
    });
    expect(
      summarizeSets([
        { reps: 10, restSeconds: 90 },
        { reps: 8, restSeconds: 60 },
      ]),
    ).toEqual({
      sets: 2,
      reps: undefined,
      durationSeconds: undefined,
      rounds: undefined,
      restSeconds: undefined,
    });
    expect(summarizeSets([]).sets).toBe(0);
  });

  it('moves items within bounds without changing the input', () => {
    const items = ['a', 'b', 'c'];
    expect(moveItem(items, 0, 2)).toEqual(['b', 'c', 'a']);
    expect(moveItem(items, 2, 0)).toEqual(['c', 'a', 'b']);
    expect(moveItem(items, 1, 9)).toEqual(['a', 'c', 'b']);
    expect(moveItem(items, 5, 0)).toEqual(items);
    expect(items).toEqual(['a', 'b', 'c']);
  });

  it('starts unilateral exercises with values per side', () => {
    const lunge = newPlanExercise({
      id: 'e4',
      defaultTrackingType: 'reps_weight',
      unilateral: true,
    });
    expect(lunge.sets).toHaveLength(6);
    expect(lunge.sets.slice(0, 2)).toEqual([
      { reps: 10, restSeconds: 0, side: 'left' },
      { reps: 10, restSeconds: 90, side: 'right' },
    ]);
    // Intervalle kennen keine Seiten
    expect(
      newPlanExercise({ id: 'e5', defaultTrackingType: 'interval', unilateral: true }).sets,
    ).toEqual([{ durationSeconds: 20, rounds: 8, restSeconds: 10 }]);
  });

  it('summarizes pairs per side as one set with the rest after the right side', () => {
    expect(
      summarizeSets([
        { reps: 10, restSeconds: 0, side: 'left' },
        { reps: 10, restSeconds: 90, side: 'right' },
        { reps: 10, restSeconds: 0, side: 'left' },
        { reps: 10, restSeconds: 90, side: 'right' },
      ]),
    ).toEqual({
      sets: 2,
      reps: 10,
      durationSeconds: undefined,
      rounds: undefined,
      restSeconds: 90,
      perSide: true,
    });
  });
});
