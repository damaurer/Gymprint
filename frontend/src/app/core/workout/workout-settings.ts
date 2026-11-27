import {
  sameEntries,
  type ExerciseSetting,
  type SettingParams,
} from '../exercises/exercise-settings';
import type { SettingUpdate } from '../exercises/exercise-settings.service';
import type { Plan, PlanExercise, SetTemplate } from '../plans/plan';
import { REST_INTENSITY_PARAM, TRACKING_SPECS, type TrackingType } from '../plans/set-fields';
import {
  isSided,
  workSets,
  type ActiveWorkout,
  type AdjustedField,
  type SettingCandidate,
  type WorkoutExercise,
} from './workout';

/**
 * Erfassungsart und Parameter einer Übung im Training (#71, ADR 0044): Werte je Seite, beim Intervall Arbeits- und
 * Pausenzeit und Runden (im Training geändert, sonst wie geplant), Intensität der Pausenphase, beim Halten Countdown
 * oder Stoppuhr.
 */
export function candidateOf(exercise: WorkoutExercise): SettingCandidate {
  const type = exercise.trackingType;
  const spec = TRACKING_SPECS[type];
  const first = exercise.targets[0];
  const restIntensity = exercise.params?.[REST_INTENSITY_PARAM];
  return compact({
    trackingType: type,
    unilateral: spec.sides ? isSided(exercise) : undefined,
    intervalWork:
      type === 'interval'
        ? (exercise.draft?.durationSeconds ??
          exercise.carry?.durationSeconds ??
          first?.durationSeconds)
        : undefined,
    intervalRest: type === 'interval' ? (exercise.intervalRest ?? first?.restSeconds) : undefined,
    intervalRounds:
      type === 'interval'
        ? (exercise.draft?.rounds ?? exercise.carry?.rounds ?? first?.rounds)
        : undefined,
    restIntensity:
      spec.phaseIntensity && typeof restIntensity === 'number' ? restIntensity : undefined,
    timerMode: type === 'hold_time' ? exercise.timerMode : undefined,
  });
}

const PARAM_KEYS = [
  'unilateral',
  'intervalWork',
  'intervalRest',
  'intervalRounds',
  'restIntensity',
  'timerMode',
] as const satisfies readonly (keyof SettingParams)[];

/**
 * Was beim Abschluss als Übungseinstellung gespeichert wird (FA-SET-EX-03, docs/02 §4.3a): je Übung nur, was sich im
 * Training gegenüber dem Start geändert hat, also Erfassungsart, ihre Parameter und Geräteeinstellungen. Sind
 * Parameter geändert, gilt die Erfassungsart mit; die übrigen Parameter der Einstellung bleiben, wenn sie zur selben
 * Art gehören. Jede Übung des Trainings wird mit ihrem eigenen Ausgangsstand verglichen; kommt eine Übung mehrfach vor
 * (im Plan mehrfach oder nach einem Wechsel der Art), zählt der letzte geänderte Stand. Unterschiedlich geplante
 * Vorkommen allein sind keine Änderung.
 */
export function settingUpdates(
  workout: ActiveWorkout,
  current: ReadonlyMap<string, ExerciseSetting | undefined> = new Map(),
): SettingUpdate[] {
  const byExercise = new Map<
    string,
    { first: WorkoutExercise; last: WorkoutExercise; changed?: WorkoutExercise }
  >();
  for (const exercise of workout.state.exercises) {
    const entry = byExercise.get(exercise.exerciseId);
    const base = exercise.settingBase;
    const changed = base && !sameCandidate(base, candidateOf(exercise)) ? exercise : undefined;
    byExercise.set(exercise.exerciseId, {
      first: entry?.first ?? exercise,
      last: exercise,
      changed: changed ?? entry?.changed,
    });
  }
  const updates: SettingUpdate[] = [];
  for (const [exerciseId, { first, last, changed: source }] of byExercise) {
    let setting: SettingUpdate['setting'];
    if (source) {
      const before = source.settingBase!;
      const after = candidateOf(source);
      const typeChanged = before.trackingType !== after.trackingType;
      const changedParams = PARAM_KEYS.filter((key) => before[key] !== after[key]);
      const stored = current.get(exerciseId);
      const keep: SettingParams =
        !typeChanged && stored?.trackingType === after.trackingType ? (stored.params ?? {}) : {};
      const params: Record<string, unknown> = { ...keep };
      // Nur Geändertes übernehmen; beim Wechsel der Art alle Parameter der neuen Art
      for (const key of typeChanged ? PARAM_KEYS : changedParams)
        if (after[key] !== undefined) params[key] = after[key];
        else delete params[key];
      setting = {
        trackingType: after.trackingType,
        params: Object.keys(params).length > 0 ? (params as SettingParams) : null,
      };
    }
    const entries = sameEntries(first.equipmentSettingsAtStart, last.equipmentSettings)
      ? undefined
      : (last.equipmentSettings ?? []);
    if (setting || entries !== undefined)
      updates.push(compact({ exerciseId, setting, entries }) as SettingUpdate);
  }
  return updates;
}

