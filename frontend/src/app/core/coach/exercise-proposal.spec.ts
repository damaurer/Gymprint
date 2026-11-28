import { proposalName, proposalStatus, proposalSummary } from './exercise-proposal';

describe('exercise proposal (#102)', () => {
  const now = Date.parse('2026-11-28T12:00:00Z');

  it('counts an open proposal past its expiry as expired, like statusAt on the server', () => {
    expect(proposalStatus({ status: 'open', expiresAt: '2026-11-29T12:00:00Z' }, now)).toBe('open');
    expect(proposalStatus({ status: 'open', expiresAt: '2026-11-28T12:00:00Z' }, now)).toBe(
      'expired',
    );
    expect(proposalStatus({ status: 'accepted', expiresAt: '2026-11-20T12:00:00Z' }, now)).toBe(
      'accepted',
    );
  });

  it('takes the name in the language of the interface, otherwise the other one', () => {
    expect(proposalName({ nameDe: 'Kniebeuge', nameEn: 'Squat' }, 'en')).toBe('Squat');
    expect(proposalName({ nameDe: '', nameEn: 'Squat' }, 'de')).toBe('Squat');
  });

  it('shortens the description to its first sentence', () => {
    expect(proposalSummary({ descriptionDe: 'Erst dies. Dann das.' }, 'de')).toBe('Erst dies.');
    expect(proposalSummary({ descriptionEn: 'x'.repeat(200) }, 'de', 20)).toBe(
      `${'x'.repeat(19)}…`,
    );
    expect(proposalSummary({}, 'de')).toBeNull();
  });
});
