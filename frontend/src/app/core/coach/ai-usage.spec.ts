import { type AiUsageOverview, currentMonth, monthDate, share } from './ai-usage';

const OVERVIEW: AiUsageOverview = {
  currency: 'USD',
  month: '2026-12',
  months: [
    {
      month: '2026-11',
      costMicros: 1_000_000,
      calls: 4,
      unpricedCalls: 0,
      tokens: { input: 1, cacheWrite: 0, cacheRead: 0, output: 1 },
    },
    {
      month: '2026-12',
      costMicros: 400_000,
      calls: 3,
      unpricedCalls: 1,
      tokens: { input: 1, cacheWrite: 0, cacheRead: 0, output: 1 },
    },
  ],
  kinds: [
    { kind: 'chat', costMicros: 300_000, calls: 2, unpricedCalls: 0 },
    { kind: 'plan', costMicros: 100_000, calls: 1, unpricedCalls: 1 },
  ],
  today: { runs: 1, quota: 30 },
  generatedAt: '2026-12-03T10:00:00Z',
};

describe('ai-usage', () => {
  it('reads months without shifting them by the time zone', () => {
    const date = monthDate('2026-01');
    expect(date.getUTCFullYear()).toBe(2026);
    expect(date.getUTCMonth()).toBe(0);
    expect(date.getMonth()).toBe(0);
  });

  it('finds the month the breakdown belongs to', () => {
    expect(currentMonth(OVERVIEW)?.costMicros).toBe(400_000);
    expect(currentMonth({ ...OVERVIEW, month: '2027-01' })).toBeUndefined();
  });

  it('computes shares of the month in whole percent', () => {
    expect(share(OVERVIEW.kinds[0], OVERVIEW)).toBe(75);
    expect(share(OVERVIEW.kinds[1], OVERVIEW)).toBe(25);
    const free = {
      ...OVERVIEW,
      kinds: [{ kind: 'chat' as const, costMicros: 0, calls: 1, unpricedCalls: 0 }],
    };
    expect(share(free.kinds[0], free)).toBe(0);
  });
});
