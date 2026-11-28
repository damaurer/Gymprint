import { Injectable, inject } from '@angular/core';

import type { LocalDb, LocalRecord } from '../offline/local-db';
import { LocalStore } from '../offline/local-store.service';
import type { TrackingType } from '../plans/set-fields';
import {
  type Bests,
  type ExerciseSummary,
  type MetricsExercise,
  type MetricsSet,
  type MetricsTarget,
  type MetricsTotals,
  type RecordKind,
  RECORD_KINDS,
  bestSet,
  bests,
  exerciseSummary,
  groupSummaries,
  personalRecords,
  tenths,
  totals,
} from './metrics';
import { WORKOUT_SESSION_ENTITY } from './workout';

/** Neue Bestleistung im Ergebnis mit dem Namen der Übung (Momentaufnahme der Einheit). */
export interface ResultRecord {
  readonly exerciseId: string;
  readonly exerciseName: string;
  readonly trackingType: TrackingType;
  readonly setId: string;
  readonly kind: RecordKind;
  readonly reps?: number;
  readonly value: number;
  /** Gewicht des Satzes beim geschätzten Maximum, für „aus 100 kg × 5“. */
  readonly weightKg?: number;
}

/**
 * Was sich gegenüber dem letzten Mal geändert hat: Gewicht, Wiederholungen, Zeit, Runden, Distanz oder (bei
 * Unterstützung, FA-TYPE-09) das Unterstützungsgewicht, bei dem weniger besser ist.
 */
export type ComparisonField =
  'weightKg' | 'assistKg' | 'reps' | 'durationSeconds' | 'rounds' | 'distanceMeters';

/** Zeile „Im Vergleich zum letzten Mal“ (FA-RES-02): mehr, gleich oder weniger je Übung. */
export interface Comparison {
  readonly exerciseId: string;
  readonly exerciseName: string;
  /** Besser, gleich oder schlechter (bei Unterstützung heißt weniger besser). */
  readonly direction: 'up' | 'same' | 'down';
  readonly field?: ComparisonField;
  /** Unterschied im Feld (positiv: mehr), Gewicht in kg. */
  readonly delta?: number;
}

/** Übung im Ergebnis mit ihren Kennzahlen je Erfassungsart (#68, FA-TYPE-02). */
export interface ExerciseResult {
  readonly exerciseId: string;
  readonly exerciseName: string;
  readonly trackingType: TrackingType;
  readonly summary: ExerciseSummary;
  /** Werte des besten Sets für die Anzeige. */
  readonly bestSet?: MetricsSet;
}

/** „Runden je Zeitfenster“ einer AMRAP- bzw. EMOM-Gruppe im Ergebnis (#70) mit den Namen ihrer Übungen. */
export interface GroupResult {
  readonly type: 'amrap' | 'emom';
  readonly rounds: number;
  readonly partialReps: number;
  readonly seconds: number;
  readonly exerciseNames: readonly string[];
}

/** Ergebnis einer Einheit für den Bildschirm `Ergebnis` (#67). */
export interface SessionResult {
  readonly id: string;
  readonly planName: string | null;
  readonly startedAt: string;
  readonly endedAt: string;
  readonly totals: MetricsTotals;
  readonly records: readonly ResultRecord[];
  readonly exercises: readonly ExerciseResult[];
  /** AMRAP und EMOM (#70). */
  readonly groups: readonly GroupResult[];
  /** `null`, wenn es keine frühere Einheit desselben Plans bzw. Programmtags gibt. */
  readonly comparisons: readonly Comparison[] | null;
  /** Mit Plan bzw. Programmtag gibt es (spätestens beim nächsten Mal) einen Vergleich; ein freies Training hat keinen. */
  readonly comparable: boolean;
  readonly skipped: readonly string[];
  /** Nur heute ersetzt (#72): Übung aus dem Plan und ihr Ersatz. */
  readonly replaced: readonly { readonly from: string; readonly to: string }[];
  readonly rating: number | null;
  readonly note: string;
  /** Gym der Einheit (#86) oder `null` ohne Gym; ohne Gym keine Gerätefragen (FA-GYM-28). */
  readonly gymId: string | null;
  /** Alle Übungen der Einheit (auch übersprungene) für „Stimmt das noch?“ (#87). */
  readonly exerciseIds: readonly string[];
  /** Übersprungen mit „Gerät defekt“ bzw. „Nicht vorhanden“ (#87): Nachfrage, welches Gerät gemeint war. */
  readonly equipmentSkips: readonly EquipmentSkip[];
  /** Kennzahlen und Bestleistungen sind vom Server (nach dem Abgleich), sonst im Gerät berechnet. */
  readonly fromServer: boolean;
}

