import {
  completeMinute,
  completeRound,
  completedRounds,
  endRoundClock,
  finishRoundFormat,
  minuteActive,
  roundPosition,
  setPartialReps,
  startRoundClock,
} from './round-format';
import {
  type WorkoutExercise,
  type WorkoutState,
  activeSet,
  groupById,
  groupTargets,
  isExerciseDone,
  metricsOf,
  readState,
  sessionPatch,
  startTimer,
  undoSet,
} from './workout';
import { groupSummaries, planFulfillment } from './metrics';

const T0 = Date.parse('2026-11-27T08:00:00.000Z');
const at = (ms: number) => new Date(T0 + ms).toISOString();

function member(
  id: string,
  type: 'amrap' | 'emom',
  params: Record<string, number>,
  targets: WorkoutExercise['targets'],
): WorkoutExercise {
  return {
    id,
    exerciseId: `e-${id}`,
    exerciseName: id,
    trackingType: 'reps_weight',
    groupId: 'g',
    groupType: type,
    groupParams: params,
    targets,
    previous: [],
    loggedSets: [],
  };
}

function amrap(): WorkoutState {
  const params = { timeCapSeconds: 720, restAfterSeconds: 60 };
  return {
    exercises: [
      member('a', 'amrap', params, [{ weightKg: 40, reps: 10 }]),
      member('b', 'amrap', params, [{ weightKg: 20, reps: 15 }]),
      {
        id: 'c',
        exerciseId: 'e-c',
        exerciseName: 'c',
        trackingType: 'reps_weight',
        targets: [{ reps: 8 }],
        previous: [],
        loggedSets: [],
      },
    ],
    currentIndex: 0,
  };
}

let ids = 0;
const newId = () => `s${++ids}`;

