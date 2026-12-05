import { historyExercises } from '../../core/history/session-history';
import type { LocalRecord } from '../../core/offline/local-db';
import { TRACKING_TYPES, type TrackingType } from '../../core/plans/set-fields';
import type { ProgressPoint, ProgressResponse } from '../../core/statistics/statistics.service';
import type { RecordKind } from '../../core/workout/metrics';

/**
 * Kennzahl je Erfassungsart im Verlauf einer Übung (FA-STAT-07): die erste ist voreingestellt, weitere stehen im
 * Umschalter (Kraft: bestes Gewicht und geschätztes Maximum; Ausdauer: Tempo und Distanz).
 */
export const PROGRESS_KINDS: Readonly<Record<TrackingType, readonly RecordKind[]>> = {
  reps_weight: ['heaviest_weight', 'estimated_max'],
  reps_bodyweight: ['most_reps', 'heaviest_weight'],
  reps_assisted: ['least_assistance'],
  hold_time: ['longest_hold'],
  interval: ['most_rounds'],
  endurance: ['fastest_pace', 'longest_distance'],
  weight_distance: ['longest_distance'],
};

/** Weniger ist besser: Fortschritt zeigt sich als fallende Linie. */
export const LOWER_IS_BETTER: ReadonlySet<RecordKind> = new Set([
  'fastest_pace',
  'least_assistance',
]);

export function trackingTypeOf(value: string | undefined): TrackingType {
  return (TRACKING_TYPES as readonly string[]).includes(value ?? '')
    ? (value as TrackingType)
    : 'reps_weight';
}

/** Kennzahlen, die im Verlauf mindestens einen Wert haben, in der Reihenfolge von `PROGRESS_KINDS`. */
export function availableKinds(response: ProgressResponse, type: TrackingType): RecordKind[] {
  const points = response.points.filter((point) => point.trackingType === type);
  return PROGRESS_KINDS[type].filter((kind) =>
    points.some((point) => typeof point.values[kind] === 'number'),
  );
}

/** Eine Reihe im Verlauf: ein Punkt je Training mit Wert, Bestleistungen hervorgehoben. */
export interface ProgressLine {
  readonly kind: RecordKind;
  readonly points: readonly ProgressPoint[];
  readonly values: readonly number[];
  /** Indizes der Trainings mit neuer Bestleistung dieser Art. */
  readonly highlights: readonly number[];
}

export function progressLine(
  response: ProgressResponse,
  type: TrackingType,
  kind: RecordKind,
): ProgressLine {
  const points = response.points.filter(
    (point) => point.trackingType === type && typeof point.values[kind] === 'number',
  );
  return {
    kind,
    points,
    values: points.map((point) => point.values[kind]!),
    highlights: points.flatMap((point, index) => (point.records.includes(kind) ? [index] : [])),
  };
}

/** Bester Wert der Reihe (höchster, bei „weniger ist besser“ niedrigster). */
export function bestValue(line: ProgressLine): number | null {
  if (line.values.length === 0) return null;
  return LOWER_IS_BETTER.has(line.kind) ? Math.min(...line.values) : Math.max(...line.values);
}

/** Eine trainierte Übung für die Auswahl: zuletzt trainierte zuerst. */
export interface TrainedExercise {
  readonly exerciseId: string;
  /** Name aus der letzten Einheit (Fallback, wenn die Bibliothek ihn nicht kennt). */
  readonly name: string;
  readonly trackingType: TrackingType;
  readonly lastAt: string;
}

/** Übungen mit erfassten Sätzen aus den lokalen Einheiten, zuletzt trainierte zuerst. */
export function trainedExercises(records: readonly LocalRecord[]): TrainedExercise[] {
  const sessions = records
    .filter(
      (record) => typeof record['startedAt'] === 'string' && typeof record['endedAt'] === 'string',
    )
    .sort((a, b) => String(b['startedAt']).localeCompare(String(a['startedAt'])));
  const seen = new Map<string, TrainedExercise>();
  for (const session of sessions) {
    for (const exercise of historyExercises(session)) {
      if (!exercise.exerciseId || exercise.sets.length === 0 || seen.has(exercise.exerciseId))
        continue;
      seen.set(exercise.exerciseId, {
        exerciseId: exercise.exerciseId,
        name: exercise.exerciseName,
        trackingType: exercise.trackingType,
        lastAt: String(session['startedAt']),
      });
    }
  }
  return [...seen.values()];
}
