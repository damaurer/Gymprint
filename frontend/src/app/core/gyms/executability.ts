/**
 * Regel FR-11 und Ersatz nach FR-16 für die Ausführbarkeit von Übungen je Gym (#85, ADR 0058). Gleich mit
 * `ExecutabilityRules` auf dem Server; beide gegen `docs/formate/ausfuehrbarkeit-fixtures.json` getestet. Neue Regel
 * zuerst als Fall dort.
 *
 * Ausführbar sind gelistete Übungen mit Equipment `bodyweight` oder einer Ergänzung ohne Gerät (`anywhere`), über jedes
 * verfügbare Gerät, dessen Datensatz die Übung kennt, und über jedes verfügbare Gerät mit einer Ergänzung nur für dieses
 * Gym. Ausschlüsse gehen immer vor: mit Gerät fällt nur dieses Gerät weg, ohne Gerät die Übung im ganzen Gym. Eigene
 * offene Meldungen nehmen ihre Geräte heraus (`forViewer`).
 */

export const BODYWEIGHT = 'bodyweight';
export type OverrideKind = 'added' | 'excluded';

export interface ExerciseRef {
  readonly id: string;
  readonly equipment: string;
}

export interface EquipmentRef {
  readonly id: string;
  readonly status: string;
  readonly exerciseIds: readonly string[];
}

export interface OverrideRef {
  readonly exerciseId: string;
  readonly kind: OverrideKind;
  readonly equipmentId: string | null;
}

export interface Executable {
  readonly exerciseId: string;
  /** Geräte, über die die Übung ausführbar ist, sortiert. */
  readonly equipmentIds: readonly string[];
  /** Ohne Gerät ausführbar (Körpergewicht oder Ergänzung ohne Gerät). */
  readonly anywhere: boolean;
}

/** Vergleich wie `String.compareTo` in Java (UTF-16-Einheiten), damit Server und Client gleich sortieren. */
function byCode(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

/** Ausführbare Übungen des Gyms, nach Übungs-ID sortiert. */
export function computeExecutable(
  exercises: readonly ExerciseRef[],
  equipment: readonly EquipmentRef[],
  overrides: readonly OverrideRef[],
): Executable[] {
  const listed = new Set(exercises.map((exercise) => exercise.id));
  const available = new Set<string>();
  const devices = new Map<string, Set<string>>();
  const anywhere = new Set<string>();
  const on = (exerciseId: string) => {
    let set = devices.get(exerciseId);
    if (!set) devices.set(exerciseId, (set = new Set()));
    return set;
  };
  for (const item of equipment) {
    if (item.status !== 'available') continue;
    available.add(item.id);
    for (const exerciseId of item.exerciseIds)
      if (listed.has(exerciseId)) on(exerciseId).add(item.id);
  }
  for (const exercise of exercises)
    if (exercise.equipment === BODYWEIGHT) anywhere.add(exercise.id);
  for (const override of overrides) {
    if (override.kind !== 'added' || !listed.has(override.exerciseId)) continue;
    if (override.equipmentId === null) anywhere.add(override.exerciseId);
    else if (available.has(override.equipmentId)) on(override.exerciseId).add(override.equipmentId);
  }
  const excluded = new Set<string>();
  for (const override of overrides) {
    if (override.kind !== 'excluded') continue;
    if (override.equipmentId === null) excluded.add(override.exerciseId);
    else devices.get(override.exerciseId)?.delete(override.equipmentId);
  }
  const ids = [...new Set([...devices.keys(), ...anywhere])].sort(byCode);
  const result: Executable[] = [];
  for (const id of ids) {
    if (excluded.has(id)) continue;
    const equipmentIds = [...(devices.get(id) ?? [])].sort(byCode);
    const free = anywhere.has(id);
    if (free || equipmentIds.length > 0)
      result.push({ exerciseId: id, equipmentIds, anywhere: free });
  }
  return result;
}

/** Ergebnis für eine Person: Geräte aus ihren offenen Meldungen (Gerät → gemeldeter Status) fallen weg. */
export function forViewer(
  executable: readonly Executable[],
  ownReports: Readonly<Record<string, string>>,
): Executable[] {
  const result: Executable[] = [];
  for (const item of executable) {
    const equipmentIds = item.equipmentIds.filter(
      (id) => (ownReports[id] ?? 'available') === 'available',
    );
    if (item.anywhere || equipmentIds.length > 0) result.push({ ...item, equipmentIds });
  }
  return result;
}

/** Übung für den Ersatz (FR-16): primäre Muskelgruppe ist die erste. */
export interface ReplacementCandidate {
  readonly id: string;
  readonly movementPattern: string;
  readonly muscleGroups: readonly string[];
}

/** Bewegungsmuster ohne Aussage über die Übung; sie zählen nicht als „gleiches Muster“. */
const VAGUE_PATTERNS = new Set(['', 'other', 'mixed']);

/**
 * Rangfolge nach FR-16 (gleich mit `ExecutabilityRules.replacements`): gleiches Bewegungsmuster (2) oder gleiche
 * primäre Muskelgruppe (1), bei Gleichstand mehr gemeinsame Muskelgruppen, dann der Name. Ohne `executable` zählen
 * alle Übungen; mit nur die ausführbaren.
 */
export function rankReplacements<T extends ReplacementCandidate>(
  original: ReplacementCandidate,
  candidates: readonly T[],
  options: {
    readonly exclude?: ReadonlySet<string>;
    readonly executable?: ReadonlySet<string>;
    readonly limit: number;
    readonly name: (candidate: T) => string;
    readonly compare?: (a: string, b: string) => number;
  },
): T[] {
  const pattern = VAGUE_PATTERNS.has(original.movementPattern) ? null : original.movementPattern;
  const primary = original.muscleGroups[0];
  const muscles = new Set(original.muscleGroups);
  const compare = options.compare ?? ((a: string, b: string) => a.localeCompare(b));
  const scored: { candidate: T; score: number; shared: number }[] = [];
  for (const candidate of candidates) {
    if (candidate.id === original.id || options.exclude?.has(candidate.id)) continue;
    if (options.executable && !options.executable.has(candidate.id)) continue;
    const samePattern = pattern !== null && candidate.movementPattern === pattern;
    const samePrimary = primary !== undefined && candidate.muscleGroups[0] === primary;
    if (!samePattern && !samePrimary) continue;
    scored.push({
      candidate,
      score: (samePattern ? 2 : 0) + (samePrimary ? 1 : 0),
      shared: candidate.muscleGroups.filter((muscle) => muscles.has(muscle)).length,
    });
  }
  return scored
    .sort(
      (a, b) =>
        b.score - a.score ||
        b.shared - a.shared ||
        compare(options.name(a.candidate), options.name(b.candidate)),
    )
    .slice(0, options.limit)
    .map((entry) => entry.candidate);
}
