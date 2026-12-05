import type { LocalExportSection } from '../data/user-data-export';
import { EQUIPMENT_SETTING_ENTITY, EXERCISE_SETTING_ENTITY } from './exercise-settings';

/** Felder wie `ExerciseSettingDataContributor.ExerciseSettingRecord`. */
const EXERCISE_FIELDS = [
  'exerciseId',
  'trackingType',
  'params',
  'setCount',
  'restSeconds',
  'source',
  'changedAt',
] as const;

/**
 * Abschnitt `exerciseSettings` der Datenauskunft ohne Server (#71), wie `ExerciseSettingDataContributor`: ohne ID
 * und Feld-Uhren, Geräteeinstellungen mit leerer Liste statt `null`.
 */
export const exerciseSettingsExportSection: LocalExportSection = {
  section: 'exerciseSettings',
  async build(db): Promise<Record<string, unknown[]>> {
    const settings = await db.records(EXERCISE_SETTING_ENTITY).toArray();
    const equipment = await db.records(EQUIPMENT_SETTING_ENTITY).toArray();
    const result: Record<string, unknown[]> = {};
    if (settings.length > 0)
      result['exerciseSetting'] = settings.map((record) =>
        Object.fromEntries(EXERCISE_FIELDS.map((field) => [field, record[field] ?? null])),
      );
    if (equipment.length > 0)
      result['equipmentSetting'] = equipment.map((record) => ({
        exerciseId: record['exerciseId'] ?? null,
        gymId: record['gymId'] ?? null,
        entries: record['entries'] ?? [],
        changedAt: record['changedAt'] ?? null,
      }));
    return result;
  },
};