describe('round formats (#70)', () => {
  beforeEach(() => (ids = 0));

  it('expands plan sets per round or minute (ADR 0035)', () => {
    const sets = [{ reps: 10 }, { reps: 8 }];
    expect(groupTargets(sets, 'superset', { rounds: 3 }, 0, 2)).toEqual([
      { reps: 10 },
      { reps: 8 },
      { reps: 8 },
    ]);
    expect(groupTargets(sets, 'amrap', { timeCapSeconds: 600 }, 0, 2)).toEqual([{ reps: 10 }]);
    // EMOM 5 Minuten mit 2 Übungen: die erste in Minute 1, 3, 5, die zweite in Minute 2, 4
    expect(groupTargets(sets, 'emom', { minutes: 5 }, 0, 2)).toHaveLength(3);
    expect(groupTargets(sets, 'emom', { minutes: 5 }, 1, 2)).toHaveLength(2);
    // Ein Satzpaar links/rechts zählt als ein Satz
    const sided = [
      { reps: 10, side: 'left' as const },
      { reps: 10, side: 'right' as const },
    ];
    expect(groupTargets(sided, 'circuit', { rounds: 2 }, 0, 2)).toHaveLength(4);
  });

  it('runs an AMRAP: rounds, partial round, finish with rest after the group', () => {
    let state = amrap();
    expect(activeSet(state)).toBeNull();
    state = startRoundClock(state, 1, at(0));
    expect(state.roundClock).toEqual({ groupId: 'g', startedAt: at(0) });
    expect(state.currentIndex).toBe(0);

    for (let round = 1; round <= 3; round++) {
      const result = completeRound(state, at(round * 100_000), newId)!;
      expect(result.round).toBe(round);
      expect(result.sets).toHaveLength(2);
      state = result.state;
    }
    const group = groupById(state, 'g')!;
    expect(completedRounds(state, group)).toBe(3);
    expect(state.exercises[0]!.loggedSets[0]).toEqual(
      expect.objectContaining({ weightKg: 40, reps: 10, round: 1, setType: 'normal' }),
    );

    // Rückgängig nimmt die ganze Runde zurück
    const undone = undoSet(state, state.exercises[1]!.loggedSets.at(-1)!.id);
    expect(completedRounds(undone, group)).toBe(2);
    expect(undone.exercises[0]!.loggedSets).toHaveLength(2);

    // Nach dem Ende keine Runde mehr; Wiederholungen der angefangenen Runde
    expect(completeRound(state, at(720_000), newId)).toBeNull();
    expect(roundPosition(state, T0 + 720_000)?.ended).toBe(true);
    state = setPartialReps(state, 'a', 7);
    const reloaded = readState(JSON.parse(JSON.stringify(state)));
    expect(reloaded.roundClock?.partialReps).toEqual({ a: 7 });

    const finished = finishRoundFormat(reloaded, at(730_000), newId)!;
    expect(finished.restSeconds).toBe(60);
    // Die Pause beginnt mit dem Ende des Zeitfensters
    expect(finished.state.rest?.startedAt).toBe(at(720_000));
    expect(finished.state.roundClock).toBeUndefined();
    expect(finished.state.currentIndex).toBe(2);
    expect(isExerciseDone(finished.state.exercises[0]!)).toBe(true);
    expect(finished.state.exercises[0]!.loggedSets.at(-1)).toEqual(
      expect.objectContaining({ reps: 7, round: 4, partial: true, completedAt: at(720_000) }),
    );

    const metrics = metricsOf(finished.state.exercises);
    expect(groupSummaries(metrics)).toEqual([
      { id: 'g', type: 'amrap', rounds: 3, partialReps: 7, seconds: 720 },
    ]);
    // Drei Runden geplant und erfüllt, die freie Übung danach nicht erfasst
    expect(planFulfillment(metrics)).toBe(75);
    const patch = sessionPatch(
      { id: 'w', startedAt: at(0), planId: null, planName: null, state: finished.state },
      at(800_000),
    );
    const exercises = patch['exercises'] as Record<string, unknown>[];
    expect(exercises[0]!['groupParams']).toEqual({ timeCapSeconds: 720, restAfterSeconds: 60 });
    expect((exercises[0]!['sets'] as Record<string, unknown>[]).at(-1)).toEqual(
      expect.objectContaining({ round: 4, partial: true }),
    );
  });

  it('ends an AMRAP early', () => {
    let state = startRoundClock(amrap(), 0, at(0));
    state = completeRound(state, at(60_000), newId)!.state;
    state = endRoundClock(state, at(90_000));
    const position = roundPosition(state, T0 + 95_000)!;
    expect(position.ended).toBe(true);
    expect(position.endsAt).toBe(T0 + 90_000);
    expect(completeRound(state, at(95_000), newId)).toBeNull();
  });

  it('runs an EMOM minute by minute and maps missed minutes to their own targets', () => {
    const params = { minutes: 4 };
    let state: WorkoutState = {
      exercises: [
        member('a', 'emom', params, [{ reps: 5 }, { reps: 3 }]),
        member('b', 'emom', params, [{ reps: 8 }, { reps: 6 }]),
      ],
      currentIndex: 0,
    };
    state = startRoundClock(state, 0, at(0));
    expect(minuteActive(state, T0 + 1000)).toEqual(
      expect.objectContaining({
        exerciseIndex: 0,
        number: 1,
        values: expect.objectContaining({ reps: 5 }),
      }),
    );
    state = completeMinute(state, at(20_000), 'm1')!.state;
    // Minute schon erfasst: der Rest ist Pause
    expect(minuteActive(state, T0 + 30_000)).toBeNull();
    expect(completeMinute(state, at(30_000), 'x')).toBeNull();
    // Minute 2 verpasst; Minute 3 gehört wieder der ersten Übung mit ihrem zweiten Zielsatz
    expect(minuteActive(state, T0 + 125_000)).toEqual(
      expect.objectContaining({
        exerciseIndex: 0,
        number: 3,
        values: expect.objectContaining({ reps: 3 }),
      }),
    );
    state = completeMinute(state, at(130_000), 'm3')!.state;
    expect(state.exercises[0]!.loggedSets.map((set) => set.round)).toEqual([1, 3]);
    const position = roundPosition(state, T0 + 130_000)!;
    expect(position.minute).toBe(3);
    expect(position.minuteRemainingMs).toBe(50_000);

    const finished = finishRoundFormat(state, at(240_000))!;
    expect(finished.restSeconds).toBe(0);
    const metrics = metricsOf(finished.state.exercises);
    expect(groupSummaries(metrics)).toEqual([
      { id: 'g', type: 'emom', rounds: 2, partialReps: 0, seconds: 240 },
    ]);
    expect(planFulfillment(metrics)).toBe(50);
  });

  it('logs a unilateral EMOM minute as a left/right pair against the pair of that minute', () => {
    const params = { minutes: 4 };
    const sided = [
      { reps: 6, side: 'left' as const },
      { reps: 6, side: 'right' as const },
    ];
    const targets = groupTargets(sided.concat(sided), 'emom', params, 0, 2);
    let state: WorkoutState = {
      exercises: [
        member('a', 'emom', params, [
          { ...targets[0]!, reps: 6 },
          { ...targets[1]!, reps: 6 },
          { ...targets[2]!, reps: 4 },
          { ...targets[3]!, reps: 4 },
        ]),
        member('b', 'emom', params, [{ reps: 8 }, { reps: 6 }]),
      ],
      currentIndex: 0,
    };
    state = startRoundClock(state, 0, at(0));
    state = completeMinute(state, at(20_000), newId)!.state;
    // Minute 3 gehört dem zweiten Paar der ersten Übung, nicht der rechten Seite des ersten
    expect(minuteActive(state, T0 + 125_000)).toEqual(
      expect.objectContaining({
        exerciseIndex: 0,
        setIndex: 2,
        values: expect.objectContaining({ reps: 4 }),
      }),
    );
    state = completeMinute(state, at(130_000), newId)!.state;
    expect(state.exercises[0]!.loggedSets.map((set) => [set.round, set.side, set.reps])).toEqual([
      [1, 'left', 6],
      [1, 'right', 6],
      [3, 'left', 4],
      [3, 'right', 4],
    ]);
    const finished = finishRoundFormat(state, at(240_000))!;
    const metrics = metricsOf(finished.state.exercises);
    // Übung a: beide Minuten mit beiden Seiten erfüllt (4 von 4), Übung b: keine Minute (0 von 2)
    expect(planFulfillment(metrics)).toBe(67);
    expect(groupSummaries(metrics)).toEqual([
      { id: 'g', type: 'emom', rounds: 2, partialReps: 0, seconds: 240 },
    ]);
  });

  it('starts no set timer while an AMRAP clock runs', () => {
    const base = amrap();
    const plank: WorkoutExercise = {
      id: 'p',
      exerciseId: 'e-p',
      exerciseName: 'p',
      trackingType: 'hold_time',
      targets: [{ durationSeconds: 30 }],
      previous: [],
      loggedSets: [],
    };
    let state: WorkoutState = { ...base, exercises: [...base.exercises, plank] };
    state = startRoundClock(state, 0, at(0));
    const elsewhere = { ...state, currentIndex: 3 };
    expect(startTimer(elsewhere, 't', at(10_000))).toBe(elsewhere);
    // Nach dem Ende des Zeitfensters (noch nicht gespeichert) geht der Timer wieder
    expect(startTimer(elsewhere, 't', at(721_000)).timer).toEqual(
      expect.objectContaining({ exerciseId: 'p' }),
    );
  });

  it('counts AMRAP groups of sessions before #70 (no time cap, no rounds) set by set', () => {
    const metrics = metricsOf([
      {
        ...member('a', 'amrap', {}, [{ reps: 10 }, { reps: 10 }]),
        loggedSets: [
          { id: 'x1', reps: 10, setType: 'normal', inputMethod: 'tap', completedAt: at(0) },
          { id: 'x2', reps: 10, setType: 'normal', inputMethod: 'tap', completedAt: at(60_000) },
        ],
      },
    ]);
    expect(planFulfillment(metrics)).toBe(100);
    expect(groupSummaries(metrics)).toEqual([]);
  });

  it('ignores a clock of an unknown group when reading a stored state', () => {
    const state = readState({
      exercises: amrap().exercises,
      currentIndex: 0,
      roundClock: { groupId: 'other', startedAt: at(0) },
    });
    expect(state.roundClock).toBeUndefined();
  });
});
