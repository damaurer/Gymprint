import fixtures from '../../../../../docs/formate/kontrahenten-mitteilungen-fixtures.json';
import { RIVAL_SHARED_KINDS, shareableRecord } from './rival-events';

interface RecordCase {
  readonly name: string;
  readonly kind: string;
  readonly value: number | null;
  readonly previous: number | null;
  readonly priorSessions: number | null;
  readonly expected: boolean;
}

describe('rival-events', () => {
  describe('shareableRecord (gemeinsame Fälle mit RivalEventRules)', () => {
    for (const fixture of fixtures.records as readonly RecordCase[])
      it(fixture.name, () => {
        expect(
          shareableRecord(fixture.kind, fixture.value, fixture.previous, fixture.priorSessions),
        ).toBe(fixture.expected);
      });
  });

  it('teilt die geringste Unterstützung nie mit', () => {
    expect(RIVAL_SHARED_KINDS).not.toContain('least_assistance');
    expect(shareableRecord('least_assistance', 10, 15, 5)).toBe(false);
  });
});
