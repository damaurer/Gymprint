import { Injectable, type Signal, inject } from '@angular/core';

import type { IntensityUnit } from '../plans/plan';
import type { TrackingType } from '../plans/set-fields';
import type { LocalRecord } from '../offline/local-db';
import { LocalStore } from '../offline/local-store.service';
import { type MetricsTotals, exerciseSummary, totals } from '../workout/metrics';
import {
  type SetMark,
  type SetType,
  type SetValues,
  WORKOUT_SESSION_ENTITY,
  pickValues,
  valueFields,
} from '../workout/workout';
import {
  type ExerciseResult,
  type SessionResult,
  metricsExercises,
  serverMetrics,
  sessionResult,
} from '../workout/workout-result';

/** Sätze abgeschlossener Einheiten im Sync-Protokoll (`LoggedSetSyncHandler.ENTITY`); lokal in ihrer Einheit. */
export const LOGGED_SET_ENTITY = 'logged-set';

/** Höchstens so viele Übungen zeigt die aufgeklappte Vorschau eines Eintrags (Artboard `Historie`). */
export const PREVIEW_EXERCISES = 2;

/** Ein Satz einer Einheit in der Historie, mit allem, was die Korrektur braucht. */
export interface HistorySet {
  readonly id: string;
  readonly values: SetValues;
  readonly setType: SetType;
  readonly side?: string;
  readonly effort?: number;
  readonly note?: string;
  readonly intensityUnit?: IntensityUnit;
  readonly completedAt?: string;
}

/** Übung einer Einheit in der Historie: Kennzahlen wie im Ergebnis (#67/#68), dazu alle Sätze und ihr Status (#72). */
export interface HistoryExercise extends ExerciseResult {
  /** ID der Übung in der Einheit (`SessionExercise`), Ziel neuer Sätze. */
  readonly id: string;
  readonly status: 'skipped' | 'replaced' | 'added' | null;
  readonly skipReason?: string;
  readonly replacedExerciseName?: string;
  readonly sets: readonly HistorySet[];
}

/** Eintrag der Liste (FA-HIST-01): Datum, Planname, Kennzahlen nach Erfassungsart (FR-25) und eine kurze Vorschau. */
export interface HistoryEntry {
  readonly id: string;
  readonly startedAt: string;
  readonly endedAt: string;
  readonly planName: string | null;
  readonly totals: MetricsTotals;
  /** Die ersten Übungen mit Sätzen für die aufgeklappte Vorschau. */
  readonly preview: readonly HistoryExercise[];
}

/** Einträge eines Kalendermonats (Ortszeit), neueste zuerst. */
export interface HistoryMonth {
  /** „2026-11“ */
  readonly key: string;
  readonly entries: readonly HistoryEntry[];
}

/** Detail einer Einheit (FA-HIST-02): Ergebnis wie nach dem Training und je Übung alle Sätze. */
export interface HistoryDetail {
  readonly result: SessionResult;
  readonly exercises: readonly HistoryExercise[];
  readonly gymId: string | null;
  readonly endCorrected: boolean;
}

interface StoredExercise {
  readonly id?: string;
  readonly exerciseName?: string;
  readonly trackingType?: string;
  readonly status?: string | null;
  readonly skipReason?: string | null;
  readonly replacedExerciseName?: string | null;
  readonly sets?: readonly Record<string, unknown>[] | null;
}

const VALUE_FIELDS = [
  'weightKg',
  'reps',
  'durationSeconds',
  'distanceMeters',
  'rounds',
  'intensityValue',
  'inclinePercent',
  'calories',
  'heartRate',
] as const;

/** Einträge neueste zuerst; Kennzahlen vom Server, solange keine lokale Korrektur aussteht, sonst im Gerät gerechnet. */
export function historyEntries(records: readonly LocalRecord[]): HistoryEntry[] {
  return [...records]
    .filter((record) => typeof record['startedAt'] === 'string')
    .sort(
      (a, b) =>
        Date.parse(String(b['startedAt'])) - Date.parse(String(a['startedAt'])) ||
        (a.id < b.id ? 1 : -1),
    )
    .map((record) => ({
      id: record.id,
      startedAt: String(record['startedAt']),
      endedAt: String(record['endedAt']),
      planName: typeof record['planName'] === 'string' ? record['planName'] : null,
      totals: sessionTotals(record),
      preview: historyExercises(record)
        .filter((exercise) => exercise.sets.length > 0)
        .slice(0, PREVIEW_EXERCISES),
    }));
}

/** Monatsüberschriften der Liste (Ortszeit des Geräts). */
export function historyMonths(entries: readonly HistoryEntry[]): HistoryMonth[] {
  const months: { key: string; entries: HistoryEntry[] }[] = [];
  for (const entry of entries) {
    const date = new Date(entry.startedAt);
    const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
    const last = months.at(-1);
    if (last?.key === key) last.entries.push(entry);
    else months.push({ key, entries: [entry] });
  }
  return months;
}

