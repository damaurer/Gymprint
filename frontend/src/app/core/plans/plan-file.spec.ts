import localiftMuscles from '../../../../../docs/formate/localift-muskelgruppen.json';
import { libraryExercise } from '../../../testing/exercises';
import type { LibraryExercise } from '../exercises/exercise-library';
import type { PlanDraft } from './plan';
import {
  LOCALIFT_CATEGORIES,
  LOCALIFT_MUSCLES,
  PLAN_FILE_TYPE,
  PlanFileError,
  buildPlanFile,
  localiftMuscle,
  parsePlanFile,
  planFileName,
  resolveImport,
} from './plan-file';

const SQUAT = libraryExercise({ id: 'g-squat', slug: 'ex-kniebeuge' });
const BENCH = libraryExercise({
  id: 'g-bench',
  slug: 'ex-bankdruecken',
  nameDe: 'Bankdrücken',
  nameEn: 'Bench Press',
  aliases: ['Flachbank'],
  sourceRef: 'ex-bench',
  category: 'push',
  movementPattern: 'horizontal_press',
  muscleGroups: ['chest'],
});
const PULLUP = libraryExercise({
  id: 'g-pullup',
  slug: 'ex-klimmzug',
  nameDe: 'Klimmzug',
  nameEn: 'Pull-up',
  equipment: 'pull_up_bar',
  defaultTrackingType: 'reps_bodyweight',
  trackingTypes: ['reps_bodyweight', 'reps_assisted'],
});
const OWN = libraryExercise({
  id: 'o-sled',
  slug: 'ex-o-sled',
  nameDe: 'Schlitten ziehen',
  nameEn: 'Sled pull',
  origin: 'member',
  visibility: 'private',
  reviewStatus: 'unreviewed',
  source: 'member',
  category: 'conditioning',
  movementPattern: 'carry',
  equipment: 'sled',
  muscleGroups: ['quads'],
  defaultTrackingType: 'weight_distance',
  trackingTypes: ['weight_distance'],
});

function lookup(...exercises: LibraryExercise[]) {
  const byId = new Map(exercises.map((exercise) => [exercise.id, exercise]));
  return (id: string) => byId.get(id);
}

const PLAN: PlanDraft = {
  name: 'Push A',
  description: 'Montag',
  tags: ['strength', 'push'],
  exercises: [
    {
      id: 'pe1',
      exerciseId: 'g-squat',
      trackingType: 'reps_weight',
      groupId: 'grp-1',
      groupType: 'superset',
      groupParams: { rounds: 3 },
      sets: [{ weightKg: 100, reps: 5, restSeconds: 0 }],
    },
    {
      id: 'pe2',
      exerciseId: 'o-sled',
      trackingType: 'weight_distance',
      groupId: 'grp-1',
      groupType: 'superset',
      groupParams: { rounds: 3 },
      sets: [{ weightKg: 40, distanceMeters: 20, restSeconds: 90 }],
    },
  ],
};

