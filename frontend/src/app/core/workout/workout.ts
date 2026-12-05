import { normalizeKg } from '../format/weight';
import type { LocalRecord } from '../offline/local-db';
import type { IntensityUnit, PlanGroupType, SetSide, SetTemplate } from '../plans/plan';
import {
  TRACKING_SPECS,
  defaultValue,
  type SetField,
  type TrackingType,
} from '../plans/set-fields';

/** Namen im Sync-Protokoll und der lokalen Tabellen (`ActiveWorkoutSyncHandler`, `WorkoutSessionSyncHandler`). */
export const ACTIVE_WORKOUT_ENTITY = 'active-workout';
export const WORKOUT_SESSION_ENTITY = 'workout-session';

export type SetType = 'normal' | 'warmup' | 'drop' | 'failure';
export type InputMethod = 'tap' | 'voice' | 'notification';

/** Werte eines Satzes, die erfasst werden (Felder wie `LoggedSet` auf dem Server); Gewicht in kg. */
export interface SetValues {
  readonly weightKg?: number;
  readonly reps?: number;
  readonly durationSeconds?: number;
  readonly distanceMeters?: number;
  readonly rounds?: number;
  readonly intensityValue?: number;
}

/** Felder aus `SetValues`, die die Erfassung im Training ändert. */
export type ValueField = keyof SetValues;

/** Ein erfasster Satz im Stand des aktiven Trainings. */
export interface LoggedSet extends SetValues {
  readonly id: string;
  readonly intensityUnit?: IntensityUnit;
  readonly side?: SetSide;
  readonly setType: SetType;
  readonly inputMethod: InputMethod;
  /** ISO 8601. */
  readonly completedAt: string;
}

/** Eine Übung des aktiven Trainings mit Zielsätzen aus dem Plan und den erfassten Sätzen. */
export interface WorkoutExercise {
  /** ID der Übung in der Einheit (`SessionExercise`), vom Gerät vergeben. */
  readonly id: string;
  readonly exerciseId: string;
  /** Momentaufnahme des Namens in der Sprache beim Start (für Historie und andere Geräte). */
  readonly exerciseName: string;
  readonly trackingType: TrackingType;
  /** Equipment-Klasse der Übung für die Gewichtsschritte (docs/02 §4.3a), bis Gym-Geräte kommen (#86). */
  readonly equipment?: string;
  readonly params?: Readonly<Record<string, number | string | boolean>>;
  readonly groupId?: string;
  readonly groupType?: PlanGroupType;
  readonly planExerciseId?: string;
  readonly targets: readonly SetTemplate[];
  /** Zuletzt erreichte Werte je Satz aus der lokalen Historie, beim Start festgehalten (FR-26). */
  readonly previous: readonly SetValues[];
  readonly loggedSets: readonly LoggedSet[];
  /** Im Training geänderte Werte früherer Sätze; gelten für die folgenden Sätze dieser Übung (FR-26). */
  readonly carry?: SetValues;
  /** Für den aktiven Satz geänderte Werte, bis er abgeschlossen ist. */
  readonly draft?: SetValues;
}

/** Stand des aktiven Trainings, wie er in `active-workout.state` gespeichert und übertragen wird. */
export interface WorkoutState {
  readonly exercises: readonly WorkoutExercise[];
  /** Index der aktuellen (aufgeklappten) Übung. */
  readonly currentIndex: number;
}

/**
 * Zustände des Ablaufs: `ready` vor dem ersten Satz, `set` mit aktivem Satz, `finished` wenn alle geplanten Sätze
 * erfasst sind. „Übung fertig“ ist der Übergang, der zur nächsten Übung wechselt; die Pause kommt mit #66.
 */
export type WorkoutPhase = 'ready' | 'set' | 'finished';

/** Aktives Training wie in der lokalen Tabelle. */
export interface ActiveWorkout {
  readonly id: string;
  readonly startedAt: string;
  readonly planId: string | null;
  readonly planName: string | null;
  readonly state: WorkoutState;
}

export function toActiveWorkout(record: LocalRecord): ActiveWorkout {
  return {
    id: record.id,
    startedAt: String(record['startedAt'] ?? ''),
    planId: (record['planId'] as string | null | undefined) ?? null,
    planName: (record['planName'] as string | null | undefined) ?? null,
    state: readState(record['state']),
  };
}

