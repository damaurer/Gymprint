import type { LocalRecord } from '../../core/offline/local-db';
import type { ProgressResponse } from '../../core/statistics/statistics.service';
import { availableKinds, bestValue, progressLine, trainedExercises } from './progress';

const PROGRESS: ProgressResponse = {
  exerciseId: 'bench',
  from: '2026-09-01',
  to: '2026-11-29',
  trackingTypes: ['reps_weight'],
  points: [
    {
      sessionId: 's1',
      date: '2026-09-07',
      endedAt: '2026-09-07T18:00:00Z',
      trackingType: 'reps_weight',
      values: { heaviest_weight: 55, estimated_max: 66.5 },
      records: ['heaviest_weight', 'estimated_max'],
    },
    {
      sessionId: 's2',
      date: '2026-10-05',
      endedAt: '2026-10-05T18:00:00Z',
      trackingType: 'reps_weight',
      values: { heaviest_weight: 52.5, estimated_max: 63 },
      records: [],
    },
    {
      sessionId: 's3',
      date: '2026-11-23',
      endedAt: '2026-11-23T18:00:00Z',
      trackingType: 'reps_weight',
      values: { heaviest_weight: 62.5, estimated_max: 72.9 },
      records: ['heaviest_weight'],
    },
    {
      sessionId: 's4',
      date: '2026-11-25',
      endedAt: '2026-11-25T18:00:00Z',
      trackingType: 'reps_bodyweight',
      values: { most_reps: 12 },
      records: [],
    },
  ],
  markers: [],
};

describe('progress', () => {
  it('offers the metrics of the tracking type that have values', () => {
    expect(availableKinds(PROGRESS, 'reps_weight')).toEqual(['heaviest_weight', 'estimated_max']);
    expect(availableKinds(PROGRESS, 'reps_bodyweight')).toEqual(['most_reps']);
    expect(availableKinds(PROGRESS, 'endurance')).toEqual([]);
  });

  it('builds one point per workout of the type and highlights new records', () => {
    const line = progressLine(PROGRESS, 'reps_weight', 'heaviest_weight');
    expect(line.values).toEqual([55, 52.5, 62.5]);
    expect(line.highlights).toEqual([0, 2]);
    expect(bestValue(line)).toBe(62.5);
    expect(progressLine(PROGRESS, 'reps_weight', 'estimated_max').highlights).toEqual([0]);
  });

  it('takes the lowest value as best where less is better', () => {
    const line = {
      kind: 'fastest_pace' as const,
      points: [],
      values: [330, 300, 315],
      highlights: [],
    };
    expect(bestValue(line)).toBe(300);
  });

  it('lists trained exercises, most recent first, once each', () => {
    const session = (id: string, startedAt: string, exercises: unknown[]) =>
      ({
        id,
        fieldClock: {},
        startedAt,
        endedAt: startedAt,
        exercises,
      }) as unknown as LocalRecord;
    const exercise = (exerciseId: string, name: string, sets: number) => ({
      id: `${exerciseId}-x`,
      exerciseId,
      exerciseName: name,
      trackingType: 'reps_weight',
      sets: Array.from({ length: sets }, (_, i) => ({
        id: `${exerciseId}-${i}`,
        position: i,
        setType: 'normal',
        weightKg: 50,
        reps: 8,
      })),
    });
    const trained = trainedExercises([
      session('old', '2026-11-01T10:00:00Z', [exercise('squat', 'Kniebeuge', 3)]),
      session('new', '2026-11-20T10:00:00Z', [
        exercise('bench', 'Bankdrücken', 3),
        exercise('row', 'Rudern', 0),
        exercise('squat', 'Kniebeuge', 2),
      ]),
    ]);
    expect(trained.map((e) => e.exerciseId)).toEqual(['bench', 'squat']);
    expect(trained[1]).toMatchObject({ name: 'Kniebeuge', lastAt: '2026-11-20T10:00:00Z' });
  });
});