/** Übung, die mit einem Gerätegrund übersprungen wurde (#87). */
export interface EquipmentSkip {
  readonly exerciseId: string;
  readonly exerciseName: string;
  readonly reason: 'equipment_broken' | 'equipment_missing';
}

interface StoredExercise {
  readonly exerciseId?: string;
  readonly exerciseName?: string;
  readonly trackingType?: string;
  readonly status?: string;
  readonly skipReason?: string | null;
  readonly replacedExerciseName?: string | null;
  readonly groupId?: string | null;
  readonly groupType?: string | null;
  readonly groupParams?: Record<string, unknown> | null;
  readonly targets?: readonly Record<string, unknown>[] | null;
  readonly sets?: readonly Record<string, unknown>[] | null;
}

const NUMBER_FIELDS = ['weightKg', 'reps', 'durationSeconds', 'distanceMeters', 'rounds'] as const;

/**
 * Übungen einer gespeicherten Einheit (lokal geschrieben oder vom Server) für die Rechenregeln. Mit `prefix` bekommt
 * die Gruppe die Einheit vorangestellt, damit Gruppen verschiedener Einheiten desselben Plans getrennt bleiben.
 */
export function metricsExercises(record: LocalRecord, prefix = ''): MetricsExercise[] {
  return storedExercises(record).map((exercise) => ({
    key: exercise.exerciseId ?? '',
    trackingType: (exercise.trackingType ?? 'reps_weight') as TrackingType,
    ...(exercise.status ? { status: exercise.status } : {}),
    targets: (exercise.targets ?? []).map((target) => numbers(target) as MetricsTarget),
    sets: (exercise.sets ?? []).map((set) => ({
      ...numbers(set),
      id: String(set['id']),
      ...(typeof set['setType'] === 'string' ? { setType: set['setType'] } : {}),
      ...(typeof set['side'] === 'string' ? { side: set['side'] } : {}),
      ...(typeof set['startedAt'] === 'string' ? { startedAt: set['startedAt'] } : {}),
      ...(typeof set['completedAt'] === 'string' ? { completedAt: set['completedAt'] } : {}),
      ...(typeof set['round'] === 'number' ? { round: set['round'] } : {}),
      ...(set['partial'] === true ? { partial: true } : {}),
    })),
    ...(exercise.groupId ? { group: groupOf(exercise, prefix) } : {}),
  }));
}

function groupOf(exercise: StoredExercise, prefix: string): NonNullable<MetricsExercise['group']> {
  const params = exercise.groupParams ?? {};
  const timeCap = Number(params['timeCapSeconds']);
  const minutes = Number(params['minutes']);
  return {
    id: prefix + String(exercise.groupId),
    type: exercise.groupType ?? 'superset',
    ...(Number.isFinite(timeCap) && timeCap > 0 ? { timeCapSeconds: timeCap } : {}),
    ...(Number.isFinite(minutes) && minutes > 0 ? { minutes } : {}),
  };
}

/** Frühere Bestwerte aus Einheiten, die vor `before` begonnen haben (ohne `exceptId`). */
export function bestsBefore(
  sessions: readonly LocalRecord[],
  before: string,
  exceptId?: string,
): Map<string, Bests> {
  const earlier = sessions.filter(
    (session) =>
      session.id !== exceptId && Date.parse(String(session['startedAt'])) < Date.parse(before),
  );
  return bests(earlier.flatMap((session) => metricsExercises(session, `${session.id}/`)));
}

