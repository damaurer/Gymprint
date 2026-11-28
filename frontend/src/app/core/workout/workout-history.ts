import { Injectable, inject } from '@angular/core';

import type {
  ExerciseHistorySource,
  HistorySession,
  HistorySet,
} from '../history/exercise-insight';
import type { LocalDb, LocalRecord } from '../offline/local-db';
import { LocalStore } from '../offline/local-store.service';
import type { Bests } from './metrics';
import { WORKOUT_SESSION_ENTITY, type SetValues } from './workout';
import { bestsBefore, sessionCountsBefore } from './workout-result';

/** Satz einer gespeicherten Einheit, wie ihn Server und Gerät im Feld `exercises` führen. */
interface StoredSet extends SetValues {
  readonly setType?: string;
  readonly position?: number;
}

interface StoredExercise {
  readonly exerciseId?: string;
  readonly sets?: readonly StoredSet[];
}

/**
 * Lokale Historie aus den gespiegelten Einheiten (`workout-session`, #64/#65): letzte Werte für die Vorbelegung
 * (FR-26) und den Insight im Konfigurator (FA-CONF-03). Liest nur die lokale Tabelle, funktioniert also offline.
 */
@Injectable({ providedIn: 'root' })
export class WorkoutHistory implements ExerciseHistorySource {
  private readonly store = inject(LocalStore);

  async sessions(exerciseId: string): Promise<readonly HistorySession[]> {
    return sessionsWith(await this.store.database(), exerciseId);
  }

  /**
   * Bisherige Bestwerte aus Einheiten, die vor `before` begonnen haben (#67), damit das Training eine neue
   * Bestleistung beim Satzabschluss sofort hervorheben kann (FA-RES-04). Nur lokal, also auch offline.
   */
  async bestsBefore(before: string): Promise<Map<string, Bests>> {
    const db = await this.store.database();
    return bestsBefore(await db.records(WORKOUT_SESSION_ENTITY).toArray(), before);
  }

  /** Frühere Einheiten je Übung vor `before` (Mitteilung an Kontrahenten ab zwei, #118). Nur lokal. */
  async sessionCountsBefore(before: string): Promise<Map<string, number>> {
    const db = await this.store.database();
    return sessionCountsBefore(await db.records(WORKOUT_SESSION_ENTITY).toArray(), before);
  }

  /**
   * Zuletzt erreichte Werte je Satz für mehrere Übungen (ohne Aufwärmsätze), aus der jüngsten Einheit mit der
   * jeweiligen Übung. Fehlt eine Übung in der Historie, fehlt ihr Eintrag.
   */
  async lastValues(exerciseIds: readonly string[]): Promise<Map<string, SetValues[]>> {
    const db = await this.store.database();
    const wanted = new Set(exerciseIds);
    const result = new Map<string, SetValues[]>();
    for (const record of await latestFirst(db)) {
      for (const exercise of exercisesOf(record)) {
        const id = exercise.exerciseId;
        if (!id || !wanted.has(id) || result.has(id)) continue;
        const sets = (exercise.sets ?? []).filter((set) => set.setType !== 'warmup');
        if (sets.length > 0) result.set(id, sets.map(values));
      }
      if (result.size === wanted.size) break;
    }
    return result;
  }
}

/** Einheiten mit dieser Übung, neueste zuerst; mehrfach trainierte Übungen zählen mit allen Sätzen. */
export async function sessionsWith(db: LocalDb, exerciseId: string): Promise<HistorySession[]> {
  const sessions: HistorySession[] = [];
  for (const record of await latestFirst(db)) {
    const sets = exercisesOf(record)
      .filter((exercise) => exercise.exerciseId === exerciseId)
      .flatMap((exercise) => exercise.sets ?? []);
    if (sets.length === 0) continue;
    sessions.push({
      finishedAt: String(record['endedAt']),
      sets: sets.map((set): HistorySet => ({
        ...values(set),
        warmup: set.setType === 'warmup' || undefined,
      })),
    });
  }
  return sessions;
}

async function latestFirst(db: LocalDb): Promise<LocalRecord[]> {
  return db.records(WORKOUT_SESSION_ENTITY).orderBy('endedAt').reverse().toArray();
}

function exercisesOf(record: LocalRecord): StoredExercise[] {
  const exercises = record['exercises'];
  return Array.isArray(exercises) ? (exercises as StoredExercise[]) : [];
}

/** Zahlen vom Server kommen bei Dezimalfeldern teils als Text; hier immer als Zahl. */
function values(set: StoredSet): SetValues {
  const result: Record<string, number> = {};
  for (const field of [
    'weightKg',
    'reps',
    'durationSeconds',
    'distanceMeters',
    'rounds',
    'intensityValue',
  ] as const) {
    const value = set[field] as unknown;
    if (value === null || value === undefined || value === '') continue;
    const number = Number(value);
    if (Number.isFinite(number)) result[field] = number;
  }
  return result;
}
