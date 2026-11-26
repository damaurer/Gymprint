import { bestSet, sessionWork, simpleInsight } from './exercise-insight';

describe('exercise insight', () => {
  it('picks the best set by weight, then reps (FR-05), without warm-ups', () => {
    expect(
      bestSet([
        { weightKg: 60, reps: 10 },
        { weightKg: 62.5, reps: 8 },
        { weightKg: 62.5, reps: 9 },
        { weightKg: 80, reps: 3, warmup: true },
      ]),
    ).toEqual({ weightKg: 62.5, reps: 9 });
    expect(bestSet([{ durationSeconds: 45 }, { durationSeconds: 60 }])).toEqual({
      durationSeconds: 60,
    });
    expect(bestSet([])).toBeUndefined();
  });

  it('measures the work of a session as volume or as reps, time or distance', () => {
    expect(
      sessionWork([
        { weightKg: 60, reps: 10 },
        { weightKg: 62.5, reps: 8 },
      ]),
    ).toBe(1100);
    expect(sessionWork([{ reps: 12 }, { reps: 10 }])).toBe(22);
    expect(sessionWork([{ durationSeconds: 40, rounds: 10 }])).toBe(400);
  });

  it('shows the last and best set and a trend between the last two sessions', () => {
    expect(simpleInsight([])).toBeNull();
    const latest = { finishedAt: '2026-11-25', sets: [{ weightKg: 62.5, reps: 9 }] };
    const before = { finishedAt: '2026-11-22', sets: [{ weightKg: 65, reps: 6 }] };
    expect(simpleInsight([latest])).toEqual({
      last: { weightKg: 62.5, reps: 9 },
      best: { weightKg: 62.5, reps: 9 },
      trend: undefined,
    });
    expect(simpleInsight([latest, before])).toEqual({
      last: { weightKg: 62.5, reps: 9 },
      best: { weightKg: 65, reps: 6 },
      trend: 'up',
    });
    expect(simpleInsight([before, latest])?.trend).toBe('down');
    expect(simpleInsight([latest, latest])?.trend).toBe('same');
  });
});