/** Detail einer Einheit; `all` für Bestleistungen und Vergleich, solange der Server noch nicht gerechnet hat. */
export function historyDetail(record: LocalRecord, all: readonly LocalRecord[]): HistoryDetail {
  return {
    result: sessionResult(record, all),
    exercises: historyExercises(record),
    gymId: typeof record['gymId'] === 'string' ? record['gymId'] : null,
    endCorrected: record['endCorrected'] === true,
  };
}

/** Übungen mit allen Sätzen in der Reihenfolge der Einheit, Kennzahlen je Erfassungsart wie im Ergebnis. */
export function historyExercises(record: LocalRecord): HistoryExercise[] {
  const stored = Array.isArray(record['exercises'])
    ? (record['exercises'] as StoredExercise[])
    : [];
  const metrics = metricsExercises(record);
  return stored.map((exercise, index) => {
    const trackingType = (exercise.trackingType ?? 'reps_weight') as TrackingType;
    const sets = metrics[index]?.sets ?? [];
    const summary = exerciseSummary(trackingType, sets);
    const best = sets.find((set) => set.id === summary.bestSetId);
    const status = exercise.status;
    return {
      id: String(exercise.id ?? ''),
      exerciseId: metrics[index]?.key ?? '',
      exerciseName: exercise.exerciseName ?? '?',
      trackingType,
      summary,
      ...(best ? { bestSet: best } : {}),
      status: status === 'skipped' || status === 'replaced' || status === 'added' ? status : null,
      ...(exercise.skipReason ? { skipReason: exercise.skipReason } : {}),
      ...(exercise.replacedExerciseName
        ? { replacedExerciseName: exercise.replacedExerciseName }
        : {}),
      sets: [...(exercise.sets ?? [])]
        .sort((a, b) => Number(a['position'] ?? 0) - Number(b['position'] ?? 0))
        .map(historySet),
    };
  });
}

function historySet(set: Record<string, unknown>): HistorySet {
  const values: Record<string, number> = {};
  for (const field of VALUE_FIELDS) {
    const value = set[field];
    if (value === null || value === undefined || value === '') continue;
    const number = Number(value);
    if (Number.isFinite(number)) values[field] = number;
  }
  const effort =
    set['effort'] === null || set['effort'] === undefined ? NaN : Number(set['effort']);
  return {
    id: String(set['id']),
    values,
    setType: (typeof set['setType'] === 'string' ? set['setType'] : 'normal') as SetType,
    ...(typeof set['side'] === 'string' ? { side: set['side'] } : {}),
    ...(Number.isFinite(effort) ? { effort } : {}),
    ...(typeof set['note'] === 'string' && set['note'] !== '' ? { note: set['note'] } : {}),
    ...(typeof set['completedAt'] === 'string' ? { completedAt: set['completedAt'] } : {}),
    ...(typeof set['intensityUnit'] === 'string'
      ? { intensityUnit: set['intensityUnit'] as IntensityUnit }
      : {}),
  };
}

export function sessionTotals(record: LocalRecord): MetricsTotals {
  if (!serverMetrics(record))
    return totals(String(record['startedAt']), String(record['endedAt']), metricsExercises(record));
  const number = (field: string) => Number(record[field] ?? 0);
  return {
    durationSeconds: number('durationSeconds'),
    activeSeconds: number('activeSeconds'),
    pauseSeconds: number('pauseSeconds'),
    setCount: number('setCount'),
    volumeKg: number('volumeKg'),
    workSeconds: number('workSeconds'),
    distanceMeters: number('distanceMeters'),
    planFulfillmentPercent:
      record['planFulfillmentPercent'] === null || record['planFulfillmentPercent'] === undefined
        ? null
        : Number(record['planFulfillmentPercent']),
  };
}

/**
 * Felder eines korrigierten Satzes für `logged-set` (#75): Werte der Erfassungsart, Satzart, Anstrengung und Notiz;
 * nur, was sich geändert hat (je Feld „neuester gewinnt“). Entfernte Anstrengung bzw. Notiz gehen als `null`.
 * Eine neue Intensität ohne bisherige Einheit bekommt `intensityUnit` (vorgegeben, sonst „Stufe“).
 */
