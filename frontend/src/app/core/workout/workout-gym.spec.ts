import type { WorkoutExercise, WorkoutState } from './workout';
import {
  acknowledgeGymNotice,
  gymKey,
  gymNotice,
  isUnexecutable,
  keepInGym,
  unexecutable,
  withWeightSteps,
} from './workout-gym';

function exercise(id: string, overrides: Partial<WorkoutExercise> = {}): WorkoutExercise {
  return {
    id,
    exerciseId: `e-${id}`,
    exerciseName: id,
    trackingType: 'reps_weight',
    targets: [{ weightKg: 60, reps: 10 }],
    previous: [],
    loggedSets: [],
    ...overrides,
  } as WorkoutExercise;
}

const STATE: WorkoutState = {
  exercises: [
    exercise('a'),
    exercise('b'),
    exercise('done', { loggedSets: [{ id: 's1' } as WorkoutExercise['loggedSets'][number]] }),
    exercise('added', { added: true }),
    exercise('skipped', {
      skipped: {
        reason: 'busy',
        at: '2026-11-27T08:00:00Z',
      } as unknown as WorkoutExercise['skipped'],
    }),
    exercise('kept', { gymKept: 'g1' }),
  ],
  currentIndex: 0,
};
const IN_GYM = { gymId: 'g1' };
const EXECUTABLE = new Set(['e-a']);

describe('Gym im Training (#86, FA-GYM-26/27)', () => {
  it('kennt das Gym des Trainings, „ohne Gym“ und alte Trainings', () => {
    expect(gymKey({ gymId: 'g1' })).toBe('g1');
    expect(gymKey({ withoutGym: true })).toBe('none');
    expect(gymKey({})).toBeNull();
  });

  it('prüft nur Übungen wie geplant ohne Satz und nicht „trotzdem behalten“', () => {
    expect(unexecutable(IN_GYM, STATE, EXECUTABLE)).toEqual([1]);
    // In einem anderen Gym gilt „trotzdem behalten“ nicht
    expect(unexecutable({ gymId: 'g2' }, STATE, EXECUTABLE)).toEqual([1, 5]);
    expect(isUnexecutable(IN_GYM, STATE.exercises[1]!, EXECUTABLE)).toBe(true);
    expect(isUnexecutable(IN_GYM, STATE.exercises[0]!, EXECUTABLE)).toBe(false);
  });

  it('markiert ohne Gym oder ohne Ergebnis nichts', () => {
    expect(unexecutable({ gymId: undefined }, STATE, EXECUTABLE)).toEqual([]);
    expect(unexecutable(IN_GYM, STATE, null)).toEqual([]);
    expect(isUnexecutable(IN_GYM, STATE.exercises[1]!, null)).toBe(false);
  });

  it('zeigt den Hinweis, bis er für dieses Gym weggeklickt ist; ohne Gym einmal je Training', () => {
    expect(gymNotice(IN_GYM, STATE, EXECUTABLE)).toEqual({ kind: 'missing', indices: [1] });
    const acknowledged = acknowledgeGymNotice(IN_GYM, STATE);
    expect(acknowledged.gymNotice).toBe('g1');
    expect(gymNotice(IN_GYM, acknowledged, EXECUTABLE)).toBeNull();
    // Gymwechsel prüft erneut
    expect(gymNotice({ gymId: 'g2' }, acknowledged, EXECUTABLE)?.kind).toBe('missing');

    expect(gymNotice({ withoutGym: true }, STATE, null)).toEqual({ kind: 'withoutGym' });
    const none = acknowledgeGymNotice({ withoutGym: true }, STATE);
    expect(gymNotice({ withoutGym: true }, none, null)).toBeNull();

    expect(gymNotice({}, STATE, EXECUTABLE)).toBeNull();
    expect(acknowledgeGymNotice({}, STATE)).toBe(STATE);
    expect(gymNotice(IN_GYM, STATE, new Set(['e-a', 'e-b']))).toBeNull();
  });

  it('„Trotzdem behalten“ gilt je Gym und ändert sonst nichts', () => {
    const kept = keepInGym(STATE, 1, 'g1');
    expect(kept.exercises[1]!.gymKept).toBe('g1');
    expect(kept.exercises).toHaveLength(STATE.exercises.length);
    expect(unexecutable(IN_GYM, kept, EXECUTABLE)).toEqual([]);
    expect(keepInGym(kept, 1, 'g1')).toBe(kept);
    expect(keepInGym(STATE, 99, 'g1')).toBe(STATE);
  });

  it('setzt Gewichtsschritte vom Gerät und nimmt sie ohne Gerät wieder weg', () => {
    const withSteps = withWeightSteps(STATE, (item) =>
      item.id === 'a' ? { kg: 2.5, device: 'Kabelturm', equipmentId: 'eq' } : null,
    );
    expect(withSteps.exercises[0]!.weightStep).toEqual({ kg: 2.5, device: 'Kabelturm' });
    expect(withSteps.exercises[1]!.weightStep).toBeUndefined();
    // Unverändert: derselbe Stand (nichts zu speichern)
    expect(
      withWeightSteps(withSteps, (item) =>
        item.id === 'a' ? { kg: 2.5, device: 'Kabelturm', equipmentId: 'eq' } : null,
      ),
    ).toBe(withSteps);
    const without = withWeightSteps(withSteps, () => null);
    expect('weightStep' in without.exercises[0]!).toBe(false);
  });
});
