import {
  type PlausibilityLimits,
  type ResolveContext,
  checkPlausible,
  resolveValues,
} from './voice-action';

const REPS_WEIGHT: ResolveContext = {
  trackingType: 'reps_weight',
  fields: ['weightKg', 'reps'],
  current: { weightKg: 80, reps: 8 },
  unit: 'kg',
};

const LIMITS: PlausibilityLimits = {
  unit: 'kg',
  min: (field) => (field === 'reps' ? 1 : 0),
  max: (field) => (field === 'weightKg' ? 1000 : 999),
  step: () => 2.5,
};

describe('resolveValues', () => {
  it('ordnet Zahlen ohne Einheit nach dem bisherigen Wert zu', () => {
    expect(resolveValues([{ value: 8 }, { value: 80 }], REPS_WEIGHT)).toEqual({
      reps: 8,
      weightKg: 80,
    });
    expect(resolveValues([{ value: 80 }, { value: 8 }], REPS_WEIGHT)).toEqual({
      weightKg: 80,
      reps: 8,
    });
    expect(resolveValues([{ value: 12 }], REPS_WEIGHT)).toEqual({ reps: 12 });
    expect(resolveValues([{ value: 82.5 }], REPS_WEIGHT)).toEqual({ weightKg: 82.5 });
    // Bruchteile sind nie Wiederholungen
    expect(resolveValues([{ value: 7.5 }], REPS_WEIGHT)).toEqual({ weightKg: 7.5 });
  });

  it('übernimmt Einheiten und rechnet Pfund in kg um (FA-VOICE-05)', () => {
    expect(
      resolveValues(
        [
          { value: 8, kind: 'reps' },
          { value: 80, kind: 'weight', unit: 'kg' },
        ],
        REPS_WEIGHT,
      ),
    ).toEqual({ reps: 8, weightKg: 80 });
    expect(resolveValues([{ value: 180 }], { ...REPS_WEIGHT, unit: 'lb' })).toEqual({
      weightKg: 81.6,
    });
    expect(resolveValues([{ value: 100, kind: 'weight', unit: 'lbs' }], REPS_WEIGHT)).toEqual({
      weightKg: 45.4,
    });
  });

  it('ändert um einen Betrag, ohne Einheit das Gewicht', () => {
    expect(resolveValues([{ value: 2.5 }], REPS_WEIGHT, true)).toEqual({ weightKg: 82.5 });
    expect(resolveValues([{ value: -2, kind: 'reps' }], REPS_WEIGHT, true)).toEqual({ reps: 6 });
  });

  it('kennt Zeit, Strecke und Stufe; passt ein Wert zu keinem Feld, ist er nicht verstanden', () => {
    const endurance: ResolveContext = {
      trackingType: 'endurance',
      fields: ['durationSeconds', 'distanceMeters', 'intensityValue'],
      current: { durationSeconds: 1200 },
      unit: 'kg',
    };
    expect(resolveValues([{ value: 2.5, kind: 'distance', unit: 'km' }], endurance)).toEqual({
      distanceMeters: 2500,
    });
    expect(resolveValues([{ value: 8, kind: 'level' }], endurance)).toEqual({ intensityValue: 8 });
    expect(resolveValues([{ value: 30, kind: 'time', unit: 'min' }], endurance)).toEqual({
      durationSeconds: 1800,
    });
    expect(resolveValues([{ value: 80, kind: 'weight' }], endurance)).toBeNull();
    expect(resolveValues([{ value: 1 }, { value: 2 }, { value: 3 }], REPS_WEIGHT)).toBeNull();
  });
});

describe('checkPlausible', () => {
  it('fragt bei 800 kg nach 80 kg nach (FA-VOICE-04)', () => {
    expect(checkPlausible({ weightKg: 800, reps: 8 }, { weightKg: 80 }, LIMITS)).toEqual({
      kind: 'ask',
      field: 'weightKg',
      value: 800,
    });
    expect(checkPlausible({ weightKg: 85, reps: 8 }, { weightKg: 80 }, LIMITS)).toEqual({
      kind: 'ok',
    });
    expect(checkPlausible({ weightKg: 130 }, { weightKg: 80 }, LIMITS).kind).toBe('ask');
  });

  it('fragt bei mehr als 50 Wiederholungen und abseits der Gewichtsschritte nach', () => {
    expect(checkPlausible({ reps: 51 }, undefined, LIMITS)).toEqual({
      kind: 'ask',
      field: 'reps',
      value: 51,
    });
    expect(checkPlausible({ reps: 50 }, undefined, LIMITS).kind).toBe('ok');
    expect(checkPlausible({ weightKg: 81 }, { weightKg: 80 }, LIMITS).kind).toBe('ask');
  });

  it('lehnt Werte außerhalb der Grenzen ab', () => {
    expect(checkPlausible({ weightKg: 1200 }, undefined, LIMITS)).toEqual({
      kind: 'range',
      field: 'weightKg',
    });
    expect(checkPlausible({ reps: 0 }, undefined, LIMITS).kind).toBe('range');
  });
});
