import type { PlanExercise } from './plan';
import { estimatePlanDuration } from './plan-duration';
import {
  configureGroup,
  defaultGroupParams,
  dissolveGroup,
  dropExercise,
  groupExercises,
  groupsConsistent,
  moveGroup,
  planBlocks,
  shapeGroupParams,
  stepExercise,
} from './plan-groups';

const ex = (id: string, sets = 3): PlanExercise => ({
  id,
  exerciseId: `e-${id}`,
  sets: Array.from({ length: sets }, () => ({ reps: 10, restSeconds: 60 })),
});

const ids = (list: readonly PlanExercise[]) =>
  list.map((e) => (e.groupId ? `${e.id}:${e.groupId}` : e.id));

describe('plan groups', () => {
  it('plans two exercises as a superset with 3 rounds and keeps them together', () => {
    const list = [ex('a'), ex('b', 2), ex('c')];
    const { exercises, groupId } = groupExercises(list, ['a', 'c'], 'superset', 'g');
    expect(ids(exercises)).toEqual(['a:g', 'c:g', 'b']);
    expect(exercises[0]).toMatchObject({
      groupType: 'superset',
      groupParams: { rounds: 3, restAfterSeconds: 90 },
    });
    expect(exercises[0]!.sets).toEqual(list[0]!.sets);
    expect(groupId).toBe('g');
    expect(groupsConsistent(exercises)).toBe(true);
    // 3 Runden × (45 + 45 + 90) = 540 s, dazu b mit 2 × (45 + 60) = 210 s
    expect(estimatePlanDuration(exercises)).toBe(750);
  });

  it('plans three exercises as AMRAP over 12 minutes and one as EMOM over 10 minutes', () => {
    const amrap = groupExercises([ex('a'), ex('b'), ex('c')], ['a', 'b', 'c'], 'amrap', 'g');
    expect(amrap.exercises.every((e) => e.groupParams?.['timeCapSeconds'] === 720)).toBe(true);
    expect(estimatePlanDuration(amrap.exercises)).toBe(720);

    const emom = groupExercises([ex('a')], ['a'], 'emom', 'h');
    expect(emom.exercises[0]).toMatchObject({ groupType: 'emom', groupParams: { minutes: 10 } });
    expect(estimatePlanDuration(emom.exercises)).toBe(600);
  });

  it('never splits a remaining group when regrouping one of its members', () => {
    const first = groupExercises(
      [ex('a'), ex('b'), ex('c'), ex('d')],
      ['a', 'b', 'c'],
      'circuit',
      'g',
    );
    const second = groupExercises(first.exercises, ['b', 'd'], 'superset', 'h');
    expect(ids(second.exercises)).toEqual(['a:g', 'c:g', 'b:h', 'd:h']);
    expect(groupsConsistent(second.exercises)).toBe(true);
  });

  it('dissolves a group without losing sets', () => {
    const { exercises } = groupExercises([ex('a'), ex('b', 5)], ['a', 'b'], 'circuit', 'g');
    const dissolved = dissolveGroup(exercises, 'g');
    expect(dissolved.map((e) => e.groupId)).toEqual([undefined, undefined]);
    expect(dissolved[1]!.sets).toHaveLength(5);
    expect(Object.keys(dissolved[0]!)).not.toContain('groupParams');
  });

  it('changes type and parameters in every member and clamps them', () => {
    const { exercises } = groupExercises([ex('a'), ex('b')], ['a', 'b'], 'superset', 'g');
    const changed = configureGroup(exercises, 'g', 'amrap', {
      timeCapSeconds: 99_999,
      rounds: 4,
      restAfterSeconds: 120,
    });
    expect(changed.map((e) => e.groupParams)).toEqual([
      { timeCapSeconds: 7200, restAfterSeconds: 120 },
      { timeCapSeconds: 7200, restAfterSeconds: 120 },
    ]);
    expect(shapeGroupParams('superset', { rounds: 0 })).toEqual({ rounds: 1 });
    expect(defaultGroupParams('circuit', [ex('a', 4), ex('b', 2)])).toMatchObject({ rounds: 4 });
  });

  it('steps with the keyboard inside, out of and into groups', () => {
    const { exercises } = groupExercises(
      [ex('a'), ex('b'), ex('c'), ex('d')],
      ['b', 'c'],
      'superset',
      'g',
    );
    // innerhalb der Gruppe tauschen
    let step = stepExercise(exercises, 1, 1);
    expect(ids(step.exercises)).toEqual(['a', 'c:g', 'b:g', 'd']);
    expect(step).toMatchObject({ change: 'moved', index: 2 });
    // am unteren Rand erst austreten, Stelle bleibt
    step = stepExercise(step.exercises, 2, 1);
    expect(ids(step.exercises)).toEqual(['a', 'c:g', 'b', 'd']);
    expect(step).toMatchObject({ change: 'left', index: 2, groupId: 'g' });
    // wieder hoch: eintreten
    step = stepExercise(step.exercises, 2, -1);
    expect(ids(step.exercises)).toEqual(['a', 'c:g', 'b:g', 'd']);
    expect(step.change).toBe('joined');
    expect(step.exercises[2]!.groupParams).toEqual(step.exercises[1]!.groupParams);
    // a tritt von oben ein
    step = stepExercise(step.exercises, 0, 1);
    expect(ids(step.exercises)).toEqual(['a:g', 'c:g', 'b:g', 'd']);
    // am Listenrand ohne Gruppe passiert nichts
    expect(stepExercise(step.exercises, 3, 1).change).toBe('none');
    expect(groupsConsistent(step.exercises)).toBe(true);
  });

  it('decides group membership by position after dragging', () => {
    const { exercises } = groupExercises(
      [ex('a'), ex('b'), ex('c'), ex('d')],
      ['b', 'c'],
      'superset',
      'g',
    );
    // a zwischen b und c: tritt ein
    expect(ids(dropExercise(exercises, 0, 1))).toEqual(['b:g', 'a:g', 'c:g', 'd']);
    // b ans Ende: verlässt die Gruppe
    expect(ids(dropExercise(exercises, 1, 3))).toEqual(['a', 'c:g', 'd', 'b']);
    // c an den Anfang neben b? Nein: vor a, also ohne Gruppe
    expect(ids(dropExercise(exercises, 2, 0))).toEqual(['c', 'a', 'b:g', 'd']);
    // innerhalb bleibt die Gruppe
    expect(ids(dropExercise(exercises, 2, 1))).toEqual(['a', 'c:g', 'b:g', 'd']);
  });

  it('moves a whole group past the neighbouring exercise or group', () => {
    const first = groupExercises([ex('a'), ex('b'), ex('c'), ex('d')], ['b', 'c'], 'superset', 'g');
    expect(ids(moveGroup(first.exercises, 'g', -1))).toEqual(['b:g', 'c:g', 'a', 'd']);
    expect(ids(moveGroup(first.exercises, 'g', 1))).toEqual(['a', 'd', 'b:g', 'c:g']);
    const second = groupExercises(first.exercises, ['d'], 'emom', 'h');
    expect(ids(moveGroup(second.exercises, 'h', -1))).toEqual(['a', 'd:h', 'b:g', 'c:g']);
    expect(planBlocks(second.exercises).map((b) => b.kind)).toEqual(['single', 'group', 'group']);
  });

  it('detects split or inconsistent groups like the server', () => {
    const { exercises } = groupExercises([ex('a'), ex('b'), ex('c')], ['a', 'b'], 'superset', 'g');
    expect(groupsConsistent([exercises[0]!, exercises[2]!, exercises[1]!])).toBe(false);
    expect(
      groupsConsistent([exercises[0]!, { ...exercises[1]!, groupParams: { rounds: 9 } }]),
    ).toBe(false);
  });
});
