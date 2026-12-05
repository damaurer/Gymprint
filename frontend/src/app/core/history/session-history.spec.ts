import { TestBed } from '@angular/core/testing';

import type { LocalRecord } from '../offline/local-db';
import { LocalStore } from '../offline/local-store.service';
import {
  LOGGED_SET_ENTITY,
  SessionHistory,
  historyDetail,
  historyEntries,
  historyExercises,
  historyMonths,
  setPatch,
} from './session-history';

function session(id: string, startedAt: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    fieldClock: {},
    planName: 'Push',
    startedAt,
    endedAt: new Date(Date.parse(startedAt) + 45 * 60_000).toISOString(),
    exercises: [
      {
        id: `${id}-e1`,
        exerciseId: 'bench',
        exerciseName: 'Bankdrücken',
        trackingType: 'reps_weight',
        sets: [
          { id: `${id}-s2`, position: 1, weightKg: '80.0', reps: 6, setType: 'normal' },
          { id: `${id}-s1`, position: 0, weightKg: 75, reps: 8, setType: 'warmup' },
        ],
      },
      {
        id: `${id}-e2`,
        exerciseId: 'plank',
        exerciseName: 'Unterarmstütz',
        trackingType: 'hold_time',
        status: 'skipped',
        skipReason: 'pain',
        sets: [],
      },
    ],
    ...overrides,
  } as LocalRecord;
}

const SERVER = {
  durationSeconds: 3000,
  activeSeconds: 2000,
  pauseSeconds: 1000,
  setCount: 9,
  volumeKg: 9820,
  workSeconds: 0,
  distanceMeters: 0,
  planFulfillmentPercent: 80,
  personalRecords: [],
};

describe('historyEntries', () => {
  it('lists the newest first with the server figures', () => {
    const entries = historyEntries([
      session('a', '2026-10-31T10:00:00.000Z'),
      session('b', '2026-11-11T17:00:00.000Z', SERVER),
    ]);

    expect(entries.map((entry) => entry.id)).toEqual(['b', 'a']);
    expect(entries[0]!.totals).toMatchObject({ volumeKg: 9820, setCount: 9 });
    // Ohne Serverwerte rechnet das Gerät: Volumen 80 × 6 (ohne Aufwärmen)
    expect(entries[1]!.totals).toMatchObject({ volumeKg: 480, setCount: 2 });
    expect(entries[1]!.preview.map((exercise) => exercise.exerciseName)).toEqual(['Bankdrücken']);
  });

  it('computes on the device while a corrected end waits for the server', () => {
    const [entry] = historyEntries([
      session('b', '2026-11-11T17:00:00.000Z', {
        ...SERVER,
        fieldClock: { endedAt: '2026-11-12T08:00:00.000Z' },
      }),
    ]);

    expect(entry!.totals.durationSeconds).toBe(45 * 60);
    expect(entry!.totals.volumeKg).toBe(480);
  });

  it('groups by month', () => {
    const months = historyMonths(
      historyEntries([
        session('a', '2026-10-29T10:00:00.000Z'),
        session('b', '2026-11-04T10:00:00.000Z'),
        session('c', '2026-11-11T10:00:00.000Z'),
      ]),
    );

    expect(months.map((month) => [month.key, month.entries.map((entry) => entry.id)])).toEqual([
      ['2026-11', ['c', 'b']],
      ['2026-10', ['a']],
    ]);
  });
});

describe('historyExercises', () => {
  it('keeps every set in order with its type and the exercise status', () => {
    const [bench, plank] = historyExercises(session('a', '2026-11-11T10:00:00.000Z'));

    expect(bench!.sets).toEqual([
      { id: 'a-s1', values: { weightKg: 75, reps: 8 }, setType: 'warmup' },
      { id: 'a-s2', values: { weightKg: 80, reps: 6 }, setType: 'normal' },
    ]);
    expect(bench!.bestSet).toMatchObject({ id: 'a-s2' });
    expect(bench!.summary.volumeKg).toBe(480);
    expect(plank).toMatchObject({ status: 'skipped', skipReason: 'pain', sets: [] });
  });

  it('builds the detail with gym and corrected end', () => {
    const record = session('a', '2026-11-11T10:00:00.000Z', {
      gymId: 'g1',
      endCorrected: true,
    });

    const detail = historyDetail(record, [record]);

    expect(detail).toMatchObject({ gymId: 'g1', endCorrected: true });
    expect(detail.result.fromServer).toBe(false);
    expect(detail.exercises).toHaveLength(2);
  });
});

