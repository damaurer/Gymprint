import { InjectionToken, inject } from '@angular/core';

import { roundTenth } from '../format/weight';
import { WorkoutHistory } from '../workout/workout-history';

/** Ein erfasster Satz aus der Historie, wie ihn der Insight braucht (Werte wie in der Satzvorlage). */
export interface HistorySet {
  readonly weightKg?: number;
  readonly reps?: number;
  readonly durationSeconds?: number;
  readonly distanceMeters?: number;
  readonly rounds?: number;
  readonly warmup?: boolean;
}

/** Eine Einheit mit den Sätzen einer Übung. */
export interface HistorySession {
  /** Ende der Einheit (ISO 8601). */
  readonly finishedAt: string;
  readonly sets: readonly HistorySet[];
}

/**
 * Quelle der lokalen Historie je Übung (FA-CONF-03). Standard sind die lokal gespiegelten Einheiten des Trainings
 * (#65, `WorkoutHistory`); ohne Einheiten zeigt der Konfigurator den Leerzustand.
 */
export interface ExerciseHistorySource {
  /** Einheiten mit dieser Übung, neueste zuerst. */
  sessions(exerciseId: string): Promise<readonly HistorySession[]>;
}

export const EXERCISE_HISTORY = new InjectionToken<ExerciseHistorySource>('EXERCISE_HISTORY', {
  providedIn: 'root',
  factory: () => inject(WorkoutHistory),
});

export type Trend = 'up' | 'same' | 'down';

/** Insight „LETZTES TRAINING“: letzter Satz, bestes Set und Trend als Text. */
export interface ExerciseInsight {
  /** Bester Satz der letzten Einheit. */
  readonly last: HistorySet;
  /** Bestes Set über alle Einheiten (FR-05 bzw. Bestwert der Art). */
  readonly best: HistorySet;
  /** Letzte gegen vorletzte Einheit; fehlt bei nur einer Einheit. */
  readonly trend?: Trend;
}

/**
 * Rechnungen für den Insight. Die gemeinsame Rechenbibliothek (#67) ersetzt diese einfache Fassung; bis dahin hält
 * sie sich an FR-05 (bestes Set: höchstes Gewicht, bei Gleichstand mehr Wiederholungen) und vergleicht für den Trend
 * das Volumen bzw. bei Arten ohne Gewicht Wiederholungen, Zeit oder Strecke der letzten beiden Einheiten.
 */
export interface InsightCalculator {
  insight(sessions: readonly HistorySession[]): ExerciseInsight | null;
}

export const INSIGHT_CALCULATOR = new InjectionToken<InsightCalculator>('INSIGHT_CALCULATOR', {
  providedIn: 'root',
  factory: () => ({ insight: simpleInsight }),
});

/** Vergleich zweier Sätze: Gewicht, dann Wiederholungen, dann Zeit, dann Strecke (FR-05 für Gewicht). */
export function compareSets(a: HistorySet, b: HistorySet): number {
  return (
    (a.weightKg ?? 0) - (b.weightKg ?? 0) ||
    (a.reps ?? 0) - (b.reps ?? 0) ||
    (a.durationSeconds ?? 0) - (b.durationSeconds ?? 0) ||
    (a.distanceMeters ?? 0) - (b.distanceMeters ?? 0)
  );
}

export function bestSet(sets: readonly HistorySet[]): HistorySet | undefined {
  return sets
    .filter((set) => !set.warmup)
    .reduce<HistorySet | undefined>(
      (best, set) => (!best || compareSets(set, best) > 0 ? set : best),
      undefined,
    );
}

/** Umfang einer Einheit: Volumen in kg, ohne Gewicht Wiederholungen, Zeit oder Strecke. */
export function sessionWork(sets: readonly HistorySet[]): number {
  const work = sets.filter((set) => !set.warmup);
  const volume = work.reduce((sum, set) => sum + (set.weightKg ?? 0) * (set.reps ?? 0), 0);
  if (volume > 0) return roundTenth(volume);
  return work.reduce(
    (sum, set) =>
      sum +
      (set.reps ?? 0) * (set.rounds ?? 1) +
      (set.durationSeconds ?? 0) * (set.rounds ?? 1) +
      (set.distanceMeters ?? 0),
    0,
  );
}

export function simpleInsight(sessions: readonly HistorySession[]): ExerciseInsight | null {
  const withSets = sessions.filter((session) => bestSet(session.sets));
  const latest = withSets[0];
  if (!latest) return null;
  const best = bestSet(withSets.flatMap((session) => session.sets))!;
  const previous = withSets[1];
  let trend: Trend | undefined;
  if (previous) {
    const diff = sessionWork(latest.sets) - sessionWork(previous.sets);
    trend = diff > 0 ? 'up' : diff < 0 ? 'down' : 'same';
  }
  return { last: bestSet(latest.sets)!, best, trend };
}
