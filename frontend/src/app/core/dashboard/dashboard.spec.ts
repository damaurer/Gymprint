import fixtures from '../../../../../docs/formate/dashboard-fixtures.json';
import {
  type DashboardSession,
  type DashboardSummary,
  isoWeekday,
  localDay,
  summarize,
} from './dashboard';

interface DashboardCase {
  name: string;
  now: string;
  zone: string;
  weekStart: number;
  weeklyTarget: number;
  sessions: DashboardSession[];
  expected: DashboardSummary;
}

describe('dashboard rules (shared cases with DashboardRules on the server)', () => {
  for (const item of fixtures.cases as DashboardCase[]) {
    it(item.name, () => {
      const summary = summarize(item.sessions, {
        now: new Date(item.now),
        zone: item.zone,
        weekStart: item.weekStart,
        weeklyTarget: item.weeklyTarget,
      });
      expect(summary).toEqual(item.expected);
    });
  }

  it('finds the calendar day in the given time zone', () => {
    expect(localDay('2026-11-22T23:30:00Z', 'Europe/Berlin')).toBe(
      localDay('2026-11-23T12:00:00Z', 'UTC'),
    );
    expect(isoWeekday(localDay('2026-11-23T12:00:00Z', 'UTC'))).toBe(1);
    expect(isoWeekday(localDay('2026-11-29T12:00:00Z', 'UTC'))).toBe(7);
  });
});