export function setPatch(
  type: TrackingType,
  before: HistorySet | null,
  values: SetValues,
  mark: SetMark,
  intensityUnit?: IntensityUnit,
): Record<string, unknown> {
  const patch: Record<string, unknown> = {};
  const old: Record<string, unknown> = before
    ? {
        ...before.values,
        setType: before.setType,
        effort: before.effort,
        note: before.note,
      }
    : {};
  const next: Record<string, unknown> = {
    setType: mark.setType ?? 'normal',
    effort: mark.effort,
    note: mark.note?.trim() ? mark.note.trim() : undefined,
  };
  for (const field of valueFields(type)) {
    const value = values[field];
    if (value !== undefined) next[field] = value;
  }
  for (const [field, value] of Object.entries(next)) {
    if (value === old[field]) continue;
    if (value === undefined && old[field] === undefined) continue;
    patch[field] = value ?? null;
  }
  // Intensität nur mit Einheit, sonst lehnt der Server den Satz ab; nachgetragen gilt die bisherige bzw. „Stufe“
  if (typeof patch['intensityValue'] === 'number' && !before?.intensityUnit)
    patch['intensityUnit'] = intensityUnit ?? 'level';
  return patch;
}

/**
 * Historie aus den lokalen Einheiten (#75, docs/02 §3.4): Liste, Detail und Korrekturen, auch offline. Korrekturen
 * gehen über die Warteschlange: Sätze einzeln (`logged-set`, „neuester gewinnt“ je Satz und Feld), Ende und Löschen
 * an der Einheit. Der Server rechnet danach Kennzahlen und Bestleistungen neu und meldet `SessionCorrected` bzw.
 * `SessionDeleted` (#64).
 */
@Injectable({ providedIn: 'root' })
export class SessionHistory {
  private readonly store = inject(LocalStore);

  /**
   * Alle Einheiten der lokalen Kopie, live; `undefined`, bis sie gelesen ist. Liste und Detail rechnen daraus mit
   * `historyEntries` bzw. `historyDetail`, damit ein Wechsel der Einheit ohne neue Abfrage geht.
   */
  records(): Signal<LocalRecord[] | undefined> {
    return this.store.live<LocalRecord[] | undefined>(
      (db) => db.records(WORKOUT_SESSION_ENTITY).toArray(),
      undefined,
    );
  }

  /** Letztes Satzende der Einheit, als Vorschlag für ein vergessenes Ende (FA-RES-01). */
  lastSetEnd(detail: HistoryDetail): string | null {
    let latest: string | null = null;
    for (const exercise of detail.exercises)
      for (const set of exercise.sets)
        if (set.completedAt && (!latest || Date.parse(set.completedAt) > Date.parse(latest)))
          latest = set.completedAt;
    return latest;
  }

  correctSet(
    sessionId: string,
    type: TrackingType,
    set: HistorySet,
    values: SetValues,
    mark: SetMark,
  ): Promise<unknown> {
    const patch = setPatch(type, set, values, mark);
    if (Object.keys(patch).length === 0) return Promise.resolve(null);
    return this.store.write({
      entity: LOGGED_SET_ENTITY,
      id: set.id,
      op: 'UPDATE',
      patch,
      parentId: sessionId,
    });
  }

  /** Neuer Satz am Ende der Übung; Positionen vergibt der Server (nach dem letzten Satz). */
  addSet(
    sessionId: string,
    exercise: Pick<HistoryExercise, 'id' | 'trackingType'>,
    values: SetValues,
    mark: SetMark,
    intensityUnit?: IntensityUnit,
  ): Promise<unknown> {
    const patch = setPatch(exercise.trackingType, null, values, mark, intensityUnit);
    for (const [field, value] of Object.entries(patch)) if (value === null) delete patch[field];
    return this.store.write({
      entity: LOGGED_SET_ENTITY,
      id: crypto.randomUUID(),
      op: 'CREATE',
      patch: { sessionExerciseId: exercise.id, ...patch, inputMethod: 'tap' },
      parentId: sessionId,
    });
  }

  deleteSet(sessionId: string, setId: string): Promise<unknown> {
    return this.store.write({
      entity: LOGGED_SET_ENTITY,
      id: setId,
      op: 'DELETE',
      parentId: sessionId,
    });
  }

  /** Ende korrigieren (FA-WORK-11 nachträglich); nicht vor dem Start. */
  correctEnd(sessionId: string, startedAt: string, endedAt: string): Promise<unknown> {
    if (Date.parse(endedAt) < Date.parse(startedAt)) return Promise.reject(new RangeError('end'));
    return this.store.write({
      entity: WORKOUT_SESSION_ENTITY,
      id: sessionId,
      op: 'UPDATE',
      patch: { endedAt, endCorrected: true },
    });
  }

  remove(sessionId: string): Promise<unknown> {
    return this.store.write({ entity: WORKOUT_SESSION_ENTITY, id: sessionId, op: 'DELETE' });
  }
}

/** Werte eines Satzes als Vorbelegung (z. B. für einen neuen Satz nach dem letzten). */
export function valuesOf(set: HistorySet | undefined): SetValues {
  return set ? pickValues(set.values) : {};
}
