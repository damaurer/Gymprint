import fixtures from '../../../../../docs/formate/statistik-fixtures.json';
import { weekStartDay, dayString } from '../dashboard/dashboard';
import {
  type StatisticsPeriod,
  type WeeklyStat,
  change,
  kpis,
  muscles,
  periodRange,
  previousRange,
  roundHalfUp,
  series,
  streak,
} from './statistics';

interface StatisticsCase {
  name: string;
  period: StatisticsPeriod;
  today: string;
  weekStart: number;
  defaultTarget: number;
  weeks: WeeklyStat[];
  expected: unknown;
}

describe('statistics rules (shared cases with StatisticsRules on the server)', () => {
  for (const item of fixtures.cases as StatisticsCase[]) {
    it(item.name, () => {
      const first = item.weeks[0]?.weekStart ?? null;
      const today = Math.round(Date.parse(`${item.today}T00:00:00Z`) / 86_400_000);
      const currentWeek = dayString(weekStartDay(today, item.weekStart));
      const range = periodRange(item.period, item.today, item.weekStart, first);
      const previous = previousRange(item.period, range);
      const weeks = series(item.weeks, range, item.defaultTarget);
      const current = kpis(weeks, currentWeek, first);
      const previousWeeks = previous ? series(item.weeks, previous, item.defaultTarget) : null;
      const previousKpis = previousWeeks ? kpis(previousWeeks, currentWeek, first) : null;
      expect({
        range,
        previousRange: previous,
        kpis: current,
        previousKpis,
        change: previousKpis ? change(current, previousKpis) : null,
        streak: streak(item.weeks, currentWeek, item.defaultTarget),
        weeks,
        muscles: muscles(weeks, previousWeeks),
      }).toEqual(item.expected);
    });
  }

  it('rounds half up away from zero like the server', () => {
    expect(roundHalfUp(5, 2)).toBe(3);
    expect(roundHalfUp(-5, 2)).toBe(-3);
    expect(roundHalfUp(-4, 3)).toBe(-1);
    expect(roundHalfUp(0, 7)).toBe(0);
  });
});
