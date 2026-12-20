/**
 * Trainierte Muskeln einer Einheit für die Körperkarte im Ergebnis (ADR 0121). Je Übung mit mindestens einem
 * Arbeitssatz ist `muscleGroups[0]` die Hauptmuskelgruppe, die übrigen sind mitbeteiligt (wie im Übungsdetail und in
 * den Clips, ADR 0118). Eine Gruppe ist „Hauptmuskel“, sobald eine Übung sie so führt; gezählt werden die Sätze, in
 * denen sie diese Rolle hatte.
 */

/** Rolle einer Muskelgruppe in der Einheit. */
export type MuscleRole = 'primary' | 'secondary';

export interface TrainedMuscle {
  readonly group: string;
  readonly role: MuscleRole;
  /** Arbeitssätze, in denen die Gruppe diese Rolle hatte. */
  readonly sets: number;
}

/** Übung der Einheit mit ihren Muskelgruppen aus der Bibliothek. */
export interface MuscleSource {
  readonly setCount: number;
  readonly muscleGroups: readonly string[];
}

/**
 * Muskelgruppen der Körperkarte in der Reihenfolge der ID-Karte: Wert n im Bild = `BODY_MAP_GROUPS[n - 1]`, 0 =
 * keine. Gleich `tools/koerperkarte/gruppen.json` (aus `tools/animation/render_maps.py`); `shins` gibt es nur im
 * Modell, nicht in der Bibliothek.
 */
export const BODY_MAP_GROUPS = [
  'chest',
  'upper_chest',
  'front_delts',
  'side_delts',
  'rear_delts',
  'biceps',
  'triceps',
  'forearms',
  'lats',
  'traps',
  'upper_back',
  'lower_back',
  'core',
  'obliques',
  'abductors',
  'glutes',
  'hip_flexors',
  'adductors',
  'quads',
  'hamstrings',
  'calves',
  'shins',
  'neck',
] as const;

/** „Ganzkörper“ hat keine Fläche; auf der Karte sind dann alle Gruppen mindestens mitbeteiligt. */
export const FULL_BODY = 'full_body';

/** Hauptmuskeln zuerst, dann nach Sätzen absteigend, bei Gleichstand nach Schlüssel (stabil). */
export function trainedMuscles(exercises: readonly MuscleSource[]): TrainedMuscle[] {
  const primary = new Map<string, number>();
  const secondary = new Map<string, number>();
  for (const exercise of exercises) {
    if (exercise.setCount <= 0) continue;
    exercise.muscleGroups.forEach((group, index) => {
      const target = index === 0 ? primary : secondary;
      target.set(group, (target.get(group) ?? 0) + exercise.setCount);
    });
  }
  const result: TrainedMuscle[] = [...primary].map(([group, sets]) => ({
    group,
    role: 'primary',
    sets,
  }));
  for (const [group, sets] of secondary)
    if (!primary.has(group)) result.push({ group, role: 'secondary', sets });
  return result.sort(
    (a, b) =>
      (a.role === b.role ? 0 : a.role === 'primary' ? -1 : 1) ||
      b.sets - a.sets ||
      (a.group < b.group ? -1 : a.group > b.group ? 1 : 0),
  );
}

/** Hervorhebung je Fläche der Karte; „Ganzkörper“ färbt alle übrigen Flächen als mitbeteiligt. */
export function bodyMapHighlights(
  muscles: readonly TrainedMuscle[],
): ReadonlyMap<string, MuscleRole> {
  const result = new Map<string, MuscleRole>();
  if (muscles.some((muscle) => muscle.group === FULL_BODY))
    for (const group of BODY_MAP_GROUPS) result.set(group, 'secondary');
  for (const muscle of muscles) {
    if (muscle.group === FULL_BODY) continue;
    if (muscle.role === 'primary' || result.get(muscle.group) !== 'primary')
      result.set(muscle.group, muscle.role);
  }
  return result;
}
