import type { LocalRecord } from './local-db';
import { epochChanged, resendActiveOperations, resendOperations } from './sync-epoch';

const record = (fields: { id: string; [field: string]: unknown }): LocalRecord => ({
  fieldClock: {},
  ...fields,
});

describe('sync-epoch (#125)', () => {
  const now = new Date('2026-12-02T12:00:00Z');
  const key = () => 'key';

  it('erkennt nur einen echten Wechsel der Epoche', () => {
    expect(epochChanged('a', 'b')).toBe(true);
    expect(epochChanged('a', 'a')).toBe(false);
    expect(epochChanged(undefined, 'b')).toBe(false);
    expect(epochChanged('a', undefined)).toBe(false);
  });

  it('sendet nur Einheiten, die in den letzten 24 Stunden endeten', () => {
    const operations = resendOperations(
      [
        record({
          id: 'recent',
          startedAt: '2026-12-02T09:00:00Z',
          endedAt: '2026-12-02T10:00:00Z',
        }),
        record({ id: 'old', startedAt: '2026-11-29T09:00:00Z', endedAt: '2026-11-29T10:00:00Z' }),
        record({ id: 'open', startedAt: '2026-12-02T09:00:00Z' }),
      ],
      now,
      key,
    );
    expect(operations.map((operation) => operation.id)).toEqual(['recent']);
    expect(operations[0]).toMatchObject({ op: 'CREATE', entity: 'workout-session' });
  });

  it('übernimmt nur Felder, die der Server beim Anlegen annimmt', () => {
    const [operation] = resendOperations(
      [
        record({
          id: 's1',
          startedAt: '2026-12-02T09:00:00Z',
          endedAt: '2026-12-02T10:00:00Z',
          note: null,
          volumeKg: 560,
          personalRecords: [],
          exercises: [
            {
              id: 'e1',
              exerciseId: 'x1',
              exerciseName: 'Bankdrücken',
              trackingType: 'reps_weight',
              metrics: { volumeKg: 560 },
              sets: [{ id: 'set1', sessionExerciseId: 'e1', position: 0, weightKg: 70, reps: 8 }],
            },
          ],
        }),
      ],
      now,
      key,
    );
    expect(operation.patch).toEqual({
      startedAt: '2026-12-02T09:00:00Z',
      endedAt: '2026-12-02T10:00:00Z',
      exercises: [
        {
          id: 'e1',
          exerciseId: 'x1',
          exerciseName: 'Bankdrücken',
          trackingType: 'reps_weight',
          sets: [{ id: 'set1', position: 0, weightKg: 70, reps: 8 }],
        },
      ],
    });
  });

  it('sendet nur das laufende Training dieses Geräts erneut', () => {
    const operations = resendActiveOperations(
      [
        record({
          id: 'here',
          startedAt: '2026-12-02T11:00:00Z',
          deviceId: 'd1',
          state: { a: 1 },
          extra: 1,
        }),
        record({ id: 'there', startedAt: '2026-12-02T11:00:00Z', deviceId: 'd2' }),
      ],
      'd1',
      now,
      key,
    );
    expect(operations).toEqual([
      {
        idempotencyKey: 'key',
        entity: 'active-workout',
        id: 'here',
        op: 'CREATE',
        patch: { startedAt: '2026-12-02T11:00:00Z', deviceId: 'd1', state: { a: 1 } },
        clientTs: now.toISOString(),
      },
    ]);
  });
});