/** Liest einen Stand, auch von älteren oder fremden Geräten; Unbekanntes wird leer. */
export function readState(value: unknown): WorkoutState {
  const state = (value ?? {}) as Partial<WorkoutState>;
  const exercises = Array.isArray(state.exercises)
    ? state.exercises.map((exercise) => ({
        ...exercise,
        targets: exercise.targets ?? [],
        previous: exercise.previous ?? [],
        loggedSets: exercise.loggedSets ?? [],
      }))
    : [];
  const index = typeof state.currentIndex === 'number' ? state.currentIndex : 0;
  return {
    exercises,
    currentIndex: Math.min(Math.max(index, 0), Math.max(exercises.length - 1, 0)),
  };
}

/** Felder, die der aktive Satz je Erfassungsart zeigt (ohne Pause); Gewicht zuerst wie im Artboard „Training“. */
export function valueFields(type: TrackingType): ValueField[] {
  const fields = TRACKING_SPECS[type].fields.filter(
    (field): field is ValueField & SetField => field !== 'restSeconds',
  );
  return [...fields].sort((a, b) => (a === 'weightKg' ? -1 : b === 'weightKg' ? 1 : 0));
}

/** Eingaben für die Vorbelegung eines Satzes, je Quelle (FR-26). */
export interface PrefillSources {
  /** Für diesen Satz im Training geändert. */
  readonly draft?: SetValues;
  /** In früheren Sätzen dieser Übung im Training geändert. */
  readonly carry?: SetValues;
  /** Zielwert des Plans (Progression aus dem Programm ab #106). */
  readonly target?: SetTemplate;
  /** Zuletzt erreichter Wert aus der lokalen Historie. */
  readonly previous?: SetValues;
}

/**
 * Vorbelegung eines Satzes nach FR-26, je Feld: im Training geänderter Wert, Zielwert des Plans, zuletzt erreichter
 * Wert, Standardwert der Erfassungsart. Felder, die die Art nicht kennt, fehlen; optionale Felder (Zusatzgewicht)
 * bleiben ohne Quelle leer.
 */
export function prefill(type: TrackingType, sources: PrefillSources): SetValues {
  const spec = TRACKING_SPECS[type];
  const result: Record<string, number> = {};
  for (const field of valueFields(type)) {
    const value =
      sources.draft?.[field] ??
      sources.carry?.[field] ??
      sources.target?.[field] ??
      sources.previous?.[field] ??
      (spec.required.includes(field) || field === 'weightKg' ? defaultFor(type, field) : undefined);
    if (value !== undefined) result[field] = field === 'weightKg' ? normalizeKg(value) : value;
  }
  return result;
}

/** Standardwert; das Gewicht nur dort, wo es Last ist (bei Körpergewicht bleibt Zusatzgewicht leer). */
function defaultFor(type: TrackingType, field: ValueField): number | undefined {
  if (field === 'weightKg' && TRACKING_SPECS[type].weightRole !== 'load') return undefined;
  return defaultValue(type, field);
}

/** Der Satz, der als Nächstes erfasst wird, mit seiner Vorbelegung. */
export interface ActiveSet {
  readonly exerciseIndex: number;
  /** Index des Satzes in der Übung (0-basiert). */
  readonly setIndex: number;
  readonly target?: SetTemplate;
  readonly values: SetValues;
}

export function isExerciseDone(exercise: WorkoutExercise): boolean {
  return exercise.loggedSets.length >= Math.max(exercise.targets.length, 1);
}

export function phaseOf(state: WorkoutState): WorkoutPhase {
  if (state.exercises.length === 0 || state.exercises.every(isExerciseDone)) return 'finished';
  return state.exercises.some((exercise) => exercise.loggedSets.length > 0) ? 'set' : 'ready';
}

export function activeSet(state: WorkoutState): ActiveSet | null {
  const exercise = state.exercises[state.currentIndex];
  if (!exercise || isExerciseDone(exercise)) return null;
  const setIndex = exercise.loggedSets.length;
  const target = exercise.targets[setIndex];
  return {
    exerciseIndex: state.currentIndex,
    setIndex,
    target,
    values: prefill(exercise.trackingType, {
      draft: exercise.draft,
      carry: exercise.carry,
      target,
      previous: exercise.previous[setIndex],
    }),
  };
}

