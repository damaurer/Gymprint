import { normalizeKg } from '../format/weight';
import { type MetricsExercise, type MetricsTarget, totals } from './metrics';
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

/**
 * Pause nach einem Satz (FA-WORK-04, #66). Nur Zeitstempel, nie gezählte Intervalle: Die Restzeit ergibt sich immer
 * aus `endsAt` und der Uhr, deshalb stimmt sie nach Bildschirmsperre, Hintergrund, Neuladen und auf einem anderen
 * Gerät (docs/02 §4.3a). Dieselbe Uhr nutzen später Halten, Intervall, AMRAP und EMOM.
 */
export interface RestTimer {
  /** ISO 8601, Abschluss des Satzes davor. */
  readonly startedAt: string;
  /** ISO 8601; „+30 s“ verschiebt ihn. */
  readonly endsAt: string;
  /** Gesamtlänge mit Verlängerungen, für den Ring und „von 2:00“. */
  readonly seconds: number;
}

/** Stand des aktiven Trainings, wie er in `active-workout.state` gespeichert und übertragen wird. */
export interface WorkoutState {
  readonly exercises: readonly WorkoutExercise[];
  /** Index der aktuellen (aufgeklappten) Übung. */
  readonly currentIndex: number;
  /** Laufende oder zuletzt abgelaufene Pause; fehlt nach „Überspringen“ und vor dem ersten Satz. */
  readonly rest?: RestTimer;
  /** Letzte Eingabe (ISO 8601) für das vergessene Ende (FA-RES-01). */
  readonly lastInputAt?: string;
}

/** Verlängerung der Pause mit „+30 s“ (FA-WORK-04). */
export const REST_EXTENSION_SECONDS = 30;
/** Ohne Eingabe länger als diese Zeit gilt das Ende als vergessen (FA-RES-01). */
export const FORGOTTEN_END_MS = 30 * 60 * 1000;

/**
 * Zustände des Ablaufs: `ready` vor dem ersten Satz, `set` mit aktivem Satz, `finished` wenn alle geplanten Sätze
 * erfasst sind. „Übung fertig“ ist der Übergang, der zur nächsten Übung wechselt; die Pause (`rest`) liegt quer dazu.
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
  return compact({
    exercises,
    currentIndex: Math.min(Math.max(index, 0), Math.max(exercises.length - 1, 0)),
    rest: readRest(state.rest),
    lastInputAt: isInstant(state.lastInputAt) ? state.lastInputAt : undefined,
  });
}

function readRest(value: unknown): RestTimer | undefined {
  const rest = value as Partial<RestTimer> | undefined;
  if (!rest || !isInstant(rest.startedAt) || !isInstant(rest.endsAt)) return undefined;
  const seconds = typeof rest.seconds === 'number' && rest.seconds > 0 ? rest.seconds : 0;
  return { startedAt: rest.startedAt, endsAt: rest.endsAt, seconds };
}

function isInstant(value: unknown): value is string {
  return typeof value === 'string' && !Number.isNaN(Date.parse(value));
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
  /** Länge der Pause, die mit dem Satz beginnt; 0 ohne Pause (letzter Satz, Intervall, Ausdauer). */
  readonly restSeconds: number;
}

/**
 * Schließt den aktiven Satz mit seinen vorbelegten bzw. geänderten Werten ab (FA-LOG-01). Geänderte Werte gelten
 * danach für die folgenden Sätze; ist die Übung fertig, wird die nächste offene Übung aktuell (FA-WORK-06). Danach
 * startet die Pause aus dem Plan (FA-WORK-04), außer nach dem letzten Satz des Trainings.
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
  const restSeconds =
    phaseOf(next) === 'finished' ? 0 : restAfter(exercise.trackingType, active.target);
  next = withRest(
    { ...next, lastInputAt: completedAt },
    restSeconds > 0 ? startRest(completedAt, restSeconds) : undefined,
  );
  return {
    state: next,
    set,
    exerciseIndex: active.exerciseIndex,
    number: active.setIndex + 1,
    advanced,
    restSeconds,
  };
}

/**
 * Pause nach einem Satz in Sekunden: Planwert des Satzes, sonst Standard der Erfassungsart. Intervall (Pause ist eine
 * Phase im Satz) und Ausdauer kennen keine Satzpause; ihr Timer kommt mit #69.
 */
export function restAfter(type: TrackingType, target: SetTemplate | undefined): number {
  if (type === 'interval' || !TRACKING_SPECS[type].fields.includes('restSeconds')) return 0;
  const seconds = target?.restSeconds ?? defaultValue(type, 'restSeconds');
  return Math.max(0, Math.round(seconds));
}

export function startRest(at: string, seconds: number): RestTimer {
  return {
    startedAt: at,
    endsAt: new Date(Date.parse(at) + seconds * 1000).toISOString(),
    seconds,
  };
}

/** Restzeit der Pause in Millisekunden; 0 ohne oder nach der Pause. */
export function restRemaining(state: WorkoutState, now: number): number {
  return state.rest ? Math.max(0, Date.parse(state.rest.endsAt) - now) : 0;
}

export function isResting(state: WorkoutState, now: number): boolean {
  return restRemaining(state, now) > 0;
}

/** „Überspringen“ (FA-WORK-04): Die Pause endet sofort. */
export function skipRest(state: WorkoutState, at: string): WorkoutState {
  if (!state.rest) return state;
  return withRest({ ...state, lastInputAt: at }, undefined);
}

