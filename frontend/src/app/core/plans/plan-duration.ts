import type { PlanExercise } from './plan';

/** Startwert der Ausführungszeit je Satz in Sekunden (FR-04), wie `PlanDuration.SECONDS_PER_SET`. */
export const SECONDS_PER_SET = 45;

/**
 * Geschätzte Dauer eines Plans in Sekunden (FR-04, FA-PLAN-06): Summe aller Pausen plus Ausführungszeit je Satz.
 * Hat ein Satz eine Dauer (Halten, Ausdauer, Intervall), zählt sie statt der festen Zeit. Runden wiederholen Ausführung
 * und Pause (Intervall: Arbeits- und Pausenphase je Runde).
 * Muss `PlanDuration.estimate` auf dem Server entsprechen; beide prüfen `src/test/resources/plan/duration-cases.json`.
 */
export function estimatePlanDuration(
  exercises: readonly Pick<PlanExercise, 'sets'>[],
  secondsPerSet: number = SECONDS_PER_SET,
): number {
  let total = 0;
  for (const exercise of exercises) {
    for (const set of exercise.sets) {
      const work = set.durationSeconds ?? secondsPerSet;
      const rounds = set.rounds && set.rounds > 0 ? set.rounds : 1;
      total += (work + (set.restSeconds ?? 0)) * rounds;
    }
  }
  return total;
}