/** Ändert einen Wert des aktiven Satzes („im Training geänderter Wert“). */
export function adjust(state: WorkoutState, field: ValueField, value: number): WorkoutState {
  const exercise = state.exercises[state.currentIndex];
  if (!exercise || isExerciseDone(exercise)) return state;
  const normalized = field === 'weightKg' ? normalizeKg(value) : value;
  return replaceExercise(state, state.currentIndex, {
    ...exercise,
    draft: { ...exercise.draft, [field]: normalized },
  });
}

/** Ergebnis von `completeSet`. */
export interface Completion {
  readonly state: WorkoutState;
  readonly set: LoggedSet;
  readonly exerciseIndex: number;
  /** Nummer des Satzes in der Übung (1-basiert) für die Bestätigung. */
  readonly number: number;
  /** Die Übung ist fertig, die Anzeige ist zur nächsten gewechselt (FA-WORK-06). */
  readonly advanced: boolean;
}

/**
 * Schließt den aktiven Satz mit seinen vorbelegten bzw. geänderten Werten ab (FA-LOG-01). Geänderte Werte gelten
 * danach für die folgenden Sätze; ist die Übung fertig, wird die nächste offene Übung aktuell (FA-WORK-06).
 */
export function completeSet(
  state: WorkoutState,
  id: string,
  completedAt: string,
  inputMethod: InputMethod = 'tap',
): Completion | null {
  const active = activeSet(state);
  if (!active) return null;
  const exercise = state.exercises[active.exerciseIndex]!;
  const set: LoggedSet = compact({
    id,
    ...active.values,
    intensityUnit:
      active.values.intensityValue === undefined
        ? undefined
        : (active.target?.intensityUnit ?? 'level'),
    side: active.target?.side,
    setType: 'normal',
    inputMethod,
    completedAt,
  });
  const updated: WorkoutExercise = {
    ...exercise,
    loggedSets: [...exercise.loggedSets, set],
    carry: exercise.draft ? { ...exercise.carry, ...exercise.draft } : exercise.carry,
    draft: undefined,
  };
  let next = replaceExercise(state, active.exerciseIndex, updated);
  const advanced = isExerciseDone(updated);
  if (advanced) next = { ...next, currentIndex: nextOpen(next, active.exerciseIndex) };
  return {
    state: next,
    set,
    exerciseIndex: active.exerciseIndex,
    number: active.setIndex + 1,
    advanced,
  };
}

/**
 * Nimmt einen eben erfassten Satz zurück (FA-LOG-03, „Rückgängig“): Der Satz verschwindet, seine Übung wird wieder
 * aktuell und seine Werte stehen wieder im aktiven Satz.
 */
export function undoSet(state: WorkoutState, setId: string): WorkoutState {
  const index = state.exercises.findIndex((exercise) =>
    exercise.loggedSets.some((set) => set.id === setId),
  );
  if (index < 0) return state;
  const exercise = state.exercises[index]!;
  const set = exercise.loggedSets.find((item) => item.id === setId)!;
  const restored = replaceExercise(state, index, {
    ...exercise,
    loggedSets: exercise.loggedSets.filter((item) => item.id !== setId),
    draft: pickValues(set),
  });
  return { ...restored, currentIndex: index };
}

/** Korrigiert die Werte eines erfassten Satzes (FA-LOG-03), auch nach dem Wechsel zur nächsten Übung. */
export function correctSet(state: WorkoutState, setId: string, values: SetValues): WorkoutState {
  return mapSet(state, setId, (set) => {
    const weightKg = values.weightKg === undefined ? set.weightKg : normalizeKg(values.weightKg);
    const intensityValue = values.intensityValue ?? set.intensityValue;
    return compact({
      ...set,
      ...values,
      weightKg,
      // Intensität nur mit Einheit (der Server lehnt sonst die ganze Einheit ab); nachgetragen gilt „Stufe“
      intensityUnit: intensityValue === undefined ? undefined : (set.intensityUnit ?? 'level'),
    });
  });
}

