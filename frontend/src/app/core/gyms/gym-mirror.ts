import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { LocalDb, LocalRecord } from '../offline/local-db';
import type { SyncFollowUp } from '../offline/sync-hooks';
import {
  GYM_ENTITY,
  GYM_MEMBER_ENTITY,
  GYM_PREFERENCE_ENTITY,
  type Gym,
  isSharedWithMe,
} from './gym';
import { ENDED_HOMEGYMS_KEY, type EndedHomegym, endedHomegym } from './homegym';

/** Schlüssel in `meta`: Stand des Umfangs (Vorlieben und Mitnutzungen), zu dem der Spiegel zuletzt nachgeladen wurde. */
export const GYM_MIRROR_KEY = 'gymMirror';

/** Tabelle der Gym-Geräte (`EquipmentStore`); hier nur, um die Kopie eines beendeten Homegyms festzuhalten. */
const GYM_EQUIPMENT_ENTITY = 'gym-equipment';

/**
 * Hält den Spiegel der Gyms vollständig (#82, docs/02 §3.7.13, ADR 0055). Änderungen an gespiegelten Gyms kommen über
 * `scopeSince`; ändert sich aber der Umfang (festes Gym, Anbieter, Favoriten, auch von einem anderen Gerät, oder eine
 * Mitnutzung eines Homegyms beginnt oder endet, #89), fehlen die neu hinzugekommenen Gyms, bis sie sich ändern, und
 * herausgefallene blieben liegen. Deshalb lädt das Gerät nach jeder vom Server bestätigten neuen Version der Vorlieben
 * oder der Mitnutzungen einmal `GET /api/gyms/mirror` und gleicht die Tabelle `gym` ab. Offline angelegte Gyms mit
 * offener Operation bleiben unberührt.
 *
 * Fällt dabei ein mitgenutztes Homegym heraus (Zugriff beendet oder Homegym gelöscht, FA-GYM-18c), hält das Gerät
 * seinen zuletzt gespiegelten Stand samt Geräten unter `ENDED_HOMEGYMS_KEY` fest: Der Server hat den Zugriff schon
 * beendet, eine Kopie kann nur hier entstehen.
 */
export function gymMirrorFollowUp(): SyncFollowUp {
  const http = inject(HttpClient);
  return {
    async afterSync(db: LocalDb): Promise<void> {
      const preference = await db.records(GYM_PREFERENCE_ENTITY).toCollection().first();
      // Noch nicht bestätigte Änderung: erst nach der Quittung, sonst kennt der Server den neuen Umfang nicht
      if (preference && preference.version === undefined) return;
      const waiting = await db.outbox
        .filter(
          (entry) =>
            (entry.entity === GYM_PREFERENCE_ENTITY && entry.id === preference?.id) ||
            entry.entity === GYM_MEMBER_ENTITY,
        )
        .count();
      if (waiting > 0) return;
      const members = await db.records(GYM_MEMBER_ENTITY).toArray();
      const scope = mirrorKey(preference?.version, members);
      const seen = (await db.meta.get(GYM_MIRROR_KEY))?.value;
      if (seen === scope) return;
      // Ohne Vorlieben und Mitnutzungen gibt es nur eigene Gyms; die kennt das Gerät aus der Erstbefüllung
      if (seen === undefined && !preference && members.length === 0) return;

      let gyms: Gym[];
      try {
        gyms = (await firstValueFrom(http.get<{ gyms: Gym[] }>('/api/gyms/mirror'))).gyms;
      } catch {
        // Beim nächsten Abgleich erneut; der bisherige Spiegel bleibt lesbar.
        return;
      }
      const table = db.records(GYM_ENTITY);
      const equipment = db.records(GYM_EQUIPMENT_ENTITY);
      await db.transaction('rw', [table, equipment, db.outbox, db.meta], async () => {
        const pending = new Set(
          (await db.outbox.filter((entry) => entry.entity === GYM_ENTITY).toArray()).map(
            (entry) => entry.id,
          ),
        );
        const ids = new Set(gyms.map((gym) => gym.id));
        for (const gym of gyms) {
          if (!pending.has(gym.id)) await table.put({ ...gym, fieldClock: {} } as LocalRecord);
        }
        const ended: EndedHomegym[] = [];
        const endedAt = new Date().toISOString();
        for (const local of await table.toArray()) {
          if (ids.has(local.id) || pending.has(local.id)) continue;
          const gym = local as unknown as Gym;
          if (isSharedWithMe(gym)) {
            const items = await equipment.where('gymId').equals(gym.id).toArray();
            ended.push(endedHomegym(gym, items, endedAt));
            await equipment.where('gymId').equals(gym.id).delete();
          }
          await table.delete(local.id);
        }
        if (ended.length > 0) {
          const before = ((await db.meta.get(ENDED_HOMEGYMS_KEY))?.value ?? []) as EndedHomegym[];
          const kept = before.filter((item) => !ended.some((next) => next.gymId === item.gymId));
          await db.meta.put({ key: ENDED_HOMEGYMS_KEY, value: [...kept, ...ended] });
        }
        await db.meta.put({ key: GYM_MIRROR_KEY, value: scope });
      });
    },
  };
}

/** Stand des Umfangs: Version der Vorlieben und jede Mitnutzung mit ihrer Version. */
function mirrorKey(version: number | undefined, members: readonly LocalRecord[]): string {
  const memberships = members
    .map((member) => `${member.id}:${member.version ?? ''}`)
    .sort()
    .join(',');
  return `${version ?? ''}|${memberships}`;
}