/**
 * Anzahl früherer Einheiten je Übung, die vor `before` begonnen haben und mindestens einen Satz der Übung enthalten
 * (Mitteilung an Kontrahenten erst ab zwei, FR-33, ADR 0091; wie `RecordFacts` auf dem Server).
 */
export function sessionCountsBefore(
  sessions: readonly LocalRecord[],
  before: string,
): Map<string, number> {
  const result = new Map<string, number>();
  for (const session of sessions) {
    if (!(Date.parse(String(session['startedAt'])) < Date.parse(before))) continue;
    const seen = new Set<string>();
    for (const exercise of storedExercises(session))
      if (exercise.exerciseId && (exercise.sets ?? []).length > 0) seen.add(exercise.exerciseId);
    for (const id of seen) result.set(id, (result.get(id) ?? 0) + 1);
  }
  return result;
}

/**
 * Ergebnis einer Einheit. Nach dem Abgleich stehen Kennzahlen und Bestleistungen des Servers am Datensatz und gelten
 * (docs/02 §3.7.15); bis dahin rechnet das Gerät mit denselben Regeln.
 */
export function sessionResult(record: LocalRecord, all: readonly LocalRecord[]): SessionResult {
  const startedAt = String(record['startedAt']);
  const endedAt = String(record['endedAt']);
  const exercises = metricsExercises(record);
  const stored = storedExercises(record);
  const fromServer = serverMetrics(record);
  const names = new Map(stored.map((exercise) => [exercise.exerciseId ?? '', exercise]));
  const setWeights = new Map<string, number>();
  for (const exercise of exercises)
    for (const set of exercise.sets)
      if (set.weightKg !== undefined) setWeights.set(set.id, set.weightKg);

  const raw = fromServer
    ? (record['personalRecords'] as Record<string, unknown>[]).map((item) => ({
        key: String(item['exerciseId']),
        setId: String(item['setId']),
        kind: item['kind'] as RecordKind,
        ...(item['reps'] ? { reps: Number(item['reps']) } : {}),
        value: Number(item['value']),
      }))
    : personalRecords(exercises, bestsBefore(all, startedAt, record.id));
  const records = raw
    .filter((item) => (RECORD_KINDS as readonly string[]).includes(item.kind))
    .map((item): ResultRecord => ({
      exerciseId: item.key,
      exerciseName: names.get(item.key)?.exerciseName ?? '?',
      trackingType: (names.get(item.key)?.trackingType ?? 'reps_weight') as TrackingType,
      setId: item.setId,
      kind: item.kind,
      ...(item.reps !== undefined ? { reps: item.reps } : {}),
      value: item.value,
      ...(setWeights.has(item.setId) ? { weightKg: setWeights.get(item.setId) } : {}),
    }));

  const local = totals(startedAt, endedAt, exercises);
  const sessionTotals: MetricsTotals = fromServer
    ? {
        durationSeconds: Number(record['durationSeconds']),
        activeSeconds: Number(record['activeSeconds']),
        pauseSeconds: Number(record['pauseSeconds']),
        setCount: Number(record['setCount']),
        volumeKg: Number(record['volumeKg']),
        workSeconds: Number(record['workSeconds']),
        distanceMeters: Number(record['distanceMeters']),
        planFulfillmentPercent:
          record['planFulfillmentPercent'] === null ||
          record['planFulfillmentPercent'] === undefined
            ? null
            : Number(record['planFulfillmentPercent']),
      }
    : local;

  const previous = previousSameDay(record, all);
  return {
    id: record.id,
    planName: (record['planName'] as string | null | undefined) ?? null,
    startedAt,
    endedAt,
    totals: sessionTotals,
    records,
    exercises: exercises.map((exercise, index) => {
      const summary = exerciseSummary(exercise.trackingType, exercise.sets);
      const best = exercise.sets.find((set) => set.id === summary.bestSetId);
      return {
        exerciseId: exercise.key,
        exerciseName: stored[index]?.exerciseName ?? '?',
        trackingType: exercise.trackingType,
        summary,
        ...(best ? { bestSet: best } : {}),
      };
    }),
    groups: groupSummaries(exercises).map((group) => ({
      type: group.type as GroupResult['type'],
      rounds: group.rounds,
      partialReps: group.partialReps,
      seconds: group.seconds,
      exerciseNames: stored
        .filter((exercise) => exercise.groupId === group.id)
        .map((exercise) => exercise.exerciseName ?? '?'),
    })),
    comparisons: previous ? compare(stored, exercises, metricsExercises(previous)) : null,
    comparable: !!record['programDayId'] || !!record['planId'],
    skipped: stored
      .filter((exercise) => exercise.status === 'skipped')
      .map((exercise) => exercise.exerciseName ?? '?'),
    replaced: stored
      .filter((exercise) => exercise.status === 'replaced')
      .map((exercise) => ({
        from: exercise.replacedExerciseName ?? '?',
        to: exercise.exerciseName ?? '?',
      })),
    rating: typeof record['rating'] === 'number' ? record['rating'] : null,
    note: typeof record['note'] === 'string' ? record['note'] : '',
    gymId: typeof record['gymId'] === 'string' ? record['gymId'] : null,
    exerciseIds: [
      ...new Set(stored.map((exercise) => exercise.exerciseId).filter((id): id is string => !!id)),
    ],
    equipmentSkips: stored.flatMap((exercise) =>
      exercise.status === 'skipped' &&
      exercise.exerciseId &&
      (exercise.skipReason === 'equipment_broken' || exercise.skipReason === 'equipment_missing')
        ? [
            {
              exerciseId: exercise.exerciseId,
              exerciseName: exercise.exerciseName ?? '?',
              reason: exercise.skipReason,
            },
          ]
        : [],
    ),
    fromServer,
  };
}

