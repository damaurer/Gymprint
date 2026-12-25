import type { LibraryExercise } from '../exercises/exercise-library';
import {
  type PlanPhotoExercise,
  type PlanPhotoResult,
  type PlanPhotoSet,
  adoptedRows,
  canAdopt,
  needsReview,
  photoPlanDraft,
  photoPlanExercise,
  photoTrackingType,
  planPhotoViews,
} from './plan-photo';

const set = (values: Partial<PlanPhotoSet>): PlanPhotoSet => ({
  reps: null,
  weightKg: null,
  durationSeconds: null,
  distanceMeters: null,
  ...values,
});

const item = (values: Partial<PlanPhotoExercise>): PlanPhotoExercise => ({
  text: 'Bankdrücken LH',
  sets: [],
  restSeconds: null,
  match: 'same',
  exercise: { id: 'bench', nameDe: 'Bankdrücken LH', nameEn: 'Bench Press' },
  alternatives: [],
  ...values,
});

const exercise = (values: Partial<LibraryExercise>): LibraryExercise =>
  ({
    id: 'bench',
    nameDe: 'Bankdrücken LH',
    nameEn: 'Bench Press',
    defaultTrackingType: 'reps_weight',
    trackingTypes: ['reps_weight'],
    unilateral: false,
    ...values,
  }) as LibraryExercise;

const result: PlanPhotoResult = {
  plans: [
    {
      name: 'Tag A',
      exercises: [
        item({ sets: [set({ reps: 10, weightKg: 60 }), set({ reps: 8, weightKg: 65 })] }),
        item({
          text: 'Goblet-Kniebeugen',
          match: 'similar',
          exercise: { id: 'goblet', nameDe: 'Goblet-Kniebeuge', nameEn: 'Goblet Squat' },
        }),
        item({ text: 'Zzyzx', match: 'none', exercise: null }),
      ],
    },
    { name: null, exercises: [item({})] },
  ],
};

const fallback = (number: number | null) => (number === null ? 'Vom Foto' : `Vom Foto ${number}`);

describe('plan-photo', () => {
  it('builds one view per plan with the server suggestion and a fallback name', () => {
    const views = planPhotoViews(result, fallback);
    expect(views.map((view) => view.name)).toEqual(['Tag A', 'Vom Foto 2']);
    expect(views.every((view) => view.adopt)).toBe(true);
    expect(views[0]!.rows.map((row) => row.exerciseId)).toEqual(['bench', 'goblet', null]);
    expect(
      planPhotoViews({ plans: [{ name: '  ', exercises: [item({})] }] }, fallback)[0]!.name,
    ).toBe('Vom Foto');
  });

  it('marks similar matches for review until the person chooses', () => {
    const [view] = planPhotoViews(result, fallback);
    const [same, similar, none] = view!.rows;
    expect(needsReview(same!)).toBe(false);
    expect(needsReview(similar!)).toBe(true);
    expect(needsReview(none!)).toBe(false);
    expect(needsReview({ ...similar!, chosen: true })).toBe(false);
  });

  it('adopts only rows with an exercise and needs a name and one exercise per marked plan', () => {
    const views = planPhotoViews(result, fallback);
    expect(adoptedRows(views[0]!)).toHaveLength(2);
    expect(canAdopt(views)).toBe(true);
    expect(canAdopt([{ ...views[0]!, name: ' ' }, views[1]!])).toBe(false);
    const empty = {
      ...views[1]!,
      rows: views[1]!.rows.map((row) => ({ ...row, exerciseId: null })),
    };
    expect(canAdopt([views[0]!, empty])).toBe(false);
    expect(canAdopt([views[0]!, { ...empty, adopt: false }])).toBe(true);
    expect(canAdopt(views.map((view) => ({ ...view, adopt: false })))).toBe(false);
  });

  it('chooses a tracking type that fits the values on the photo', () => {
    const plank = {
      defaultTrackingType: 'reps_bodyweight',
      trackingTypes: ['reps_bodyweight', 'hold_time'],
    };
    expect(photoTrackingType(plank, [set({ durationSeconds: 45 })])).toBe('hold_time');
    expect(photoTrackingType(plank, [set({ reps: 10 })])).toBe('reps_bodyweight');
    expect(photoTrackingType(plank, [])).toBe('reps_bodyweight');
  });

  it('takes the sets from the photo with the rest for every set', () => {
    const planExercise = photoPlanExercise(
      exercise({}),
      item({ sets: [set({ reps: 10, weightKg: 60.04 }), set({ reps: 8 })], restSeconds: 120 }),
    );
    expect(planExercise.exerciseId).toBe('bench');
    expect(planExercise.trackingType).toBe('reps_weight');
    expect(planExercise.sets).toEqual([
      { reps: 10, weightKg: 60, restSeconds: 120 },
      { reps: 8, restSeconds: 120 },
    ]);
  });

  it('fills missing required values and starts with default sets without values', () => {
    const shaped = photoPlanExercise(exercise({}), item({ sets: [set({ weightKg: 40 })] }));
    expect(shaped.sets[0]!.reps).toBeGreaterThan(0);
    expect(shaped.sets[0]!.restSeconds).toBeGreaterThan(0);
    const started = photoPlanExercise(exercise({}), item({ restSeconds: 75 }));
    expect(started.sets).toHaveLength(3);
    expect(started.sets.every((one) => one.restSeconds === 75)).toBe(true);
  });

  it('gives unilateral exercises values per side', () => {
    const lunge = exercise({ id: 'lunge', unilateral: true });
    const planExercise = photoPlanExercise(
      lunge,
      item({ sets: [set({ reps: 10 }), set({ reps: 10 })] }),
    );
    expect(planExercise.sets.map((one) => one.side)).toEqual(['left', 'right', 'left', 'right']);
  });

  it('builds a draft without exercises the device does not know', () => {
    const [view] = planPhotoViews(result, fallback);
    const draft = photoPlanDraft(view!, (id) => (id === 'bench' ? exercise({}) : undefined));
    expect(draft.name).toBe('Tag A');
    expect(draft.tags).toEqual([]);
    expect(draft.exercises.map((one) => one.exerciseId)).toEqual(['bench']);
  });
});
