import { rankReplacements } from '../gyms/executability';
import { type LibraryExercise, isListed } from '../exercises/exercise-library';

/** Höchstzahl der Vorschläge im Sheet „Ersetzen“; mehr findet die Suche. */
export const MAX_REPLACEMENTS = 8;

/**
 * Ersatz für heute (#72, FR-16): Übungen mit gleichem Bewegungsmuster oder gleicher primärer Muskelgruppe (die erste
 * in `muscleGroups`), aus der Bibliothek auf dem Gerät, also auch offline. Vorn steht, was beides teilt, dann das
 * Muster, dann die Muskelgruppe; bei Gleichstand weitere gemeinsame Muskelgruppen, dann der Name (Rangfolge aus
 * `rankReplacements`, #85). Mit `executable` (im Gym ausführbare Übungen, #85) stehen diese zuerst, die übrigen danach.
 */
export function replacementCandidates(
  original: LibraryExercise,
  all: readonly LibraryExercise[],
  exclude: ReadonlySet<string>,
  name: (exercise: LibraryExercise) => string,
  executable?: ReadonlySet<string>,
): LibraryExercise[] {
  const listed = all.filter(isListed);
  const options = { exclude, limit: MAX_REPLACEMENTS, name };
  if (!executable) return rankReplacements(original, listed, options);
  const first = rankReplacements(original, listed, { ...options, executable });
  const rest = rankReplacements(
    original,
    listed.filter((exercise) => !executable.has(exercise.id)),
    { ...options, limit: MAX_REPLACEMENTS - first.length },
  );
  return [...first, ...rest];
}
