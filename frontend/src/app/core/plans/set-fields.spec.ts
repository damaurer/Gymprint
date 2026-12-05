import type { SetTemplate } from './plan';
import {
  INTERVAL_PRESETS,
  REST_INTENSITY_PARAM,
  TRACKING_SPECS,
  TRACKING_TYPES,
  applyIntervalPreset,
  changeTrackingType,
  convertSets,
  fromRows,
  isUnilateral,
  matchesPreset,
  maxRows,
  shapeSet,
  toRows,
  trackingTypeOf,
  weightStep,
  withSides,
} from './set-fields';

describe('set fields per tracking type', () => {
  it('plans exactly the values of docs/01 §5a and leaves other fields empty', () => {
    const full: SetTemplate = {
      weightKg: 40,
      reps: 8,
      durationSeconds: 30,
      distanceMeters: 100,
      rounds: 4,
      intensityValue: 7,
      intensityUnit: 'watt',
      restSeconds: 60,
    };
    expect(shapeSet(full, 'reps_weight')).toEqual({ weightKg: 40, reps: 8, restSeconds: 60 });
    expect(shapeSet(full, 'reps_bodyweight')).toEqual({ reps: 8, weightKg: 40, restSeconds: 60 });
    expect(shapeSet(full, 'reps_assisted')).toEqual({ weightKg: 40, reps: 8, restSeconds: 60 });
    expect(shapeSet(full, 'hold_time')).toEqual({
      durationSeconds: 30,
      weightKg: 40,
      restSeconds: 60,
    });
    expect(shapeSet(full, 'interval')).toEqual({
      durationSeconds: 30,
      restSeconds: 60,
      rounds: 4,
      intensityValue: 7,
      intensityUnit: 'watt',
    });
    expect(shapeSet(full, 'endurance')).toEqual({
      durationSeconds: 30,
      distanceMeters: 100,
      intensityValue: 7,
      intensityUnit: 'watt',
    });
    // Gewicht und Strecke: Distanz oder Zeit, nie beides
    expect(shapeSet(full, 'weight_distance')).toEqual({
      weightKg: 40,
      distanceMeters: 100,
      restSeconds: 60,
    });
  });

  it('fills required values with start values', () => {
    expect(shapeSet({}, 'reps_weight')).toEqual({ reps: 10, restSeconds: 90 });
    expect(shapeSet({}, 'interval')).toEqual({ durationSeconds: 20, restSeconds: 10, rounds: 8 });
    expect(shapeSet({}, 'endurance')).toEqual({ durationSeconds: 1200 });
    expect(shapeSet({}, 'weight_distance')).toEqual({ distanceMeters: 20, restSeconds: 90 });
    expect(shapeSet({ intensityValue: 3 }, 'endurance')).toEqual({
      durationSeconds: 1200,
      intensityValue: 3,
      intensityUnit: 'level',
    });
  });

  it('keeps every field in the field list of its type', () => {
    for (const type of TRACKING_TYPES) {
      const spec = TRACKING_SPECS[type];
      for (const field of spec.required) expect(spec.fields).toContain(field);
      for (const field of spec.oneOf ?? []) expect(spec.fields).toContain(field);
    }
  });

  it('falls back to the default type of the exercise', () => {
    expect(trackingTypeOf({ trackingType: 'interval' }, 'endurance')).toBe('interval');
    expect(trackingTypeOf({}, 'endurance')).toBe('endurance');
    expect(trackingTypeOf({ trackingType: 'unknown' }, 'unknown')).toBe('reps_weight');
  });

  it('pairs sets per side and back again', () => {
    const sets: SetTemplate[] = [
      { reps: 10, restSeconds: 90 },
      { reps: 8, restSeconds: 60 },
    ];
    const sided = withSides(sets, true);
    expect(sided).toEqual([
      { reps: 10, restSeconds: 0, side: 'left' },
      { reps: 10, restSeconds: 90, side: 'right' },
      { reps: 8, restSeconds: 0, side: 'left' },
      { reps: 8, restSeconds: 60, side: 'right' },
    ]);
    expect(isUnilateral(sided)).toBe(true);
    expect(toRows(sided)).toHaveLength(2);
    expect(fromRows(toRows(sided))).toEqual(sided);
    expect(withSides(sided, false)).toEqual(sets);
    expect(withSides(sets, false)).toEqual(sets);
  });

  it('completes a lonely side to a pair', () => {
    expect(toRows([{ reps: 5, side: 'right', restSeconds: 30 }])).toEqual([
      {
        left: { reps: 5, side: 'left', restSeconds: 0 },
        right: { reps: 5, side: 'right', restSeconds: 30 },
      },
    ]);
  });

  it('limits pairs to half of the 30 set templates', () => {
    expect(maxRows(false)).toBe(30);
    expect(maxRows(true)).toBe(15);
    const many = Array.from({ length: 20 }, () => ({ reps: 5 }));
    expect(withSides(many, true)).toHaveLength(30);
  });

  it('converts sets when the tracking type changes', () => {
    const sets: SetTemplate[] = [
      { weightKg: 60, reps: 10, restSeconds: 120, side: 'left' },
      { weightKg: 60, reps: 10, restSeconds: 120, side: 'right' },
    ];
    expect(convertSets(sets, 'reps_assisted')).toEqual(sets);
    // Ohne Seiten in der Zielart wird das Paar ein Satz
    expect(convertSets(sets, 'interval')).toEqual([
      { durationSeconds: 20, restSeconds: 120, rounds: 8 },
    ]);
    expect(convertSets([], 'hold_time')).toEqual([{ durationSeconds: 30, restSeconds: 60 }]);
  });

  it('drops the rest intensity when the type has no phases', () => {
    const exercise = {
      id: 'x1',
      exerciseId: 'e1',
      trackingType: 'interval',
      params: { [REST_INTENSITY_PARAM]: 3 },
      sets: [{ durationSeconds: 40, restSeconds: 20, rounds: 10 }],
    };
    const endurance = changeTrackingType(exercise, 'endurance');
    expect(endurance).toEqual({
      id: 'x1',
      exerciseId: 'e1',
      trackingType: 'endurance',
      sets: [{ durationSeconds: 40 }],
    });
    expect(changeTrackingType(exercise, 'interval').params).toEqual({ restIntensity: 3 });
  });

  it('applies and recognizes interval presets', () => {
    const hiit = INTERVAL_PRESETS.find((preset) => preset.key === 'hiit')!;
    const set = applyIntervalPreset({ rounds: 3, intensityValue: 5, intensityUnit: 'level' }, hiit);
    expect(set).toEqual({
      durationSeconds: 40,
      restSeconds: 20,
      rounds: 10,
      intensityValue: 5,
      intensityUnit: 'level',
    });
    expect(matchesPreset(set, hiit)).toBe(true);
    expect(matchesPreset(set, INTERVAL_PRESETS[0]!)).toBe(false);
  });

  it('uses weight steps per equipment class', () => {
    expect(weightStep('barbell', 'kg')).toBe(2.5);
    expect(weightStep('dumbbell', 'kg')).toBe(2);
    expect(weightStep('machine', 'lb')).toBe(10);
    expect(weightStep(undefined, 'kg')).toBe(2.5);
  });
});
