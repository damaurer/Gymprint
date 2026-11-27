import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import type { ShareExpiry } from '../plans/shared-plan';
import { createShareToken, hashShareToken } from '../plans/shared-plan';
import { toEquipmentModel } from './equipment';
import { EquipmentStore } from './equipment.service';
import { GYM_ENTITY, GYM_MEMBER_ENTITY, GYM_SHARE_ENTITY, type GymAccess } from './gym';
import { GymStore } from './gym.service';
import {
  ENDED_HOMEGYMS_KEY,
  type EndedHomegym,
  type GymShareLink,
  type GymSharePermission,
  type HomegymPreview,
  toGymShareLink,
} from './homegym';

const DAY_MS = 24 * 60 * 60 * 1000;

/** Tabelle der Gym-Geräte (`EquipmentStore`). */
const GYM_EQUIPMENT_ENTITY = 'gym-equipment';

/** Ergebnis von `create`: der Link mit Token, den nur dieses Gerät kennt. */
export interface CreatedGymShare {
  readonly id: string;
  readonly token: string;
}

/**
 * Homegyms teilen und mitnutzen (#89, FA-GYM-18a bis FA-GYM-18c, ADR 0062). Links entstehen wie bei Plänen offline
 * über `LocalStore.write` (Entität `gym-share`, Token auf dem Gerät, an den Server nur sein SHA-256) und funktionieren
 * für andere erst nach dem Abgleich. Vorschau, Mitnutzen, die Anzahl der Mitnutzenden und „Zugriff für alle beenden“
 * gehen nur online. „Nicht mehr mitnutzen“ geht über die Warteschlange (`gym-member` löschen).
 *
 * Endet eine Mitnutzung von außen, hält `gymMirrorFollowUp` den letzten Stand fest; hier entsteht daraus auf Wunsch
 * ein eigenes Homegym als Kopie.
 */
@Injectable({ providedIn: 'root' })
export class HomegymShareService {
  private readonly store = inject(LocalStore);
  private readonly http = inject(HttpClient);
  private readonly sync = inject(SyncService);
  private readonly gyms = inject(GymStore);
  private readonly equipment = inject(EquipmentStore);
  private readonly now = inject(LOCAL_NOW);

  /** Eigene Links aller Homegyms, neueste zuerst. */
  readonly links = this.store.live<GymShareLink[]>(
    async (db) =>
      (await db.records(GYM_SHARE_ENTITY).toArray())
        .map(toGymShareLink)
        .sort((a, b) => (b.createdAt ?? '￿').localeCompare(a.createdAt ?? '￿')),
    [],
  );

  /** Homegyms, deren Mitnutzung endete, mit dem zuletzt gespiegelten Stand (FA-GYM-18c). */
  readonly ended = this.store.live<EndedHomegym[]>(
    async (db) => ((await db.meta.get(ENDED_HOMEGYMS_KEY))?.value ?? []) as EndedHomegym[],
    [],
  );

  linksFor(gymId: string): GymShareLink[] {
    return this.links().filter((link) => link.gymId === gymId);
  }

  /** Erzeugt einen Link, auch offline; das Token verlässt das Gerät nur im Link selbst. */
  async create(
    gymId: string,
    options: { permission: GymSharePermission; expiry: ShareExpiry },
  ): Promise<CreatedGymShare> {
    const token = createShareToken();
    const id = crypto.randomUUID();
    await this.store.write({
      entity: GYM_SHARE_ENTITY,
      id,
      op: 'CREATE',
      patch: {
        gymId,
        tokenHash: await hashShareToken(token),
        permission: options.permission,
        expiresAt:
          options.expiry === null
            ? null
            : new Date(this.now().getTime() + options.expiry * DAY_MS).toISOString(),
        revoked: false,
      },
    });
    return { id, token };
  }

  /** Widerruft einen Link endgültig, auch offline. */
  async revoke(id: string): Promise<void> {
    await this.store.write({
      entity: GYM_SHARE_ENTITY,
      id,
      op: 'UPDATE',
      patch: { revoked: true },
    });
  }