/** Löscht einen erfassten Satz; eine schon fertige Übung ist danach wieder offen. */
export function deleteSet(state: WorkoutState, setId: string): WorkoutState {
  const index = state.exercises.findIndex((exercise) =>
    exercise.loggedSets.some((set) => set.id === setId),
  );
  if (index < 0) return state;
  const exercise = state.exercises[index]!;
  const next = replaceExercise(state, index, {
    ...exercise,
    loggedSets: exercise.loggedSets.filter((set) => set.id !== setId),
  });
  // War alles erledigt, wird die wieder offene Übung aktuell
  const current = next.exercises[next.currentIndex];
  return current && isExerciseDone(current) ? { ...next, currentIndex: index } : next;
}

/** Wechselt die aufgeklappte Übung (Akkordeon, Übungsliste). */
export function selectExercise(state: WorkoutState, index: number): WorkoutState {
  if (index < 0 || index >= state.exercises.length || index === state.currentIndex) return state;
  return { ...state, currentIndex: index };
}

/** Nächste offene Übung nach `from`, sonst die erste offene davor, sonst `from`. */
export function nextOpen(state: WorkoutState, from: number): number {
  const count = state.exercises.length;
  for (let step = 1; step <= count; step++) {
    const index = (from + step) % count;
    if (!isExerciseDone(state.exercises[index]!)) return index;
  }
  return from;
}

/** Vorige bzw. nächste Übung für Tastatur und Tablet-Liste (ohne Umlauf). */
export function neighbour(state: WorkoutState, direction: 1 | -1): number {
  const index = state.currentIndex + direction;
  return index < 0 || index >= state.exercises.length ? state.currentIndex : index;
}

/** Fortschritt über alle Übungen (FA-WORK-05): erfasste gegen geplante Sätze. */
export interface WorkoutProgress {
  readonly done: number;
  readonly total: number;
}

export function progressOf(state: WorkoutState): WorkoutProgress {
  let done = 0;
  let total = 0;
  for (const exercise of state.exercises) {
    done += exercise.loggedSets.length;
    total += Math.max(exercise.targets.length, exercise.loggedSets.length, 1);
  }
  return { done, total };
}

/** Werte eines Satzes ohne Kennzeichen (für Rückgängig und Korrektur). */
export function pickValues(set: SetValues): SetValues {
  return compact({
    weightKg: set.weightKg,
    reps: set.reps,
    durationSeconds: set.durationSeconds,
    distanceMeters: set.distanceMeters,
    rounds: set.rounds,
    intensityValue: set.intensityValue,
  });
}

/** Die Einheit beim Beenden, wie `WorkoutSessionSyncHandler` sie anlegt (Übungen und Sätze in `exercises`). */
export function sessionPatch(workout: ActiveWorkout, endedAt: string): Record<string, unknown> {
  return {
    activeWorkoutId: workout.id,
    planId: workout.planId,
    planName: workout.planName,
    startedAt: workout.startedAt,
    endedAt,
    exercises: workout.state.exercises.map((exercise) =>
      compact({
        id: exercise.id,
        exerciseId: exercise.exerciseId,
        exerciseName: exercise.exerciseName,
        trackingType: exercise.trackingType,
        params: exercise.params,
        groupId: exercise.groupId,
        groupType: exercise.groupType,
        planExerciseId: exercise.planExerciseId,
        sets: exercise.loggedSets.map((set, position) =>
          compact({
            id: set.id,
            position,
            setType: set.setType,
            ...pickValues(set),
            intensityUnit: set.intensityValue === undefined ? undefined : set.intensityUnit,
            side: set.side,
            inputMethod: set.inputMethod,
            completedAt: set.completedAt,
          }),
        ),
      }),
    ),
  };
}

function mapSet(
  state: WorkoutState,
  setId: string,
  change: (set: LoggedSet) => LoggedSet,
): WorkoutState {
  let changed = false;
  const exercises = state.exercises.map((exercise) => {
    if (!exercise.loggedSets.some((set) => set.id === setId)) return exercise;
    changed = true;
    return {
      ...exercise,
      loggedSets: exercise.loggedSets.map((set) => (set.id === setId ? change(set) : set)),
    };
  });
  return changed ? { ...state, exercises } : state;
}

function replaceExercise(
  state: WorkoutState,
  index: number,
  exercise: WorkoutExercise,
): WorkoutState {
  const exercises = state.exercises.slice();
  exercises[index] = compact(exercise);
  return { ...state, exercises };
}

/** Ohne leere Felder: Der Stand geht als JSON an den Server, `undefined` hätte dort keine Bedeutung. */
function compact<T extends object>(value: T): T {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  ) as T;
}
