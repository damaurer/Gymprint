import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { LocalDb, LocalRecord } from '../offline/local-db';
import type { SyncFollowUp } from '../offline/sync-hooks';
import { GYM_ENTITY, GYM_PREFERENCE_ENTITY, type Gym } from './gym';

/** Schlüssel in `meta`: Version der Vorlieben, zu der der Spiegel zuletzt nachgeladen wurde. */
export const GYM_MIRROR_KEY = 'gymMirror';

/**
 * Hält den Spiegel der Gyms vollständig (#82, docs/02 §3.7.13, ADR 0055). Änderungen an gespiegelten Gyms kommen über
 * `scopeSince`; ändert sich aber der Umfang (festes Gym, Anbieter, Favoriten, auch von einem anderen Gerät), fehlen
 * die neu hinzugekommenen Gyms, bis sie sich ändern, und herausgefallene blieben liegen. Deshalb lädt das Gerät nach
 * jeder vom Server bestätigten neuen Version der Vorlieben einmal `GET /api/gyms/mirror` und gleicht die Tabelle
 * `gym` ab. Offline angelegte Gyms mit offener Operation bleiben unberührt.
 */
export function gymMirrorFollowUp(): SyncFollowUp {
  const http = inject(HttpClient);
  return {
    async afterSync(db: LocalDb): Promise<void> {
      const preference = await db.records(GYM_PREFERENCE_ENTITY).toCollection().first();
      // Noch nicht bestätigte Änderung: erst nach der Quittung, sonst kennt der Server den neuen Umfang nicht
      if (!preference || preference.version === undefined) return;
      if (
        (await db.outbox
          .where('[entity+id]')
          .equals([GYM_PREFERENCE_ENTITY, preference.id])
          .count()) > 0
      )
        return;
      const seen = (await db.meta.get(GYM_MIRROR_KEY))?.value;
      if (seen === preference.version) return;

      let gyms: Gym[];
      try {
        gyms = (await firstValueFrom(http.get<{ gyms: Gym[] }>('/api/gyms/mirror'))).gyms;
      } catch {
        // Beim nächsten Abgleich erneut; der bisherige Spiegel bleibt lesbar.
        return;
      }
      const table = db.records(GYM_ENTITY);
      await db.transaction('rw', table, db.outbox, db.meta, async () => {
        const waiting = new Set(
          (await db.outbox.filter((entry) => entry.entity === GYM_ENTITY).toArray()).map(
            (entry) => entry.id,
          ),
        );
        const ids = new Set(gyms.map((gym) => gym.id));
        for (const gym of gyms) {
          if (!waiting.has(gym.id)) await table.put({ ...gym, fieldClock: {} } as LocalRecord);
        }
        for (const local of await table.toArray()) {
          if (!ids.has(local.id) && !waiting.has(local.id)) await table.delete(local.id);
        }
        await db.meta.put({ key: GYM_MIRROR_KEY, value: preference.version });
      });
    },
  };
}
