import {
  EMPTY_PROFILE,
  bodyMeasurementId,
  changedFields,
  consentActive,
  exercisePreferenceId,
  latestConsent,
  latestMeasurement,
  sectionFilled,
  toLimitation,
  toProfile,
  wireFields,
} from './profile';

const OWNER = '11111111-1111-4111-8111-111111111111';
const NONE = { measurements: [], limitation: null, preferences: [], notes: [] };

describe('profile rules', () => {
  it('derives the same ids as ProfileIds on the server', async () => {
    expect(await bodyMeasurementId(OWNER, '2026-11-27')).toBe(
      '10eeed61-7825-8939-84cd-11f2bc8db231',
    );
    expect(await exercisePreferenceId(OWNER, '22222222-2222-4222-8222-222222222222')).toBe(
      'e920ecf4-ea7a-82dd-b938-62bcb40b7e35',
    );
  });

  it('accepts only a current, unrevoked consent', () => {
    const consent = {
      id: 'c',
      consentVersion: 1,
      grantedAt: '2026-11-02T09:00:00Z',
      revoked: false,
      revokedAt: null,
    };
    expect(consentActive(consent)).toBe(true);
    expect(consentActive({ ...consent, revoked: true })).toBe(false);
    expect(consentActive({ ...consent, revokedAt: '2026-11-03T09:00:00Z' })).toBe(false);
    expect(consentActive({ ...consent, consentVersion: 0 })).toBe(false);
    expect(consentActive(null)).toBe(false);
    expect(
      latestConsent([consent, { ...consent, id: 'd', grantedAt: '2026-11-20T09:00:00Z' }])?.id,
    ).toBe('d');
  });

  it('reads records defensively and keeps only known values', () => {
    const profile = toProfile({
      id: OWNER,
      fieldClock: {},
      mainGoal: 'flying',
      experience: 'expert',
      knownMaxes: { 'ex-squat': 120, 'ex-curl': 40 },
    });
    expect(profile.mainGoal).toBeNull();
    expect(profile.experience).toBe('expert');
    expect(profile.knownMaxes).toEqual({ 'ex-squat': 120 });
    expect(
      toLimitation({ id: OWNER, fieldClock: {}, bodyAreas: ['knee_left', 'neck', 'wing'] })
        ?.bodyAreas,
    ).toEqual(['neck', 'knee_left']);
  });

  it('sends only changed fields and empty maxima as null', () => {
    const current = {
      ...EMPTY_PROFILE,
      mainGoal: 'strength' as const,
      knownMaxes: { 'ex-squat': 100 },
    };
    expect(changedFields(current, { mainGoal: 'strength', daysPerWeek: 3 })).toEqual({
      daysPerWeek: 3,
    });
    expect(wireFields(changedFields(current, { knownMaxes: {} }))).toEqual({ knownMaxes: null });
  });

  it('knows whether a section is filled and finds the latest measurement', () => {
    expect(sectionFilled('goal', EMPTY_PROFILE, NONE)).toBe(false);
    expect(sectionFilled('availability', { ...EMPTY_PROFILE, preferredWeekdays: 5 }, NONE)).toBe(
      true,
    );
    const measurements = [
      { id: 'a', date: '2026-11-20', weightKg: 82, bodyFatPct: 18 },
      { id: 'b', date: '2026-11-25', weightKg: 81, bodyFatPct: null },
    ];
    expect(latestMeasurement(measurements, 'weightKg')?.id).toBe('b');
    expect(latestMeasurement(measurements, 'bodyFatPct')?.id).toBe('a');
    expect(sectionFilled('body', EMPTY_PROFILE, { ...NONE, measurements })).toBe(true);
  });
});
