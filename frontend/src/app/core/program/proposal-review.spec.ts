import type { Plan } from '../plans/plan';
import {
  type ProposalChangeRecord,
  acceptedCount,
  daysLeft,
  proposalReview,
  proposedDays,
  toProposalChange,
} from './proposal-review';

const plan: Plan = {
  id: 'plan-a',
  name: 'A',
  tags: [],
  origin: 'ai_program',
  archived: false,
  exercises: [
    { id: 'pe1', exerciseId: 'squat', sets: [{ reps: 5, weightKg: 100 }, { reps: 5 }] as never },
    { id: 'pe2', exerciseId: 'leg-press', sets: [{ reps: 10, weightKg: 150 }] as never },
    { id: 'pe3', exerciseId: 'lunge', sets: [{ reps: 8 }, { reps: 8 }, { reps: 8 }] as never },
    { id: 'pe4', exerciseId: 'calf-raise', sets: [{ reps: 15 }] as never },
  ],
};

const change = (extra: Partial<ProposalChangeRecord>): ProposalChangeRecord => ({
  id: 'c',
  proposalId: 'p',
  position: 0,
  kind: 'exchange',
  dayIndex: 0,
  dayLabel: 'A',
  slotKey: null,
  oldExerciseId: null,
  newExerciseId: null,
  reason: 'variety',
  explanation: '',
  decision: 'open',
  ...extra,
});

const version = {
  days: [
    {
      index: 0,
      programDayId: 'day-a',
      planId: 'plan-a',
      label: 'A',
      weekday: 1,
      exercises: [
        {
          exerciseId: 'squat',
          sets: 3,
          reps: 5,
          targetWeightKg: 102.5,
          previousExerciseId: 'squat',
        },
        { exerciseId: 'hack-squat', sets: 3, reps: 10, previousExerciseId: 'leg-press' },
        { exerciseId: 'calf-raise', sets: 1, reps: 15, previousExerciseId: 'calf-raise' },
      ],
    },
    {
      index: 1,
      programDayId: null,
      label: 'B',
      exercises: [{ exerciseId: 'bench', sets: 3, reps: 8 }, { sets: 2 }],
    },
  ],
};

describe('proposedDays', () => {
  it('reads the days of the proposed version and drops invalid exercises', () => {
    const days = proposedDays(version);
    expect(days).toHaveLength(2);
    expect(days[0].exercises[1]).toMatchObject({ exerciseId: 'hack-squat', reps: 10 });
    expect(days[1]).toMatchObject({ programDayId: null, planId: null, weekday: null });
    expect(days[1].exercises).toHaveLength(1);
    expect(proposedDays(null)).toEqual([]);
    expect(proposedDays({ days: 'x' })).toEqual([]);
  });
});

describe('toProposalChange', () => {
  it('maps mirror records and rejects unknown kinds', () => {
    expect(
      toProposalChange({ id: 'x', proposalId: 'p', kind: 'remove', decision: 'rejected' } as never),
    ).toMatchObject({ kind: 'remove', decision: 'rejected', dayIndex: null, position: 0 });
    expect(toProposalChange({ id: 'x', proposalId: 'p', kind: 'other' } as never)).toBeNull();
    expect(toProposalChange(undefined)).toBeNull();
  });
});

describe('proposalReview', () => {
  const changes = [
    change({ id: 'c3', position: 2, kind: 'remove', oldExerciseId: 'lunge' }),
    change({
      id: 'c1',
      position: 0,
      kind: 'intensity',
      oldExerciseId: 'squat',
      newExerciseId: 'squat',
    }),
    change({ id: 'c2', position: 1, oldExerciseId: 'leg-press', newExerciseId: 'hack-squat' }),
    change({ id: 'c4', position: 3, kind: 'day', dayIndex: 1, reason: 'new_program' }),
  ];
  const review = proposalReview(proposedDays(version), changes, (id) =>
    id === plan.id ? plan : undefined,
  );

  it('pairs each change with the current and the proposed load in order', () => {
    const [day] = review.days;
    expect(day.changes.map((item) => item.change.id)).toEqual(['c1', 'c2', 'c3']);
    expect(day.changes[0]).toMatchObject({
      before: { exerciseId: 'squat', sets: 2, reps: 5, weightKg: 100 },
      after: { exerciseId: 'squat', sets: 3, weightKg: 102.5 },
      direction: 'up',
    });
    expect(day.changes[1]).toMatchObject({
      before: { exerciseId: 'leg-press' },
      after: { exerciseId: 'hack-squat' },
      direction: null,
    });
    expect(day.changes[2]).toMatchObject({ before: { exerciseId: 'lunge' }, after: null });
    expect(day.unchanged.map((load) => load.exerciseId)).toEqual(['calf-raise']);
  });

  it('shows new days without choices and counts the rest', () => {
    expect(review.days[1]).toMatchObject({ isNew: true, dayChange: { id: 'c4' }, changes: [] });
    expect(review.days[1].unchanged).toHaveLength(1);
    expect(review.counts).toEqual({ replaced: 1, adjusted: 1, removed: 1, unchanged: 1 });
    expect(review.choices.map((c) => c.id)).toEqual(['c1', 'c2', 'c3']);
  });

  it('still lists a change when the current plan is missing', () => {
    const without = proposalReview(proposedDays(version), changes, () => undefined);
    expect(without.days[0].changes[1].before).toEqual({
      exerciseId: 'leg-press',
      sets: 0,
      reps: null,
      weightKg: null,
    });
  });

  it('counts the accepted changes of a selection', () => {
    expect(acceptedCount(review.choices, new Set())).toBe(3);
    expect(acceptedCount(review.choices, new Set(['c2']))).toBe(2);
  });
});

describe('daysLeft', () => {
  const now = Date.parse('2026-11-24T12:00:00Z');
  it('rounds up and never goes below zero', () => {
    expect(daysLeft('2026-12-08T11:00:00Z', now)).toBe(14);
    expect(daysLeft('2026-11-24T18:00:00Z', now)).toBe(1);
    expect(daysLeft('2026-11-20T00:00:00Z', now)).toBe(0);
    expect(daysLeft(null, now)).toBeNull();
    expect(daysLeft('x', now)).toBeNull();
  });
});