/** Ein im Training geänderter Zielwert einer Planübung (#71, E-35). */
export interface TargetChange {
  readonly planExerciseId: string;
  readonly exerciseId: string;
  readonly exerciseName: string;
  readonly trackingType: TrackingType;
  /** Zahl der Zielsätze beim Start; passt der Plan nicht mehr dazu, wird nichts übernommen. */
  readonly targetCount: number;
  /** Je Zielsatz (Index im Plan) die geänderten Werte. */
  readonly sets: readonly { readonly index: number; readonly values: Partial<SetTemplate> }[];
}

/** Rückfrage „Auch im Plan übernehmen?“ für eine Einheit; liegt lokal bis zur Antwort (`meta`). */
export interface PlanProposal {
  readonly sessionId: string;
  readonly planId: string;
  readonly changes: readonly TargetChange[];
}

export const PLAN_PROPOSAL_KEY = 'planProposal';

/**
 * Geänderte Zielwerte des Trainings (FA-SET-EX-03): je Planübung ohne Gruppe die Arbeitssätze mit `adjusted`, Satz i
 * gegen Zielsatz i. Übungen in Gruppen (Ziele je Runde ausgerollt) und nach einem Wechsel der Art (zweite Übung
 * derselben Planübung) bleiben außen vor.
 */
export function targetChanges(workout: ActiveWorkout): TargetChange[] {
  if (!workout.planId) return [];
  const seen = new Set<string>();
  const changes: TargetChange[] = [];
  for (const exercise of workout.state.exercises) {
    // Nur heute ersetzt oder übersprungen (#72): Werte einer anderen Übung gehören nicht in den Plan
    if (!exercise.planExerciseId || exercise.groupId || exercise.replacedFrom || exercise.skipped)
      continue;
    const repeated = seen.has(exercise.planExerciseId);
    seen.add(exercise.planExerciseId);
    if (repeated) continue;
    const sets: { index: number; values: Partial<SetTemplate> }[] = [];
    workSets(exercise).forEach((set, index) => {
      if (!set.adjusted?.length || index >= exercise.targets.length) return;
      const values: Record<string, number> = {};
      for (const field of set.adjusted as readonly AdjustedField[]) {
        const value = field === 'restSeconds' ? exercise.intervalRest : set[field];
        if (typeof value === 'number') values[field] = value;
      }
      if (Object.keys(values).length > 0) sets.push({ index, values });
    });
    if (sets.length > 0)
      changes.push({
        planExerciseId: exercise.planExerciseId,
        exerciseId: exercise.exerciseId,
        exerciseName: exercise.exerciseName,
        trackingType: exercise.trackingType,
        targetCount: exercise.targets.length,
        sets,
      });
  }
  return changes;
}

/**
 * Übernimmt geänderte Zielwerte in den Plan („Ja“). Eine Planübung, die es nicht mehr gibt oder deren Art bzw.
 * Satzzahl sich seitdem geändert hat, bleibt unverändert. Liefert `null`, wenn sich nichts ändert.
 */
export function applyTargetChanges(
  plan: Plan,
  changes: readonly TargetChange[],
  typeOf: (item: PlanExercise) => TrackingType,
): PlanExercise[] | null {
  let changed = false;
  const exercises = plan.exercises.map((item) => {
    const change = changes.find((entry) => entry.planExerciseId === item.id);
    if (!change || typeOf(item) !== change.trackingType || item.sets.length !== change.targetCount)
      return item;
    const sets = item.sets.map((set, index) => {
      const values = change.sets.find((entry) => entry.index === index)?.values;
      if (!values) return set;
      changed = true;
      return { ...set, ...values };
    });
    return { ...item, sets };
  });
  return changed ? exercises : null;
}

function sameCandidate(a: SettingCandidate, b: SettingCandidate): boolean {
  return a.trackingType === b.trackingType && PARAM_KEYS.every((key) => a[key] === b[key]);
}

function compact<T extends object>(value: T): T {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  ) as T;
}
