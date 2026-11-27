import type { DeviceStep } from '../gyms/weight-steps';
import type { ActiveWorkout, WorkoutExercise, WorkoutState } from './workout';

/**
 * Gym im Training (#86, FA-GYM-26/27, ADR 0059): welche Übungen im Gym des Trainings nicht ausführbar sind, ob der
 * Hinweis `TrainingHinweis` noch aussteht, „Trotzdem behalten“ und die Gewichtsschritte vom Gerät. Der Plan bleibt
 * unverändert; ersetzt wird über `substituteExercise` (#72).
 */

/** Kennung für `state.gymNotice`: Gym-ID, `none` ohne Gym; `null` bei Trainings von vor #86 (keine Prüfung). */
export function gymKey(workout: Pick<ActiveWorkout, 'gymId' | 'withoutGym'>): string | null {
  if (workout.gymId) return workout.gymId;
  return workout.withoutGym ? 'none' : null;
}

/**
 * Wird die Übung gegen das Gym geprüft? Nur Übungen wie geplant, noch ohne Satz, nicht übersprungen, nicht ersetzt,
 * nicht spontan hinzugefügt (die Person hat sie selbst gewählt) und nicht „trotzdem behalten“.
 */
function checked(exercise: WorkoutExercise, gymId: string): boolean {
  return (
    !exercise.added &&
    !exercise.replacedFrom &&
    !exercise.skipped &&
    exercise.loggedSets.length === 0 &&
    exercise.gymKept !== gymId
  );
}

/**
 * Indizes der Übungen, die im Gym nicht ausführbar sind (FA-GYM-27). Ohne Gym oder ohne Ergebnis (`executable` leer:
 * Daten fehlen, Gym ohne Geräte) wird nichts markiert.
 */
export function unexecutable(
  workout: Pick<ActiveWorkout, 'gymId'>,
  state: WorkoutState,
  executable: ReadonlySet<string> | null,
): number[] {
  const gymId = workout.gymId;
  if (!gymId || !executable) return [];
  const result: number[] = [];
  state.exercises.forEach((exercise, index) => {
    if (checked(exercise, gymId) && !executable.has(exercise.exerciseId)) result.push(index);
  });
  return result;
}

/** Ist die Übung im Gym nicht ausführbar (Kennzeichen „In diesem Gym nicht möglich“)? */
export function isUnexecutable(
  workout: Pick<ActiveWorkout, 'gymId'>,
  exercise: WorkoutExercise,
  executable: ReadonlySet<string> | null,
): boolean {
  return (
    !!workout.gymId &&
    !!executable &&
    checked(exercise, workout.gymId) &&
    !executable.has(exercise.exerciseId)
  );
}

/** Hinweis vor dem ersten Satz: nicht ausführbare Übungen im Gym bzw. „ohne Gym: nicht geprüft“. */
export type GymNotice =
  | { readonly kind: 'missing'; readonly indices: readonly number[] }
  | { readonly kind: 'withoutGym' };

/**
 * Steht der Hinweis noch aus? Ohne Gym einmal je Training (FA-GYM-26), im Gym, solange nicht ausführbare Übungen
 * offen sind und die Person ihn für dieses Gym nicht weggeklickt hat. Trainings von vor #86 bekommen keinen.
 */
export function gymNotice(
  workout: Pick<ActiveWorkout, 'gymId' | 'withoutGym'>,
  state: WorkoutState,
  executable: ReadonlySet<string> | null,
): GymNotice | null {
  const key = gymKey(workout);
  if (key === null || state.gymNotice === key) return null;
  if (key === 'none') return { kind: 'withoutGym' };
  const indices = unexecutable(workout, state, executable);
  return indices.length > 0 ? { kind: 'missing', indices } : null;
}

/** „Verstanden“ bzw. alles geklärt: Der Hinweis zu diesem Gym erscheint nicht wieder. */
export function acknowledgeGymNotice(
  workout: Pick<ActiveWorkout, 'gymId' | 'withoutGym'>,
  state: WorkoutState,
): WorkoutState {
  const key = gymKey(workout);
  return key === null || state.gymNotice === key ? state : { ...state, gymNotice: key };
}

/** „Trotzdem behalten“: Die Übung bleibt, im genannten Gym ohne Markierung. */
export function keepInGym(state: WorkoutState, index: number, gymId: string): WorkoutState {
  const exercise = state.exercises[index];
  if (!exercise || exercise.gymKept === gymId) return state;
  const exercises = state.exercises.slice();
  exercises[index] = { ...exercise, gymKept: gymId };
  return { ...state, exercises };
}

/**
 * Gewichtsschritte vom Gerät je Übung (FA-LOG-02); `steps` liefert für eine Übung das Gerät, `null` ohne. Liefert
 * denselben Stand, wenn sich nichts ändert (dann wird nichts gespeichert).
 */
export function withWeightSteps(
  state: WorkoutState,
  steps: (exercise: WorkoutExercise) => DeviceStep | null,
): WorkoutState {
  let changed = false;
  const exercises = state.exercises.map((exercise) => {
    const step = steps(exercise);
    const current = exercise.weightStep;
    if (
      (step === null && current === undefined) ||
      (step !== null && current?.kg === step.kg && current.device === step.device)
    )
      return exercise;
    changed = true;
    if (step === null) {
      const copy = { ...exercise };
      delete (copy as { weightStep?: unknown }).weightStep;
      return copy;
    }
    return { ...exercise, weightStep: { kg: step.kg, device: step.device } };
  });
  return changed ? { ...state, exercises } : state;
}