/**
 * Kennzahlen und Bestleistungen des Servers gelten, solange keine lokale Korrektur aussteht (#75): Ein korrigierter
 * Satz entfernt sie aus dem Datensatz (`NESTED_ENTITIES`), ein korrigiertes Ende hat eine eigene Feld-Uhr, bis der
 * Server es bestätigt.
 */
export function serverMetrics(record: LocalRecord): boolean {
  return (
    typeof record['durationSeconds'] === 'number' &&
    Array.isArray(record['personalRecords']) &&
    !record.fieldClock?.['endedAt']
  );
}

/**
 * Letzte frühere Einheit desselben Trainingstags (FA-RES-02): derselbe Programmtag, sonst derselbe Plan; ohne Plan
 * gibt es keinen Vergleich.
 */
export function previousSameDay(
  record: LocalRecord,
  all: readonly LocalRecord[],
): LocalRecord | null {
  const day = record['programDayId'];
  const plan = record['planId'];
  if (!day && !plan) return null;
  const startedAt = Date.parse(String(record['startedAt']));
  let latest: LocalRecord | null = null;
  for (const other of all) {
    if (other.id === record.id) continue;
    const same = day ? other['programDayId'] === day : other['planId'] === plan;
    const at = Date.parse(String(other['startedAt']));
    if (!same || !(at < startedAt)) continue;
    if (!latest || at > Date.parse(String(latest['startedAt']))) latest = other;
  }
  return latest;
}

/** Je Übung der Einheit (einmal) ihr Hauptwert gegen den der letzten Einheit; neue Übungen fehlen. */
export function compare(
  stored: readonly StoredExercise[],
  current: readonly MetricsExercise[],
  previous: readonly MetricsExercise[],
): Comparison[] {
  const result: Comparison[] = [];
  const seen = new Set<string>();
  current.forEach((exercise, index) => {
    const key = `${exercise.key}/${exercise.trackingType}`;
    if (seen.has(key)) return;
    seen.add(key);
    const now = exercise.sets.concat(
      current
        .slice(index + 1)
        .filter(
          (other) => other.key === exercise.key && other.trackingType === exercise.trackingType,
        )
        .flatMap((other) => other.sets),
    );
    const before = previous
      .filter((other) => other.key === exercise.key && other.trackingType === exercise.trackingType)
      .flatMap((other) => other.sets);
    if (now.length === 0 || before.length === 0) return;
    const change = difference(exercise.trackingType, now, before);
    if (!change) return;
    result.push({
      exerciseId: exercise.key,
      exerciseName: stored[index]?.exerciseName ?? '?',
      ...change,
    });
  });
  return result;
}

