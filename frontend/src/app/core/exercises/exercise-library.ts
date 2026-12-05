/**
 * Übung, wie sie der Gesamtabzug `GET /api/exercises/library` und das Detail `GET /api/exercises/{id}` liefern
 * (`ExerciseDto`, #54, ADR 0029). Normierte Werte stehen als technische Werte (`reps_weight`); die Anzeige übersetzt
 * der Client über `exercises.value.<feld>.<wert>`. `muscleGroups[0]` ist die Hauptmuskelgruppe.
 */
export interface LibraryExercise {
  id: string;
  slug: string;
  nameDe: string;
  nameEn: string;
  nameDeTranslated: boolean;
  descriptionDe: string | null;
  descriptionEn: string | null;
  aliases: string[];
  category: string;
  movementPattern: string;
  equipment: string;
  muscleGroups: string[];
  difficulty: string | null;
  defaultTrackingType: string;
  trackingTypes: string[];
  unilateral: boolean;
  imageUrl: string | null;
  active: boolean;
  origin: ExerciseOrigin;
  /** `private` nur bei eigenen Übungen, die allein ihr Eigentümer sieht (#56). */
  visibility: ExerciseVisibility;
  reviewStatus: ReviewStatus;
  mergedIntoId: string | null;
  source: string | null;
  sourceRef: string | null;
  license: string | null;
  licenseAuthor: string | null;
  /** Webquellen einer Übung vom Trainer (#102, höchstens fünf); fehlt in älteren Spiegeln. */
  sourceLinks?: string[];
  /**
   * Herkunft der Beschreibungen beim Grundbestand (#104); `translated` und `generated` sind vom Trainer und tragen
   * einen Hinweis, bis die Administration sie prüft (`…Reviewed`). Fehlt in älteren Spiegeln.
   */
  descriptionDeOrigin?: DescriptionOrigin | null;
  descriptionEnOrigin?: DescriptionOrigin | null;
  descriptionDeReviewed?: boolean;
  descriptionEnReviewed?: boolean;
  updatedAt: string;
}

export type DescriptionOrigin = 'source' | 'translated' | 'generated' | 'edited';

export type ExerciseOrigin = 'library' | 'member' | 'agent';
export type ExerciseVisibility = 'public' | 'private';
export type ReviewStatus = 'reviewed' | 'unreviewed' | 'rejected' | 'merged';

/** `GET /api/exercises/library-version`: `version` wechselt genau dann, wenn sich eine Übung für alle ändert. */
export interface LibraryVersion {
  version: string;
  dataVersion: string;
  revision: number;
  updatedAt: string;
}

/** `GET /api/exercises/library`. */
export interface LibrarySnapshot {
  version: string;
  dataVersion: string;
  revision: number;
  exercises: LibraryExercise[];
}

/** Stand der Spiegelung in `meta` (Schlüssel `EXERCISE_LIBRARY_META`). */
export interface LibraryMirrorState {
  version: string;
  dataVersion: string;
  /** Zeitpunkt der letzten Prüfung gegen den Server (ISO 8601). */
  checkedAt: string;
  count: number;
}

/** Lokale Tabelle des gespiegelten Gesamtabzugs (Schema-Version 4). */
export const EXERCISE_LIBRARY_TABLE = 'exerciseLibrary';
export const EXERCISE_LIBRARY_META = 'exerciseLibrary';

/** Quelle mit Lizenzen für „Über Gymprint“ (`GET /api/exercises/sources`, E-55). */
export interface ExerciseSource {
  source: string;
  name: string;
  url: string | null;
  license: string;
  exercises: number;
  licenses: { license: string; exercises: number }[];
}

/**
 * Grobe Muskelgruppen für Filter (docs/01 §5: Brust, Rücken, Schultern, Bizeps, Trizeps, Bauch, Beine, Gesäß), je mit
 * den feinen Gruppen, die sie zusammenfassen. Unterarme, Nacken und Ganzkörper gehören zu keiner groben Gruppe und
 * sind über die Suche und die übrigen Filter erreichbar.
 */
export const MUSCLE_FILTERS: Readonly<Record<string, readonly string[]>> = {
  chest: ['chest', 'upper_chest'],
  back: ['lats', 'upper_back', 'traps', 'lower_back'],
  shoulders: ['front_delts', 'side_delts', 'rear_delts'],
  biceps: ['biceps'],
  triceps: ['triceps'],
  abs: ['core', 'obliques', 'hip_flexors'],
  legs: ['quads', 'hamstrings', 'calves', 'adductors', 'abductors'],
  glutes: ['glutes'],
};

