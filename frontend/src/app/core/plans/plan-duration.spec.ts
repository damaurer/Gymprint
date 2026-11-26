import cases from '../../../../../src/test/resources/plan/duration-cases.json';
import type { PlanExercise } from './plan';
import { SECONDS_PER_SET, estimatePlanDuration } from './plan-duration';

interface DurationCase {
  name: string;
  secondsPerSet: number;
  exercises: Pick<PlanExercise, 'sets' | 'groupId' | 'groupType' | 'groupParams'>[];
  expected: number;
}

describe('estimatePlanDuration', () => {
  // Dieselben Fälle prüft PlanDurationTest auf dem Server (FR-04)
  for (const testCase of cases.cases as DurationCase[]) {
    it(`matches the shared case: ${testCase.name}`, () => {
      expect(estimatePlanDuration(testCase.exercises, testCase.secondsPerSet)).toBe(
        testCase.expected,
      );
    });
  }

  it('uses 45 seconds per set by default', () => {
    expect(SECONDS_PER_SET).toBe(45);
    expect(estimatePlanDuration([{ sets: [{ reps: 5, restSeconds: 60 }] }])).toBe(105);
  });
});
