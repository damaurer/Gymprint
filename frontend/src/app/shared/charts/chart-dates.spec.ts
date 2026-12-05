import {
  addDays,
  calendarWeeks,
  endOfMonth,
  isoDay,
  isoWeek,
  monthTicks,
  startOfWeek,
  weekTicks,
  weekdayOrder,
} from './chart-dates';

describe('chart date helpers', () => {
  it('adds days across months and years', () => {
    expect(addDays('2026-11-27', 5)).toBe('2026-12-02');
    expect(addDays('2027-01-01', -1)).toBe('2026-12-31');
    expect(addDays('2028-02-28', 1)).toBe('2028-02-29');
  });

  it('knows ISO weekdays', () => {
    expect(isoDay('2026-11-23')).toBe(1);
    expect(isoDay('2026-11-29')).toBe(7);
  });

  it.each([
    ['2026-11-27', 48],
    ['2026-01-01', 1],
    ['2027-01-01', 53],
    ['2027-01-04', 1],
    ['2024-12-30', 1],
    ['2021-01-03', 53],
  ])('puts %s into ISO week %d', (day, week) => {
    expect(isoWeek(day)).toBe(week);
  });

  it('finds the start of the week for Monday and Sunday starts', () => {
    expect(startOfWeek('2026-11-27')).toBe('2026-11-23');
    expect(startOfWeek('2026-11-23')).toBe('2026-11-23');
    expect(startOfWeek('2026-11-27', 7)).toBe('2026-11-22');
    expect(startOfWeek('2026-11-22', 7)).toBe('2026-11-22');
  });

  it('labels each week with its ISO week, also for weeks starting on Sunday', () => {
    expect(weekTicks(['2026-11-09', '2026-11-16'], (w) => `KW ${w}`)).toEqual([
      { index: 0, label: 'KW 46' },
      { index: 1, label: 'KW 47' },
    ]);
    // Woche ab Sonntag, 27.12.2026: Donnerstag ist der 31.12. (KW 53)
    expect(weekTicks(['2026-12-27'], (w) => `KW ${w}`)).toEqual([{ index: 0, label: 'KW 53' }]);
  });

  it('labels the first entry of every month', () => {
    const days = ['2026-09-21', '2026-09-28', '2026-10-05', '2026-10-12', '2026-11-02'];
    expect(monthTicks(days, (day) => day.slice(5, 7))).toEqual([
      { index: 0, label: '09' },
      { index: 2, label: '10' },
      { index: 4, label: '11' },
    ]);
    expect(monthTicks([], String)).toEqual([]);
  });

  it('builds a month grid with empty cells around the month', () => {
    const weeks = calendarWeeks('2026-11-01', endOfMonth('2026-11'));
    expect(weeks).toHaveLength(6);
    expect(weeks[0]).toEqual([null, null, null, null, null, null, '2026-11-01']);
    expect(weeks[5]).toEqual(['2026-11-30', null, null, null, null, null, null]);
    expect(weeks.flat().filter(Boolean)).toHaveLength(30);
  });

  it('starts the grid on Sunday when the week starts on Sunday', () => {
    const weeks = calendarWeeks('2026-11-01', '2026-11-30', 7);
    expect(weeks[0][0]).toBe('2026-11-01');
    expect(weeks).toHaveLength(5);
  });

  it('builds a year grid of 53 weeks and nothing for an empty range', () => {
    expect(calendarWeeks('2025-11-28', '2026-11-27')).toHaveLength(53);
    expect(calendarWeeks('2026-11-28', '2026-11-27')).toEqual([]);
  });

  it('knows the last day of a month', () => {
    expect(endOfMonth('2028-02')).toBe('2028-02-29');
    expect(endOfMonth('2026-12')).toBe('2026-12-31');
  });

  it('orders weekdays from the start of the week', () => {
    expect(weekdayOrder()).toEqual([1, 2, 3, 4, 5, 6, 7]);
    expect(weekdayOrder(7)).toEqual([7, 1, 2, 3, 4, 5, 6]);
  });
});