describe('plan file', () => {
  it('writes global exercises only by slug and carries definitions of own exercises', () => {
    const file = buildPlanFile(
      PLAN,
      lookup(SQUAT, OWN),
      new Set(['o-sled']),
      new Date('2026-11-26T08:00:00Z'),
    );

    expect(file).toEqual({
      type: PLAN_FILE_TYPE,
      version: 1,
      exportedAt: '2026-11-26T08:00:00.000Z',
      plan: {
        name: 'Push A',
        description: 'Montag',
        tags: ['strength', 'push'],
        exercises: [
          {
            exercise: 'ex-kniebeuge',
            trackingType: 'reps_weight',
            group: 'g1',
            groupType: 'superset',
            groupParams: { rounds: 3 },
            sets: [{ weightKg: 100, reps: 5, restSeconds: 0 }],
          },
          {
            exercise: 'ex-o-sled',
            trackingType: 'weight_distance',
            group: 'g1',
            groupType: 'superset',
            groupParams: { rounds: 3 },
            sets: [{ weightKg: 40, distanceMeters: 20, restSeconds: 90 }],
          },
        ],
      },
      exercises: [
        expect.objectContaining({
          slug: 'ex-o-sled',
          nameDe: 'Schlitten ziehen',
          equipment: 'sled',
          defaultTrackingType: 'weight_distance',
        }),
      ],
    });
    // Keine UUIDs von Plan, Planübungen oder Gruppen in der Datei
    expect(JSON.stringify(file)).not.toMatch(/"(pe1|pe2|grp-1|g-squat|o-sled)"/);
  });

  it('reads its own file back into the same plan with new ids', () => {
    const file = buildPlanFile(PLAN, lookup(SQUAT, OWN), new Set(['o-sled']), new Date());

    // Andere Person: kennt die Kniebeuge, aber nicht die eigene Übung
    const resolved = resolveImport(parsePlanFile(JSON.stringify(file)), [SQUAT, BENCH], new Set());

    expect(resolved.create).toEqual([
      { id: expect.any(String), draft: expect.objectContaining({ nameDe: 'Schlitten ziehen' }) },
    ]);
    const [first, second] = resolved.draft.exercises;
    expect(first).toEqual({
      ...PLAN.exercises[0],
      id: expect.any(String),
      groupId: expect.any(String),
    });
    expect(second).toEqual({
      ...PLAN.exercises[1],
      id: expect.any(String),
      exerciseId: resolved.create[0]!.id,
      groupId: first!.groupId,
    });
    expect(first!.id).not.toBe('pe1');
    expect(first!.groupId).not.toBe('grp-1');
    expect(resolved.draft).toMatchObject({
      name: 'Push A',
      description: 'Montag',
      tags: ['strength', 'push'],
    });
  });

  it('reuses an own exercise with the same slug or name instead of creating a duplicate', () => {
    const file = JSON.stringify(
      buildPlanFile(PLAN, lookup(SQUAT, OWN), new Set(['o-sled']), new Date()),
    );

    const same = resolveImport(parsePlanFile(file), [SQUAT, OWN], new Set(['o-sled']));
    expect(same.create).toEqual([]);
    expect(same.draft.exercises[1]!.exerciseId).toBe('o-sled');

    const renamed = libraryExercise({
      ...OWN,
      id: 'o-mine',
      slug: 'ex-o-mine',
      nameDe: 'SCHLITTEN-ZIEHEN',
    });
    const byName = resolveImport(parsePlanFile(file), [SQUAT, renamed], new Set(['o-mine']));
    expect(byName.create).toEqual([]);
    expect(byName.matched.map((exercise) => exercise.id)).toEqual(['o-mine']);
  });

  it('follows merged exercises and fails on unknown slugs', () => {
    const merged = libraryExercise({ ...SQUAT, reviewStatus: 'merged', mergedIntoId: 'g-bench' });
    const file = JSON.stringify(
      buildPlanFile(PLAN, lookup(SQUAT, OWN), new Set(['o-sled']), new Date()),
    );

    expect(
      resolveImport(parsePlanFile(file), [merged, BENCH], new Set()).draft.exercises[0]!.exerciseId,
    ).toBe('g-bench');
    expect(() => resolveImport(parsePlanFile(file), [BENCH], new Set())).toThrow(
      new PlanFileError('unknownExercise'),
    );
  });

  it('imports LOCALlift plans: known exercises by id or name, unknown ones as own exercises', () => {
    const localift = {
      type: 'localift-plan',
      version: 1,
      plan: {
        name: 'Oberkörper',
        description: '',
        tags: ['Push', 'Kraft'],
        estimatedDuration: 45,
        exercises: [
          {
            id: 'a',
            exerciseId: 'ex-custom-1',
            order: 2,
            sets: [{ id: 's3', weight: 0, weightUnit: 'kg', reps: 12, restSeconds: 60 }],
          },
          {
            id: 'b',
            exerciseId: 'ex-bench',
            order: 0,
            sets: [
              { id: 's1', weight: 135, weightUnit: 'lbs', reps: 8, restSeconds: 120 },
              { id: 's2', weight: 60, weightUnit: 'kg', reps: 8, restSeconds: 120 },
            ],
          },
          {
            id: 'c',
            exerciseId: 'ex-pullup-old',
            order: 1,
            sets: [{ id: 's4', weight: 0, weightUnit: 'kg', reps: 6, restSeconds: 90 }],
          },
        ],
      },
      exercises: [
        {
          id: 'ex-bench',
          name: 'Bench Press',
          equipment: 'barbell',
          muscleGroups: ['chest'],
          category: 'Push',
        },
        {
          id: 'ex-pullup-old',
          name: 'Klimmzug',
          equipment: 'bodyweight',
          muscleGroups: ['back'],
          category: 'Pull',
        },
        {
          id: 'ex-custom-1',
          name: 'Liegestütz eng',
          equipment: 'bodyweight',
          muscleGroups: ['triceps', 'Brust', 'unbekannt'],
          category: 'Custom',
          description: 'Hände eng',
        },
      ],
    };

    const resolved = resolveImport(
      parsePlanFile(JSON.stringify(localift)),
      [SQUAT, BENCH, PULLUP],
      new Set(),
    );

    expect(resolved.format).toBe('localift');
    expect(resolved.draft.tags).toEqual(['push']);
    expect(resolved.draft.description).toBeNull();
    expect(resolved.draft.exercises.map((exercise) => exercise.exerciseId)).toEqual([
      'g-bench',
      'g-pullup',
      resolved.create[0]!.id,
    ]);
    expect(resolved.draft.exercises[0]).toMatchObject({
      trackingType: 'reps_weight',
      sets: [
        { weightKg: 61.2, reps: 8, restSeconds: 120 },
        { weightKg: 60, reps: 8, restSeconds: 120 },
      ],
    });
    expect(resolved.draft.exercises[1]).toMatchObject({
      trackingType: 'reps_bodyweight',
      sets: [{ reps: 6, restSeconds: 90 }],
    });
    expect(resolved.create[0]!.draft).toEqual({
      nameDe: 'Liegestütz eng',
      nameEn: 'Liegestütz eng',
      descriptionDe: 'Hände eng',
      descriptionEn: 'Hände eng',
      aliases: [],
      category: 'push',
      movementPattern: 'elbow_extension',
      equipment: 'bodyweight',
      muscleGroups: ['triceps', 'chest'],
      difficulty: null,
      defaultTrackingType: 'reps_bodyweight',
      trackingTypes: ['reps_bodyweight'],
      unilateral: false,
    });
    expect(resolved.matched.map((exercise) => exercise.id)).toEqual(['g-bench', 'g-pullup']);
  });

  it.each([
    ['not json', 'notJson'],
    ['[]', 'unknownFormat'],
    ['{"type":"other"}', 'unknownFormat'],
    ['{"type":"gymprint-plan","version":2}', 'unsupportedVersion'],
    ['{"type":"localift-plan","version":3}', 'unsupportedVersion'],
    ['{"type":"gymprint-plan","version":1,"plan":{"name":"","exercises":[]}}', 'invalid'],
    [
      '{"type":"gymprint-plan","version":1,"plan":{"name":"A","exercises":[{"exercise":"ex-a","sets":[{"reps":-1}]}]}}',
      'invalid',
    ],
    [
      '{"type":"gymprint-plan","version":1,"plan":{"name":"A","exercises":[{"exercise":"ex-a","trackingType":"swim","sets":[]}]}}',
      'invalid',
    ],
    [
      '{"type":"localift-plan","version":1,"plan":{"name":"A","exercises":[{"exerciseId":"x","sets":[]}]},"exercises":[]}',
      'invalid',
    ],
  ])('rejects %s as a whole (%s)', (text, code) => {
    expect(() => parsePlanFile(text)).toThrow(new PlanFileError(code as never));
  });

  it('rejects plans with separated groups and too many exercises', () => {
    const exercise = (group?: string) => ({
      exercise: 'ex-kniebeuge',
      ...(group ? { group, groupType: 'superset' } : {}),
      sets: [],
    });
    const file = (exercises: unknown[]) =>
      JSON.stringify({ type: 'gymprint-plan', version: 1, plan: { name: 'A', exercises } });

    expect(() => parsePlanFile(file([exercise('g1'), exercise(), exercise('g1')]))).toThrow(
      new PlanFileError('invalid'),
    );
    expect(() => parsePlanFile(file(Array.from({ length: 51 }, () => exercise())))).toThrow(
      new PlanFileError('tooManyExercises'),
    );
  });

  it('names the file after the plan', () => {
    expect(planFileName('Push A / Montag')).toBe('push-a-montag.gymprint.json');
    expect(planFileName('Übungen für Rücken')).toBe('ubungen-fur-rucken.gymprint.json');
    expect(planFileName('🏋️')).toBe('plan.gymprint.json');
  });
});

describe('LOCALlift muscle groups (shared with the server, #95)', () => {
  for (const [label, value] of Object.entries(localiftMuscles.muscleGroups)) {
    it(`maps ${label} to ${value}`, () => {
      expect(localiftMuscle(label)).toBe(value);
    });
  }

  it('has exactly the entries of the shared file', () => {
    expect(Object.keys(LOCALIFT_MUSCLES)).toHaveLength(
      Object.keys(localiftMuscles.muscleGroups).length,
    );
    expect(Object.keys(LOCALIFT_CATEGORIES)).toHaveLength(
      Object.keys(localiftMuscles.categories).length,
    );
  });
});
