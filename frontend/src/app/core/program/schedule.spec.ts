import fixtures from '../../../../../docs/formate/faelliger-tag-fixtures.json';
import {
  type ScheduleDay,
  type ScheduleOverrideInput,
  type ScheduleSession,
  type ScheduleWeek,
  primaryEntry,
  scheduleWeek,
} from './schedule';

interface ScheduleCase {
  name: string;
  now: string;
  zone: string;
  weekStart: number;
  days: ScheduleDay[];
  overrides: ScheduleOverrideInput[];
  sessions: ScheduleSession[];
  expected: ScheduleWeek;
}

describe('schedule rules (shared cases with ScheduleRules on the server)', () => {
  for (const item of fixtures.cases as ScheduleCase[]) {
    it(item.name, () => {
      const week = scheduleWeek(item.days, item.overrides, item.sessions, {
        now: new Date(item.now),
        zone: item.zone,
        weekStart: item.weekStart,
      });
      expect(week).toEqual(item.expected);
    });
  }

  it('shows done before planned before moved in the week strip', () => {
    expect(
      primaryEntry({
        date: '2026-11-25',
        entries: [
          { dayId: 'B', state: 'moved' },
          { dayId: 'C', state: 'planned' },
        ],
      }),
    ).toEqual({ dayId: 'C', state: 'planned' });
    expect(primaryEntry({ date: '2026-11-25', entries: [] })).toBeNull();
  });
});
