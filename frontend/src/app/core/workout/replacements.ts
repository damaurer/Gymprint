import { type LibraryExercise, isListed } from '../exercises/exercise-library';

/** Höchstzahl der Vorschläge im Sheet „Ersetzen“; mehr findet die Suche. */
export const MAX_REPLACEMENTS = 8;

/** Bewegungsmuster ohne Aussage über die Übung; sie zählen nicht als „gleiches Muster“. */
const VAGUE_PATTERNS = new Set(['', 'other', 'mixed']);

/**
 * Ersatz für heute (#72, FR-16): Übungen mit gleichem Bewegungsmuster oder gleicher primärer Muskelgruppe (die erste
 * in `muscleGroups`), aus der Bibliothek auf dem Gerät, also auch offline. Vorn steht, was beides teilt, dann das
 * Muster, dann die Muskelgruppe; bei Gleichstand weitere gemeinsame Muskelgruppen, dann der Name. Ausführbarkeit im Gym
 * kommt mit #85 und #86 hinzu.
 */
export function replacementCandidates(
  original: LibraryExercise,
  all: readonly LibraryExercise[],
  exclude: ReadonlySet<string>,
  name: (exercise: LibraryExercise) => string,
): LibraryExercise[] {
  const pattern = VAGUE_PATTERNS.has(original.movementPattern) ? null : original.movementPattern;
  const primary = original.muscleGroups[0];
  const muscles = new Set(original.muscleGroups);
  const scored: { exercise: LibraryExercise; score: number; shared: number }[] = [];
  for (const exercise of all) {
    if (exercise.id === original.id || exclude.has(exercise.id) || !isListed(exercise)) continue;
    const samePattern = pattern !== null && exercise.movementPattern === pattern;
    const samePrimary = primary !== undefined && exercise.muscleGroups[0] === primary;
    if (!samePattern && !samePrimary) continue;
    scored.push({
      exercise,
      score: (samePattern ? 2 : 0) + (samePrimary ? 1 : 0),
      shared: exercise.muscleGroups.filter((muscle) => muscles.has(muscle)).length,
    });
  }
  return scored
    .sort(
      (a, b) =>
        b.score - a.score ||
        b.shared - a.shared ||
        name(a.exercise).localeCompare(name(b.exercise)),
    )
    .slice(0, MAX_REPLACEMENTS)
    .map((entry) => entry.exercise);
}
