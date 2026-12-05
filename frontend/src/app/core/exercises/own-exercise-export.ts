import type { LocalExportSection } from '../data/user-data-export';
import { OWN_EXERCISE_ENTITY, toLibraryExercise } from './own-exercise';

/** Felder in der Reihenfolge von `ExerciseDataContributor.ExerciseRecord`. */
export const OWN_EXERCISE_EXPORT_FIELDS = [
  'id',
  'nameDe',
  'nameEn',
  'descriptionDe',
  'descriptionEn',
  'aliases',
  'category',
  'movementPattern',
  'equipment',
  'muscleGroups',
  'difficulty',
  'defaultTrackingType',
  'trackingTypes',
  'unilateral',
  'visibility',
  'reviewStatus',
  // Quellen der Websuche (#75), wie `ExerciseRecord.sourceLinks`; eigene Übungen meist leer
  'sourceLinks',
] as const;

/**
 * Eigene Übungen im Export ohne Server (#52, #56): wie auf dem Server ohne Version und Feld-Uhren, nach ID sortiert
 * (der Primärschlüssel der lokalen Tabelle; der Server sortiert ebenso, damit beide Dateien gleich sind).
 */
export const ownExerciseExportSection: LocalExportSection = {
  section: 'exercises',
  async build(db): Promise<Record<string, unknown[]>> {
    const records = await db.records(OWN_EXERCISE_ENTITY).toArray();
    if (records.length === 0) return {};
    return {
      exercise: records.map((record) => {
        const exercise = toLibraryExercise(record);
        return Object.fromEntries(
          OWN_EXERCISE_EXPORT_FIELDS.map((field) => [field, exercise[field] ?? null]),
        );
      }),
    };
  },
};
