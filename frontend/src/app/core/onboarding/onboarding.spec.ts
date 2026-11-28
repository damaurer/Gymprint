import {
  type Onboarding,
  type OnboardingFieldState,
  fieldText,
  isEnough,
  profileComplete,
  recognized,
  understoodFields,
  understoodText,
} from './onboarding';

const t = (key: string, params?: Record<string, unknown>) =>
  params ? `${key}(${Object.values(params).join(',')})` : key;

function field(
  name: OnboardingFieldState['field'],
  status: OnboardingFieldState['status'],
  value: unknown = null,
): OnboardingFieldState {
  return { field: name, required: false, status, value, confidence: null, quote: null };
}

function onboarding(fields: OnboardingFieldState[], extra: Partial<Onboarding> = {}): Onboarding {
  return {
    id: 'o1',
    conversationId: 'c1',
    status: 'running',
    repeated: false,
    questions: 0,
    remaining: 4,
    pending: null,
    fields,
    assumptions: [],
    consent: null,
    working: false,
    proposalId: null,
    startedAt: '2026-11-28T10:00:00Z',
    endedAt: null,
    messages: [],
    ...extra,
  };
}

describe('onboarding rules', () => {
  it('formats every kind of value', () => {
    expect(fieldText('goal', 'hypertrophy', t)).toBe('profile.goal.value.hypertrophy');
    expect(fieldText('days_per_week', 3, t)).toBe('onboarding.value.days(3)');
    expect(fieldText('preferred_days', ['monday', 'friday'], t)).toBe(
      'onboarding.value.weekday.monday, onboarding.value.weekday.friday',
    );
    expect(fieldText('location_detection', true, t)).toBe('onboarding.value.yes');
    expect(fieldText('gym', { kind: 'gym', id: 'g1', name: 'Studio Mitte' }, t)).toBe(
      'Studio Mitte',
    );
    expect(fieldText('gym', { kind: 'none' }, t)).toBe('onboarding.value.gymNone');
    expect(
      fieldText('limitations', { bodyAreas: ['shoulder_left'], avoidedMovements: [] }, t),
    ).toBe('profile.limitations.area.shoulder_left');
    expect(
      fieldText(
        'preferences',
        { favorites: [{ id: 'e1', name: 'Kniebeuge' }], disliked: [], unresolved: ['Zirkel'] },
        t,
      ),
    ).toBe('onboarding.value.favorites(Kniebeuge) · Zirkel');
    expect(fieldText('exclusions', ['Burpees'], t)).toBe('Burpees');
    expect(fieldText('notes', null, t)).toBe('onboarding.value.none');
  });

  it('lists recognized fields in a fixed order, without missing or consent-needed ones', () => {
    const state = onboarding([
      field('session_minutes', 'recognized', 60),
      field('goal', 'confirmed', 'strength'),
      field('limitations', 'consent_needed'),
      field('experience', 'uncertain', 'beginner'),
      field('gym', 'missing'),
    ]);
    expect(recognized(state).map((entry) => entry.field)).toEqual([
      'goal',
      'experience',
      'session_minutes',
    ]);
  });

  it('finds what an answer added or changed for "Got it: …"', () => {
    const before = onboarding([
      field('goal', 'confirmed', 'strength'),
      field('days_per_week', 'missing'),
    ]);
    const after = onboarding([
      field('goal', 'confirmed', 'strength'),
      field('days_per_week', 'recognized', 3),
      field('session_minutes', 'recognized', 60),
    ]);
    const fields = understoodFields(before, after);
    expect(fields).toEqual(['days_per_week', 'session_minutes']);
    expect(understoodText(after, fields, t)).toBe(
      'onboarding.value.days(3) · onboarding.value.minutes(60)',
    );
  });

  it('recognizes "that is enough" in both languages', () => {
    expect(isEnough('Reicht so, erstell den Plan!')).toBe(true);
    expect(isEnough('reicht')).toBe(true);
    expect(isEnough("That's enough")).toBe(true);
    expect(isEnough('Erstell mir den Plan')).toBe(true);
    expect(isEnough('Das reicht mir nicht, ich will mehr Tage')).toBe(false);
    expect(isEnough('Muskelaufbau')).toBe(false);
  });

  it('knows when the profile holds everything required for a first plan', () => {
    const profile = {
      mainGoal: 'strength',
      experience: 'beginner',
      daysPerWeek: 3,
      sessionMinutes: 60,
    };
    expect(profileComplete(profile)).toBe(true);
    expect(profileComplete({ ...profile, sessionMinutes: null })).toBe(false);
    expect(profileComplete(null)).toBe(false);
  });
});
