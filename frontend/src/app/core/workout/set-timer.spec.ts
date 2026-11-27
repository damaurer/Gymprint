import {
  type SetTimer,
  intervalPosition,
  intervalTotalMs,
  timerDueAt,
  timerElapsed,
} from './set-timer';
import {
  type WorkoutExercise,
  type WorkoutState,
  completeSet,
  measuredValues,
  pauseTimer,
  readState,
  resumeTimer,
  sessionPatch,
  startTimer,
  stopTimer,
  undoSet,
} from './workout';

const AT = '2026-11-27T10:00:00.000Z';
const T0 = Date.parse(AT);
const iso = (ms: number) => new Date(T0 + ms).toISOString();

function state(
  overrides: Partial<WorkoutExercise>,
  extra: Partial<WorkoutState> = {},
): WorkoutState {
  return {
    exercises: [
      {
        id: 'x1',
        exerciseId: 'e1',
        exerciseName: 'Zeitübung',
        trackingType: 'hold_time',
        targets: [{ durationSeconds: 45 }, { durationSeconds: 45 }],
        previous: [],
        loggedSets: [],
        ...overrides,
      },
    ],
    currentIndex: 0,
    ...extra,
  };
}

describe('set timer (#69)', () => {
  const plan = { workSeconds: 40, restSeconds: 20, rounds: 10 };

  it('berechnet Phase, Runde und Restzeit eines Intervalls aus der Laufzeit', () => {
    expect(intervalTotalMs(plan)).toBe(580_000);
    expect(intervalPosition(plan, 0)).toEqual(
      expect.objectContaining({ phase: 'work', round: 1, phaseIndex: 0, phaseRemainingMs: 40_000 }),
    );
    expect(intervalPosition(plan, 39_999).phase).toBe('work');
    expect(intervalPosition(plan, 40_000)).toEqual(
      expect.objectContaining({ phase: 'rest', round: 1, phaseIndex: 1, completedRounds: 1 }),
    );
    expect(intervalPosition(plan, 130_000)).toEqual(
      expect.objectContaining({
        phase: 'work',
        round: 3,
        completedRounds: 2,
        phaseRemainingMs: 30_000,
      }),
    );
    // Nach der letzten Arbeitsphase keine Pause mehr
    expect(intervalPosition(plan, 579_000)).toEqual(
      expect.objectContaining({ phase: 'work', round: 10, totalRemainingMs: 1_000 }),
    );
    expect(intervalPosition(plan, 580_000)).toEqual(
      expect.objectContaining({ phase: 'done', completedRounds: 10, totalRemainingMs: 0 }),
    );
  });

  it('rechnet Unterbrechungen aus der Laufzeit heraus und endet zum berechneten Zeitpunkt', () => {
    const timer: SetTimer = {
      exerciseId: 'x1',
      setId: 's1',
      startedAt: AT,
      pausedMs: 30_000,
      interval: plan,
    };
    expect(timerElapsed(timer, T0 + 100_000)).toBe(70_000);
    expect(timerDueAt(timer)).toBe(T0 + 610_000);
    const paused = { ...timer, pausedAt: iso(100_000) };
    expect(timerElapsed(paused, T0 + 500_000)).toBe(70_000);
    expect(timerDueAt(paused)).toBeNull();
    expect(
      timerDueAt({ exerciseId: 'x1', setId: 's', startedAt: AT, mode: 'stopwatch' }),
    ).toBeNull();
  });

  it('hält rückwärts höchstens die Zielzeit und startet danach die Pause', () => {
    const started = startTimer(state({}), 's1', AT);
    expect(started.timer).toEqual(
      expect.objectContaining({ mode: 'countdown', targetSeconds: 45, setId: 's1' }),
    );
    const result = stopTimer(started, iso(90_000))!;
    expect(result.set).toEqual(
      expect.objectContaining({
        id: 's1',
        durationSeconds: 45,
        startedAt: AT,
        completedAt: iso(45_000),
      }),
    );
    expect(result.state.timer).toBeUndefined();
    expect(result.state.rest?.startedAt).toBe(iso(45_000));
  });

  it('beendet eine laufende Pause mit dem Start und verwirft einen Timer ohne erreichte Zeit', () => {
    const resting = state({}, { rest: { startedAt: AT, endsAt: iso(60_000), seconds: 60 } });
    const started = startTimer(resting, 's1', iso(10_000));
    expect(started.rest).toBeUndefined();
    expect(stopTimer(started, iso(10_500))).toBeNull();
  });

  it('zählt beim Intervall nur Runden mit vollständiger Arbeitsphase, auch nach Pause und Weiter', () => {
    let current = startTimer(
      state({
        trackingType: 'interval',
        targets: [{ durationSeconds: 40, restSeconds: 20, rounds: 10 }],
      }),
      's1',
      AT,
    );
    current = pauseTimer(current, iso(50_000));
    current = resumeTimer(current, iso(80_000));
    expect(current.timer?.pausedMs).toBe(30_000);
    expect(measuredValues(current.timer!, 'interval', T0 + 160_000)).toEqual({
      durationSeconds: 40,
      rounds: 2,
    });
  });

  it('übernimmt Ausdauerwerte und schickt Start, Steigung, Kalorien und Puls an den Server', () => {
    let current = state({ trackingType: 'endurance', targets: [{ durationSeconds: 1200 }] });
    current = startTimer(current, 's1', AT);
    current = {
      ...current,
      exercises: [
        {
          ...current.exercises[0]!,
          draft: { distanceMeters: 3100, inclinePercent: 2.5, calories: 310, heartRate: 151 },
        },
      ],
    };
    const result = stopTimer(current, iso(1_250_400))!;
    expect(result.set).toEqual(
      expect.objectContaining({
        durationSeconds: 1250,
        distanceMeters: 3100,
        inclinePercent: 2.5,
        calories: 310,
        heartRate: 151,
      }),
    );
    // Ausdauer kennt keine Satzpause
    expect(result.restSeconds).toBe(0);
    const patch = sessionPatch(
      { id: 'w', startedAt: AT, planId: null, planName: null, state: result.state },
      iso(1_300_000),
    ) as { exercises: { sets: Record<string, unknown>[] }[] };
    expect(patch.exercises[0]!.sets[0]).toEqual(
      expect.objectContaining({
        startedAt: AT,
        inclinePercent: 2.5,
        calories: 310,
        heartRate: 151,
      }),
    );
  });

  it('übersteht Neuladen und andere Geräte und verliert den Timer beim Rückgängig des Satzes davor', () => {
    const first = completeSet(state({}), 'a', AT)!;
    const started = startTimer(first.state, 's2', iso(60_000));
    expect(readState(JSON.parse(JSON.stringify(started))).timer).toEqual(started.timer);
    expect(
      readState({ ...started, timer: { ...started.timer, exerciseId: 'fremd' } }).timer,
    ).toBeUndefined();
    expect(undoSet(started, 'a').timer).toBeUndefined();
  });
});