  /** Anzahl der Mitnutzenden (nur online, nur der Eigentümer). */
  async memberCount(gymId: string): Promise<number> {
    const result = await firstValueFrom(
      this.http.get<{ members: number }>(`/api/gyms/${encodeURIComponent(gymId)}/sharing`),
    );
    return result.members;
  }

  /** „Zugriff für alle beenden“: widerruft alle Links und entfernt alle Mitnutzenden (nur online). */
  async endAll(gymId: string): Promise<void> {
    await firstValueFrom(
      this.http.post<{ members: number }>(`/api/gyms/${encodeURIComponent(gymId)}/sharing/end`, {}),
    );
    await this.sync.sync();
  }

  /** Vorschau; unbekannte, abgelaufene und widerrufene Links ergeben 404 (`error.gym.shareUnavailable`). */
  preview(token: string): Promise<HomegymPreview> {
    return firstValueFrom(this.http.post<HomegymPreview>('/api/gym-shares/preview', { token }));
  }

  /** Mitnutzen; wartet, bis das Homegym über den Abgleich auf dem Gerät ist. */
  async join(token: string): Promise<{ gymId: string; access: GymAccess }> {
    const result = await firstValueFrom(
      this.http.post<{ gymId: string; access: GymAccess }>('/api/gym-shares/join', { token }),
    );
    await this.sync.sync();
    return result;
  }

  /**
   * „Nicht mehr mitnutzen“: löscht die Mitgliedschaft über die Warteschlange und das Homegym samt Geräten sofort auf
   * diesem Gerät (keine Kopie, die Person hat es selbst beendet). Ein festes Gym wird zurückgesetzt.
   */
  async leave(gymId: string): Promise<void> {
    const db = await this.store.database();
    const member = await db.records(GYM_MEMBER_ENTITY).where('gymId').equals(gymId).first();
    if (member) await this.store.write({ entity: GYM_MEMBER_ENTITY, id: member.id, op: 'DELETE' });
    if (this.gyms.homeGymId() === gymId) await this.gyms.setHomeGym(null);
    const gymTable = db.records(GYM_ENTITY);
    const equipmentTable = db.records(GYM_EQUIPMENT_ENTITY);
    await db.transaction('rw', gymTable, equipmentTable, async () => {
      await equipmentTable.where('gymId').equals(gymId).delete();
      await gymTable.delete(gymId);
    });
    void this.sync.sync();
  }

  /**
   * „Eigenes Homegym als Kopie anlegen“: neues Homegym mit Name und Geräten des letzten Stands; abweichende Gewichte
   * gehen mit, sonst gelten die des Datensatzes. Liefert die ID; der Hinweis verschwindet.
   */
  async copy(ended: EndedHomegym): Promise<string> {
    const gymId = await this.gyms.createHome(ended.name);
    for (const device of ended.devices) {
      const model = toEquipmentModel({
        id: device.modelId,
        name: device.name,
        typeId: device.typeId,
        manufacturerText: device.manufacturerText,
        modelText: device.modelText,
        weightKind: device.weightKind,
        weightMin: device.weightMinCustom ? null : device.weightMin,
        weightMax: device.weightMaxCustom ? null : device.weightMax,
        weightStep: device.weightStepCustom ? null : device.weightStep,
        exerciseIds: [...device.exerciseIds],
        exercisesMissing: device.exercisesMissing,
        adjustments: [],
      });
      await this.equipment.adopt(gymId, model, {
        quantity: device.quantity,
        area: device.area,
        ...(device.weightMinCustom ? { weightMin: device.weightMin } : {}),
        ...(device.weightMaxCustom ? { weightMax: device.weightMax } : {}),
        ...(device.weightStepCustom ? { weightStep: device.weightStep } : {}),
      });
    }
    await this.dismiss(ended.gymId);
    return gymId;
  }

  /** Blendet den Hinweis zu einem beendeten Homegym aus. */
  async dismiss(gymId: string): Promise<void> {
    const db = await this.store.database();
    await db.transaction('rw', db.meta, async () => {
      const before = ((await db.meta.get(ENDED_HOMEGYMS_KEY))?.value ?? []) as EndedHomegym[];
      await db.meta.put({
        key: ENDED_HOMEGYMS_KEY,
        value: before.filter((item) => item.gymId !== gymId),
      });
    });
  }
}
