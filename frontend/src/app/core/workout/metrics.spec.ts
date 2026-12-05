import fixtures from '../../../../../docs/formate/kennzahlen-fixtures.json';
import {
  type ExerciseSummary,
  type GroupSummary,
  type MetricsExercise,
  type MetricsTotals,
  type PersonalRecord,
  bestSet,
  bests,
  estimatedMax,
  exerciseSummary,
  groupSummaries,
  pace,
  personalRecords,
  totals,
} from './metrics';

interface SessionCase {
  name: string;
  startedAt: string;
  endedAt: string;
  exercises: MetricsExercise[];
  previous: MetricsExercise[];
  expected: {
    totals: MetricsTotals;
    bestSets: (string | null)[];
    summaries?: ExerciseSummary[];
    groups?: GroupSummary[];
    records: PersonalRecord[];
  };
}

describe('workout metrics', () => {
  // Dieselben Fälle prüft WorkoutMetricsTest auf dem Server (#67, #68, #70)
  for (const testCase of fixtures.sessions as unknown as SessionCase[]) {
    it(`matches the shared case: ${testCase.name}`, () => {
      expect(totals(testCase.startedAt, testCase.endedAt, testCase.exercises)).toEqual(
        testCase.expected.totals,
      );
      expect(
        testCase.exercises.map(
          (exercise) => bestSet(exercise.sets, exercise.trackingType)?.id ?? null,
        ),
      ).toEqual(testCase.expected.bestSets);
      if (testCase.expected.summaries)
        expect(
          testCase.exercises.map((exercise) =>
            exerciseSummary(exercise.trackingType, exercise.sets),
          ),
        ).toEqual(testCase.expected.summaries);
      if (testCase.expected.groups)
        expect(groupSummaries(testCase.exercises)).toEqual(testCase.expected.groups);
      expect(personalRecords(testCase.exercises, bests(testCase.previous))).toEqual(
        testCase.expected.records,
      );
    });
  }

  for (const testCase of fixtures.estimatedMax) {
    it(`estimates the maximum for ${testCase.weightKg} kg × ${testCase.reps}`, () => {
      expect(estimatedMax(testCase.weightKg, testCase.reps)).toBe(testCase.expected);
    });
  }

  for (const testCase of fixtures.pace) {
    it(`computes the pace for ${testCase.durationSeconds} s over ${testCase.distanceMeters} m`, () => {
      expect(pace(testCase.durationSeconds, testCase.distanceMeters)).toBe(testCase.expected);
    });
  }
});