/** „+30 s“ (FA-WORK-04): verlängert die laufende Pause; eine abgelaufene beginnt mit 30 s neu. */
export function extendRest(
  state: WorkoutState,
  at: string,
  seconds = REST_EXTENSION_SECONDS,
): WorkoutState {
  const now = Date.parse(at);
  const rest = state.rest;
  const next: RestTimer =
    rest && Date.parse(rest.endsAt) > now
      ? {
          ...rest,
          endsAt: new Date(Date.parse(rest.endsAt) + seconds * 1000).toISOString(),
          seconds: rest.seconds + seconds,
        }
      : startRest(at, seconds);
  return { ...state, rest: next, lastInputAt: at };
}

/** Merkt eine Eingabe (Wert, Wechsel der Übung, Korrektur) für das vergessene Ende (FA-RES-01). */
export function touch(state: WorkoutState, at: string): WorkoutState {
  return { ...state, lastInputAt: at };
}

function withRest(state: WorkoutState, rest: RestTimer | undefined): WorkoutState {
  const others: WorkoutState = { ...state };
  delete (others as { rest?: RestTimer }).rest;
  return rest ? { ...others, rest } : others;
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
  // Die Pause gehörte zum zurückgenommenen Satz
  return withRest({ ...restored, currentIndex: index }, undefined);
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

/** Zusammenfassung im Sheet „Training beenden“ (FA-WORK-09, Kennzahlen nach `metrics.ts` wie auf dem Server). */
export interface WorkoutSummary {
  readonly durationSeconds: number;
  readonly activeSeconds: number;
  readonly pauseSeconds: number;
  readonly sets: number;
  /** Volumen in kg: Gewicht × Wiederholungen der Sätze mit Gewicht, ohne Aufwärmsätze. */
  readonly volumeKg: number;
  /** Noch offene Übungen und Sätze („Noch offen: 2 Übungen mit 7 Sätzen“). */
  readonly openExercises: number;
  readonly openSets: number;
}

export function summarize(workout: ActiveWorkout, endedAt: string): WorkoutSummary {
  const result = totals(workout.startedAt, endedAt, metricsOf(workout.state.exercises));
  let openExercises = 0;
  let openSets = 0;
  for (const exercise of workout.state.exercises) {
    const open = Math.max(exercise.targets.length - exercise.loggedSets.length, 0);
    if (open > 0) {
      openExercises++;
      openSets += open;
    }
  }
  return {
    durationSeconds: result.durationSeconds,
    activeSeconds: result.activeSeconds,
    pauseSeconds: result.pauseSeconds,
    sets: result.setCount,
    volumeKg: result.volumeKg,
    openExercises,
    openSets,
  };
}

/** Übungen des aktiven Trainings für die Rechenregeln (`metrics.ts`), mit Zielsätzen aus dem Plan. */
export function metricsOf(exercises: readonly WorkoutExercise[]): MetricsExercise[] {
  return exercises.map((exercise) => ({
    key: exercise.exerciseId,
    trackingType: exercise.trackingType,
    targets: exercise.targets.map(targetOf),
    sets: exercise.loggedSets.map((set) => ({
      ...pickValues(set),
      id: set.id,
      setType: set.setType,
    })),
  }));
}

/** Zielsatz als Momentaufnahme für die Einheit (#67): nur die Werte, die für die Planerfüllung zählen. */
function targetOf(target: SetTemplate): MetricsTarget {
  return compact({
    weightKg: target.weightKg,
    reps: target.reps,
    durationSeconds: target.durationSeconds,
    distanceMeters: target.distanceMeters,
    rounds: target.rounds,
  });
}

/** Zeitpunkt der letzten Eingabe: gemerkte Eingabe, letzter Satz oder der Start. */
export function lastInput(workout: ActiveWorkout): string {
  let latest = workout.startedAt;
  const consider = (value: string | undefined) => {
    if (value && Date.parse(value) > Date.parse(latest)) latest = value;
  };
  consider(workout.state.lastInputAt);
  for (const exercise of workout.state.exercises)
    for (const set of exercise.loggedSets) consider(set.completedAt);
  return latest;
}

/**
 * Vergessenes Ende (FA-RES-01): Liegt die letzte Eingabe mehr als 30 Minuten zurück, schlägt die App das Ende nach
 * der letzten Eingabe vor; sonst `null`.
 */
export function suggestedEnd(workout: ActiveWorkout, now: number): string | null {
  const last = lastInput(workout);
  return now - Date.parse(last) > FORGOTTEN_END_MS ? last : null;
}

/**
 * Die Einheit beim Beenden, wie `WorkoutSessionSyncHandler` sie anlegt (Übungen und Sätze in `exercises`).
 * `endCorrected` kennzeichnet ein nach FA-RES-01 vorverlegtes Ende.
 */
export function sessionPatch(
  workout: ActiveWorkout,
  endedAt: string,
  endCorrected = false,
): Record<string, unknown> {
  // Eigene Rechnung mitschicken: Der Server ist maßgeblich und zählt Abweichungen (#67)
  const clientMetrics = totals(workout.startedAt, endedAt, metricsOf(workout.state.exercises));
  return {
    activeWorkoutId: workout.id,
    planId: workout.planId,
    planName: workout.planName,
    startedAt: workout.startedAt,
    endedAt,
    ...(endCorrected ? { endCorrected: true } : {}),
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
        targets: exercise.targets.length > 0 ? exercise.targets.map(targetOf) : undefined,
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
    clientMetrics,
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
