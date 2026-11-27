import type { LocalRecord } from '../offline/local-db';
import { previousSameDay, sessionResult } from './workout-result';

function session(id: string, overrides: Record<string, unknown> = {}): LocalRecord {
  return {
    id,
    fieldClock: {},
    planId: 'push',
    planName: 'Push',
    startedAt: '2026-11-20T10:00:00.000Z',
    endedAt: '2026-11-20T10:45:00.000Z',
    exercises: [],
    ...overrides,
  } as LocalRecord;
}

const BENCH = (sets: Record<string, unknown>[], targets?: Record<string, unknown>[]) => ({
  id: 'se-' + sets.map((set) => set['id']).join(),
  exerciseId: 'bench',
  exerciseName: 'Bankdrücken',
  trackingType: 'reps_weight',
  ...(targets ? { targets } : {}),
  sets,
});

const PLANK = (sets: Record<string, unknown>[]) => ({
  id: 'sp-' + sets.map((set) => set['id']).join(),
  exerciseId: 'plank',
  exerciseName: 'Unterarmstütz',
  trackingType: 'hold_time',
  sets,
});

describe('sessionResult', () => {
  const earlier = session('a', {
    exercises: [
      BENCH([{ id: 'a1', weightKg: 100, reps: 5 }]),
      PLANK([{ id: 'a2', durationSeconds: 60 }]),
    ],
  });
  const current = session('b', {
    startedAt: '2026-11-22T10:00:00.000Z',
    endedAt: '2026-11-22T11:00:00.000Z',
    exercises: [
      BENCH(
        [
          { id: 'b1', weightKg: 102.5, reps: 5, setType: 'normal' },
          { id: 'b2', weightKg: 102.5, reps: 4, setType: 'normal' },
        ],
        [{ reps: 5 }, { reps: 5 }],
      ),
      PLANK([{ id: 'b3', durationSeconds: 45 }]),
    ],
  });

  it('rechnet offline im Gerät: Kennzahlen, Bestleistungen und Vergleich mit dem letzten gleichen Plan', () => {
    const result = sessionResult(current, [earlier, current]);
    expect(result.fromServer).toBe(false);
    expect(result.totals).toEqual({
      durationSeconds: 3600,
      activeSeconds: 135,
      pauseSeconds: 3465,
      setCount: 3,
      volumeKg: 922.5,
      workSeconds: 45,
      distanceMeters: 0,
      planFulfillmentPercent: 50,
    });
    expect(result.records).toEqual([
      expect.objectContaining({
        exerciseName: 'Bankdrücken',
        setId: 'b1',
        kind: 'heaviest_weight',
        reps: 5,
        value: 102.5,
      }),
      expect.objectContaining({
        setId: 'b1',
        kind: 'estimated_max',
        value: 119.6,
        weightKg: 102.5,
      }),
    ]);
    expect(result.comparisons).toEqual([
      {
        exerciseId: 'bench',
        exerciseName: 'Bankdrücken',
        direction: 'up',
        field: 'weightKg',
        delta: 2.5,
      },
      {
        exerciseId: 'plank',
        exerciseName: 'Unterarmstütz',
        direction: 'down',
        field: 'durationSeconds',
        delta: -15,
      },
    ]);
  });

  it('übernimmt nach dem Abgleich die Werte des Servers, auch Zahlen als Text', () => {
    const synced = session('b', {
      ...current,
      durationSeconds: 3600,
      activeSeconds: 100,
      pauseSeconds: 3500,
      setCount: 3,
      volumeKg: '922.5',
      workSeconds: 45,
      distanceMeters: '0.0',
      planFulfillmentPercent: null,
      personalRecordCount: 1,
      personalRecords: [
        {
          exerciseId: 'bench',
          setId: 'b1',
          kind: 'heaviest_weight',
          reps: 5,
          value: '102.5',
          unit: 'kg',
        },
      ],
      rating: 4,
      note: 'Gut',
    });
    const result = sessionResult(synced, [earlier, synced]);
    expect(result.fromServer).toBe(true);
    expect(result.totals.activeSeconds).toBe(100);
    expect(result.totals.volumeKg).toBe(922.5);
    expect(result.totals.planFulfillmentPercent).toBeNull();
    expect(result.records).toEqual([
      expect.objectContaining({ kind: 'heaviest_weight', reps: 5, value: 102.5 }),
    ]);
    expect(result.rating).toBe(4);
    expect(result.note).toBe('Gut');
  });

  it('zeigt ohne frühere Einheit desselben Plans keinen Vergleich und keine Bestleistung', () => {
    const other = session('c', { planId: 'pull', exercises: earlier['exercises'] });
    const result = sessionResult(current, [other, current]);
    expect(result.comparisons).toBeNull();
    expect(result.comparable).toBe(true);
    expect(sessionResult(session('f', { planId: null, planName: null }), []).comparable).toBe(
      false,
    );
    // Bestleistungen gelten über alle Pläne hinweg
    expect(result.records).toHaveLength(2);
    expect(sessionResult(earlier, [earlier]).records).toEqual([]);
  });

  it('meldet gleiche Werte als „gleich“ und bei gleichem Gewicht die Wiederholungen', () => {
    const same = session('d', {
      startedAt: '2026-11-24T10:00:00.000Z',
      endedAt: '2026-11-24T11:00:00.000Z',
      exercises: [
        BENCH([{ id: 'd1', weightKg: 102.5, reps: 6 }]),
        PLANK([{ id: 'd2', durationSeconds: 45 }]),
      ],
    });
    const result = sessionResult(same, [earlier, current, same]);
    expect(result.comparisons?.map((item) => [item.direction, item.field, item.delta])).toEqual([
      ['up', 'reps', 1],
      ['same', undefined, undefined],
    ]);
  });
});

describe('previousSameDay', () => {
  it('nimmt den Programmtag vor dem Plan und die jüngste frühere Einheit', () => {
    const day = (id: string, startedAt: string, programDayId: string) =>
      session(id, { startedAt, programDayId });
    const target = day('x', '2026-11-25T10:00:00.000Z', 'B');
    const all = [
      day('1', '2026-11-18T10:00:00.000Z', 'B'),
      day('2', '2026-11-21T10:00:00.000Z', 'B'),
      day('3', '2026-11-23T10:00:00.000Z', 'A'),
      day('4', '2026-11-27T10:00:00.000Z', 'B'),
      target,
    ];
    expect(previousSameDay(target, all)?.id).toBe('2');
    expect(previousSameDay(session('free', { planId: null }), all)).toBeNull();
  });
});
