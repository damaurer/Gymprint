import type { LocalExerciseUsage } from '../exercises/own-exercise';
import { GYM_EQUIPMENT_ENTITY } from './equipment';

/**
 * Löschschutz für eigene Übungen an Geräten (#84, FA-EXER-06), wie `EquipmentExerciseUsage` auf dem Server: Bereich
 * `gyms` mit den Bezeichnungen der Geräte, die die Übung nennen.
 */
export const equipmentExerciseUsage: LocalExerciseUsage = {
  async uses(db, exerciseId) {
    const names = (await db.records(GYM_EQUIPMENT_ENTITY).toArray())
      .filter((item) => ((item['exerciseIds'] as string[] | undefined) ?? []).includes(exerciseId))
      .map((item) => String(item['name']))
      .sort((a, b) => a.localeCompare(b));
    return names.length === 0 ? [] : [{ area: 'gyms', names: [...new Set(names)] }];
  },
};
