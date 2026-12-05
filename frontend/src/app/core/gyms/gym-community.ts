import type { CommunityRule } from '../offline/sync-hooks';
import { GYM_EQUIPMENT_ENTITY } from './equipment';
import { GYM_ENTITY, GYM_PREFERENCE_ENTITY, replaceGymInPreference } from './gym';

/** Name wie `GymExerciseOverrideSyncHandler` (hier eigens, damit die Sync-Hooks den Dienst nicht laden). */
const GYM_EXERCISE_OVERRIDE_ENTITY = 'gym-exercise-override';

/**
 * Offline angelegte Gyms (#82, ADR 0055): Meldet der Server eine Dublette, wählt die Person im Konflikt-Sheet. „Trotzdem
 * anlegen“ sendet die Operation mit `createDespiteDuplicates` erneut; „Vorhandenes Gym übernehmen“ hängt festes Gym,
 * Favoriten und zuletzt genutzte Standorte auf das vorhandene Gym um, im gespeicherten Stand und in den noch nicht
 * gesendeten Änderungen (die bis dahin warten, `ENTITY_DEPENDENCIES`). Geräte, die schon im lokalen Gym stehen (#84),
 * ziehen mit um; nach einer Ablehnung verschwinden sie mit ihren Operationen. Anpassungen der Übungen (#85) tragen das
 * Gym in ihrer abgeleiteten ID und fallen in beiden Fällen weg (das vorhandene Gym hat seine eigenen).
 */
export const gymCommunityRule: CommunityRule = {
  entity: GYM_ENTITY,
  insist: { createDespiteDuplicates: true },
  tables: [GYM_PREFERENCE_ENTITY, GYM_EQUIPMENT_ENTITY, GYM_EXERCISE_OVERRIDE_ENTITY],
  async adopt(db, localId, serverId) {
    const preferences = db.records(GYM_PREFERENCE_ENTITY);
    for (const preference of await preferences.toArray()) {
      const changed = replaceGymInPreference(preference, localId, serverId);
      if (changed) await preferences.put({ ...preference, ...changed });
    }
    const pending = await db.outbox
      .filter((entry) => entry.entity === GYM_PREFERENCE_ENTITY && entry.patch !== undefined)
      .toArray();
    for (const entry of pending) {
      const changed = replaceGymInPreference(entry.patch!, localId, serverId);
      if (changed) await db.outbox.update(entry.seq!, { patch: { ...entry.patch, ...changed } });
    }
    const devices = db.records(GYM_EQUIPMENT_ENTITY);
    const moved = await devices.where('gymId').equals(localId).toArray();
    for (const device of moved) {
      if (serverId) await devices.put({ ...device, gymId: serverId });
      else await devices.delete(device.id);
    }
    const ids = new Set(moved.map((device) => device.id));
    const operations = await db.outbox
      .filter((entry) => entry.entity === GYM_EQUIPMENT_ENTITY && ids.has(entry.id))
      .toArray();
    for (const entry of operations) {
      if (!serverId) await db.outbox.delete(entry.seq!);
      else if (entry.patch?.['gymId'] === localId)
        await db.outbox.update(entry.seq!, { patch: { ...entry.patch, gymId: serverId } });
    }
    const overrides = db.records(GYM_EXERCISE_OVERRIDE_ENTITY);
    const dropped = await overrides.where('gymId').equals(localId).primaryKeys();
    await overrides.bulkDelete(dropped);
    const droppedIds = new Set<string>(dropped);
    const overrideOperations = await db.outbox
      .filter((entry) => entry.entity === GYM_EXERCISE_OVERRIDE_ENTITY && droppedIds.has(entry.id))
      .toArray();
    await db.outbox.bulkDelete(overrideOperations.map((entry) => entry.seq!));
  },
};