function difference(
  type: TrackingType,
  now: readonly MetricsSet[],
  before: readonly MetricsSet[],
): Omit<Comparison, 'exerciseId' | 'exerciseName'> | null {
  if (type === 'reps_weight' || type === 'reps_bodyweight' || type === 'reps_assisted') {
    // Bestes Set wie in `metrics.ts`: Gewicht bzw. Zusatzgewicht, bei Unterstützung weniger, dann Wiederholungen
    const a = bestSet(now, type);
    const b = bestSet(before, type);
    if (!a || !b) return null;
    const weight = tenths(a.weightKg ?? 0) - tenths(b.weightKg ?? 0);
    if (weight !== 0)
      return type === 'reps_assisted'
        ? { direction: weight < 0 ? 'up' : 'down', field: 'assistKg', delta: weight / 10 }
        : change('weightKg', weight / 10);
    return change('reps', (a.reps ?? 0) - (b.reps ?? 0));
  }
  const field: ComparisonField =
    type === 'hold_time'
      ? 'durationSeconds'
      : type === 'interval'
        ? 'rounds'
        : type === 'endurance' || type === 'weight_distance'
          ? now.some((set) => set.distanceMeters) && before.some((set) => set.distanceMeters)
            ? 'distanceMeters'
            : 'durationSeconds'
          : 'reps';
  const max = (sets: readonly MetricsSet[]) =>
    Math.max(
      ...sets.filter((set) => set.setType !== 'warmup').map((set) => Number(set[field] ?? 0)),
      0,
    );
  return change(field, Math.round((max(now) - max(before)) * 10) / 10);
}

function change(
  field: ComparisonField,
  delta: number,
): Omit<Comparison, 'exerciseId' | 'exerciseName'> {
  if (delta === 0) return { direction: 'same' };
  return { direction: delta > 0 ? 'up' : 'down', field, delta };
}

function storedExercises(record: LocalRecord): StoredExercise[] {
  const exercises = record['exercises'];
  return Array.isArray(exercises) ? (exercises as StoredExercise[]) : [];
}

/** Zahlen vom Server kommen bei Dezimalfeldern teils als Text, leere Felder als `null`; hier Zahl oder fehlend. */
function numbers(source: Record<string, unknown>): Record<string, number> {
  const result: Record<string, number> = {};
  for (const field of NUMBER_FIELDS) {
    const value = source[field];
    if (value === null || value === undefined || value === '') continue;
    const number = Number(value);
    if (Number.isFinite(number)) result[field] = number;
  }
  return result;
}

/**
 * Lesen und Bewerten von Ergebnissen (#67) aus der lokalen Tabelle `workout-session`, also auch offline. Bewertung
 * und Notiz gehen über die Warteschlange an die Einheit (FA-RES-03).
 */
@Injectable({ providedIn: 'root' })
export class WorkoutResults {
  private readonly store = inject(LocalStore);

  /** Ergebnis der Einheit, aktuell bei jeder Änderung (auch nach dem Abgleich); `null`, wenn es sie nicht gibt. */
  result(id: string) {
    return this.store.live<SessionResult | null | undefined>(
      async (db) => resultOf(db, id),
      undefined,
    );
  }

  rate(id: string, rating: number | null): Promise<unknown> {
    return this.store.write({
      entity: WORKOUT_SESSION_ENTITY,
      id,
      op: 'UPDATE',
      patch: { rating },
    });
  }

  saveNote(id: string, note: string): Promise<unknown> {
    const trimmed = note.trim();
    return this.store.write({
      entity: WORKOUT_SESSION_ENTITY,
      id,
      op: 'UPDATE',
      patch: { note: trimmed === '' ? null : trimmed },
    });
  }
}

async function resultOf(db: LocalDb, id: string): Promise<SessionResult | null> {
  const record = await db.records(WORKOUT_SESSION_ENTITY).get(id);
  if (!record) return null;
  return sessionResult(record, await db.records(WORKOUT_SESSION_ENTITY).toArray());
}
