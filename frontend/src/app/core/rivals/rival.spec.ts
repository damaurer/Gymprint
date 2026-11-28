import {
  RIVAL_CONSENT_VERSION,
  type RivalProfile,
  afterConsent,
  consented,
  quietHours,
  rivalStatus,
} from './rival';

function profile(patch: Partial<RivalProfile> = {}): RivalProfile {
  return {
    id: 'p1',
    active: true,
    shareValues: true,
    hideDetails: false,
    quietFrom: null,
    quietTo: null,
    consentVersion: RIVAL_CONSENT_VERSION,
    consentedAt: '2026-11-28T12:00:00Z',
    excludedAt: null,
    ...patch,
  };
}

describe('rival rules', () => {
  it('is off without a profile or after a revoked consent', () => {
    expect(rivalStatus(null)).toBe('none');
    expect(rivalStatus(undefined)).toBe('none');
    expect(rivalStatus(profile({ consentVersion: null, active: false }))).toBe('none');
  });

  it('pauses when switched off and keeps the consent', () => {
    expect(rivalStatus(profile())).toBe('active');
    expect(rivalStatus(profile({ active: false }))).toBe('paused');
    expect(consented('paused')).toBe(true);
    expect(consented('active')).toBe(true);
  });

  it('rests with an older consent version until agreed again', () => {
    expect(rivalStatus(profile({ consentVersion: RIVAL_CONSENT_VERSION }), 2)).toBe('outdated');
    expect(consented('outdated')).toBe(false);
  });

  it('wins exclusion over everything else', () => {
    expect(rivalStatus(profile({ excludedAt: '2026-11-28T12:00:00Z' }))).toBe('excluded');
    expect(consented('excluded')).toBe(false);
    expect(consented('none')).toBe(false);
  });

  it('ends a temporary exclusion when its period expires', () => {
    const excluded = profile({
      excludedAt: '2026-11-20T12:00:00Z',
      excludedUntil: '2026-11-27T12:00:00Z',
    });
    expect(rivalStatus(excluded, undefined, Date.parse('2026-11-27T11:59:00Z'))).toBe('excluded');
    expect(rivalStatus(excluded, undefined, Date.parse('2026-11-27T12:01:00Z'))).toBe('active');
  });

  it('knows quiet hours only as a pair', () => {
    expect(quietHours(profile({ quietFrom: '22:00', quietTo: '07:00' }))).toEqual({
      from: '22:00',
      to: '07:00',
    });
    expect(quietHours(profile({ quietFrom: '22:00' }))).toBeNull();
    expect(quietHours(null)).toBeNull();
  });

  it('continues to connecting when started from "add rival"', () => {
    expect(afterConsent('connect')).toBe('/rivals/connect');
    expect(afterConsent(null)).toBe('/settings/rivals');
  });
});