describe('setPatch', () => {
  const before = {
    id: 'x',
    values: { weightKg: 80, reps: 6 },
    setType: 'normal' as const,
    note: 'leicht',
  };

  it('sends only what changed, removed marks as null', () => {
    expect(
      setPatch('reps_weight', before, { weightKg: 80, reps: 5 }, { setType: 'normal' }),
    ).toEqual({
      reps: 5,
      note: null,
    });
  });

  it('sends nothing when nothing changed', () => {
    expect(
      setPatch(
        'reps_weight',
        before,
        { weightKg: 80, reps: 6 },
        { setType: 'normal', note: 'leicht' },
      ),
    ).toEqual({});
  });

  it('only sends fields of the tracking type', () => {
    expect(
      setPatch('hold_time', null, { durationSeconds: 90, reps: 10 }, { setType: 'normal' }),
    ).toEqual({ setType: 'normal', durationSeconds: 90 });
  });

  it('adds the intensity unit to a new intensity, the server rejects one without', () => {
    const plain = { id: 'y', values: { durationSeconds: 1200 }, setType: 'normal' as const };
    const mark = { setType: 'normal' as const };
    expect(
      setPatch('endurance', plain, { durationSeconds: 1200, intensityValue: 7 }, mark),
    ).toEqual({ intensityValue: 7, intensityUnit: 'level' });
    expect(
      setPatch('endurance', null, { durationSeconds: 600, intensityValue: 8 }, mark, 'kmh'),
    ).toMatchObject({ intensityValue: 8, intensityUnit: 'kmh' });
    // Bestehende Einheit bleibt, es geht nur der Wert
    expect(
      setPatch(
        'endurance',
        { ...plain, values: { durationSeconds: 1200, intensityValue: 7 }, intensityUnit: 'kmh' },
        { durationSeconds: 1200, intensityValue: 9 },
        mark,
      ),
    ).toEqual({ intensityValue: 9 });
  });
});

describe('SessionHistory', () => {
  function setup() {
    const write = vi.fn().mockResolvedValue(null);
    TestBed.configureTestingModule({ providers: [{ provide: LocalStore, useValue: { write } }] });
    return { history: TestBed.inject(SessionHistory), write };
  }

  afterEach(() => TestBed.resetTestingModule());

  it('corrects, adds and deletes sets as logged-set operations of the session', async () => {
    const { history, write } = setup();
    const set = { id: 'x1', values: { weightKg: 80, reps: 6 }, setType: 'normal' as const };

    await history.correctSet(
      's1',
      'reps_weight',
      set,
      { weightKg: 82.5, reps: 6 },
      { setType: 'normal' },
    );
    await history.correctSet(
      's1',
      'reps_weight',
      set,
      { weightKg: 80, reps: 6 },
      { setType: 'normal' },
    );
    await history.addSet(
      's1',
      { id: 'e1', trackingType: 'reps_weight' },
      { weightKg: 60, reps: 5 },
      {},
    );
    await history.deleteSet('s1', 'x1');

    expect(write).toHaveBeenCalledTimes(3);
    expect(write.mock.calls[0]![0]).toEqual({
      entity: LOGGED_SET_ENTITY,
      id: 'x1',
      op: 'UPDATE',
      patch: { weightKg: 82.5 },
      parentId: 's1',
    });
    expect(write.mock.calls[1]![0]).toMatchObject({
      entity: LOGGED_SET_ENTITY,
      op: 'CREATE',
      patch: {
        sessionExerciseId: 'e1',
        setType: 'normal',
        weightKg: 60,
        reps: 5,
        inputMethod: 'tap',
      },
      parentId: 's1',
    });
    expect(write.mock.calls[2]![0]).toEqual({
      entity: LOGGED_SET_ENTITY,
      id: 'x1',
      op: 'DELETE',
      parentId: 's1',
    });
  });

  it('corrects the end and deletes the session', async () => {
    const { history, write } = setup();

    await history.correctEnd('s1', '2026-11-11T10:00:00.000Z', '2026-11-11T10:50:00.000Z');
    await expect(
      history.correctEnd('s1', '2026-11-11T10:00:00.000Z', '2026-11-11T09:00:00.000Z'),
    ).rejects.toBeInstanceOf(RangeError);
    await history.remove('s1');

    expect(write.mock.calls.map((call) => call[0])).toEqual([
      {
        entity: 'workout-session',
        id: 's1',
        op: 'UPDATE',
        patch: { endedAt: '2026-11-11T10:50:00.000Z', endCorrected: true },
      },
      { entity: 'workout-session', id: 's1', op: 'DELETE' },
    ]);
  });
});