/** Normierte Werte in Anzeigereihenfolge (docs/01 §5); gleich mit den Enums im Modul `exercise`. */
export const EQUIPMENT = [
  'barbell',
  'ez_bar',
  'trap_bar',
  'dumbbell',
  'kettlebell',
  'cable',
  'machine',
  'cardio_machine',
  'bodyweight',
  'pull_up_bar',
  'rings',
  'suspension_trainer',
  'band',
  'medicine_ball',
  'exercise_ball',
  'foam_roller',
  'ab_wheel',
  'box',
  'rope',
  'sled',
  'strongman_implement',
  'other',
] as const;

export const DIFFICULTIES = ['beginner', 'intermediate', 'advanced', 'expert'] as const;

/** Feine Muskelgruppen in Anzeigereihenfolge (docs/01 §5, `MuscleGroup`). */
export const MUSCLE_GROUPS = [
  'chest',
  'upper_chest',
  'lats',
  'upper_back',
  'traps',
  'rear_delts',
  'side_delts',
  'front_delts',
  'biceps',
  'triceps',
  'forearms',
  'neck',
  'quads',
  'hamstrings',
  'glutes',
  'calves',
  'adductors',
  'abductors',
  'core',
  'obliques',
  'hip_flexors',
  'lower_back',
  'full_body',
] as const;

/** Bewegungsmuster (docs/01 §5, `MovementPattern`). */
export const MOVEMENT_PATTERNS = [
  'horizontal_press',
  'vertical_press',
  'chest_fly',
  'horizontal_pull',
  'vertical_pull',
  'shoulder_raise',
  'elbow_flexion',
  'elbow_extension',
  'squat',
  'lunge',
  'hinge',
  'knee_extension',
  'knee_flexion',
  'calf_raise',
  'hip_abduction',
  'hip_adduction',
  'carry',
  'rotation',
  'core_flexion',
  'anti_extension',
  'anti_rotation',
  'olympic_lift',
  'jump',
  'sprint',
  'cardio',
  'mobility',
] as const;

/** Erfassungsarten (docs/01 §5a, `TrackingType`). */
export const TRACKING_TYPES = [
  'reps_weight',
  'reps_bodyweight',
  'reps_assisted',
  'hold_time',
  'interval',
  'endurance',
  'weight_distance',
] as const;

export const CATEGORIES = [
  'push',
  'pull',
  'legs',
  'hinge',
  'core',
  'olympic',
  'kettlebell',
  'calisthenics',
  'conditioning',
  'mobility',
] as const;

/** In Suche und Filtern sichtbar wie auf dem Server: aktiv, nicht abgelehnt, nicht zusammengeführt. */
export function isListed(exercise: LibraryExercise): boolean {
  return (
    exercise.active && exercise.reviewStatus !== 'rejected' && exercise.reviewStatus !== 'merged'
  );
}

/**
 * Ziel einer zusammengeführten Übung (#57, FA-EXER-09): folgt `mergedIntoId`, bis eine Übung nicht mehr
 * zusammengeführt ist. Der Server lässt jede zusammengeführte Übung direkt auf das Ziel zeigen; die Schleife schützt
 * nur vor veralteten Spiegeln. Unbekannte IDs bleiben unverändert. Module mit Verweisen auf Übungen (Pläne ab #59)
 * ersetzen damit eine alte ID beim nächsten Abgleich.
 */
export function resolveMergedId(
  id: string,
  byId: ReadonlyMap<string, Pick<LibraryExercise, 'id' | 'mergedIntoId' | 'reviewStatus'>>,
): string {
  let current = id;
  const seen = new Set<string>();
  for (;;) {
    const exercise = byId.get(current);
    if (!exercise || exercise.reviewStatus !== 'merged' || !exercise.mergedIntoId) return current;
    if (seen.has(current)) return current;
    seen.add(current);
    current = exercise.mergedIntoId;
  }
}

/**
 * Textkennzeichen der Herkunft (docs/04 §5.9): „geprüft“, „eigen“ (nur für dich, #56), „ungeprüft“ (Grundbestand),
 * „Mitglieder, ungeprüft“ oder „Trainer, ungeprüft“.
 */
export type OriginBadge = 'reviewed' | 'own' | 'unreviewed' | 'member' | 'agent';

export function originBadge(
  exercise: Pick<LibraryExercise, 'origin' | 'reviewStatus' | 'visibility'>,
): OriginBadge {
  if (exercise.visibility === 'private') return 'own';
  if (exercise.reviewStatus === 'reviewed') return 'reviewed';
  if (exercise.origin === 'member') return 'member';
  if (exercise.origin === 'agent') return 'agent';
  return 'unreviewed';
}
