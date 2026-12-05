import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { derivedId } from '../exercises/exercise-settings';
import { isListed } from '../exercises/exercise-library';
import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import { ConnectivityService } from '../offline/connectivity.service';
import type { LocalRecord } from '../offline/local-db';
import { LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import type { GymEquipment } from './equipment';
import { EquipmentStore } from './equipment.service';
import {
  type EquipmentRef,
  type Executable,
  type ExerciseRef,
  type OverrideKind,
  type OverrideRef,
  computeExecutable,
} from './executability';
import { CurrentGymService } from './current-gym.service';
import { type EquipmentCatalog, exercisesWithType } from './equipment-catalog';
import { EquipmentCatalogService } from './equipment-catalog.service';

/** Name wie `GymExerciseOverrideSyncHandler` (ADR 0058). */
export const GYM_EXERCISE_OVERRIDE_ENTITY = 'gym-exercise-override';

/** Anpassung je Gym wie `OverrideDto`; `kind` leer = aufgehoben. */
export interface ExerciseOverride {
  readonly id: string;
  readonly gymId: string;
  readonly exerciseId: string;
  readonly equipmentId: string | null;
  readonly kind: OverrideKind | null;
}

/** ID der Anpassung, auf jedem Gerät gleich (`ExerciseOverrideIds.of`); `equipmentId` leer = im ganzen Gym. */
export function exerciseOverrideId(
  gymId: string,
  exerciseId: string,
  equipmentId: string | null = null,
): Promise<string> {
  return derivedId(
    `gymprint/gym-exercise-override/${gymId}/${exerciseId}/${equipmentId ?? 'none'}`,
  );
}

export function toExerciseOverride(raw: Record<string, unknown>): ExerciseOverride {
  const kind = raw['kind'];
  return {
    id: String(raw['id']),
    gymId: String(raw['gymId']),
    exerciseId: String(raw['exerciseId']),
    equipmentId: (raw['equipmentId'] as string | null | undefined) ?? null,
    kind: kind === 'added' || kind === 'excluded' ? kind : null,
  };
}

/**
 * Gerät für die Regel: Status für die Person (ihre offene Meldung geht vor, FR-11); Übungen des Datensatzes und die
 * notwendigen seines Gerätetyps aus dem Katalog (#132, wie `ExecutabilityStore.equipment`).
 */
export function equipmentRef(
  item: GymEquipment,
  catalog: EquipmentCatalog | null = null,
): EquipmentRef {
  return {
    id: item.id,
    status: item.status,
    exerciseIds: exercisesWithType(item.exerciseIds, item.deviceTypeId, catalog),
  };
}

/**
 * Ausführbarkeit im Client (#85, ADR 0058): rechnet die ausführbaren Übungen eines Gyms mit derselben Regel wie der
 * Server (`computeExecutable`) aus dem lokalen Bestand (`EquipmentStore`), den Anpassungen (Tabelle
 * `gym-exercise-override`) und der Bibliothek auf dem Gerät, also auch offline und sofort nach jeder eigenen Änderung.
 * Der Status der Geräte ist der für die Person: Eigene Meldungen gelten sofort. Anpassungen gehen als
 * Gemeinschaftsoperation über die Warteschlange.
 *
 * „Mein Gym“ ist seit #86 das aktuelle Gym (`CurrentGymService`).
 */
@Injectable({ providedIn: 'root' })
export class ExecutabilityService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly equipment = inject(EquipmentStore);
  private readonly currentGym = inject(CurrentGymService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly catalog = inject(EquipmentCatalogService);

  /** Wirksame Anpassungen aller bekannten Gyms. */
  readonly overrides = this.store.live(
    async (db) =>
      (await db.records(GYM_EXERCISE_OVERRIDE_ENTITY).toArray())
        .map(toExerciseOverride)
        .filter((item) => item.kind !== null),
    [] as ExerciseOverride[],
  );

  /** Gelistete Übungen der Bibliothek für die Regel; `null`, bis die Bibliothek gelesen ist. */
  readonly listed = computed<ExerciseRef[] | null>(() => {
    const all = this.library.exercises();
    return all === null
      ? null
      : all
          .filter(isListed)
          .map((exercise) => ({ id: exercise.id, equipment: exercise.equipment }));
  });

  /** Das Gym für den Filter „in meinem Gym ausführbar“: das aktuelle Gym (#86); `null` ohne. */
  readonly myGymId = computed(() => this.currentGym.current().gymId);

  /** Ausführbare Übungen des eigenen Gyms als Menge; `null` ohne Gym oder solange die Bibliothek lädt. */
  readonly inMyGym = computed<ReadonlySet<string> | null>(() => {
    const gymId = this.myGymId();
    if (!gymId) return null;
    const result = this.executableIn(gymId);
    return result === null ? null : new Set(result.map((item) => item.exerciseId));
  });

  /** Ausführbare Übungen eines Gyms aus dem lokalen Stand; reaktiv, wenn in einem `computed` gelesen. */
  executableIn(gymId: string): Executable[] | null {
    return this.preview(this.equipment.inGym(gymId), gymId);
  }

  /**
   * Ausführbare Übungen für einen gedachten Bestand (Vorschau beim Einrichten und in der Abhakliste); die
   * Anpassungen kommen aus `gymId`, falls angegeben.
   */
  preview(items: readonly GymEquipment[], gymId: string | null): Executable[] | null {
    const listed = this.listed();
    if (listed === null) return null;
    const overrides: OverrideRef[] = gymId
      ? this.overrides()
          .filter((item) => item.gymId === gymId)
          .map((item) => ({
            exerciseId: item.exerciseId,
            kind: item.kind!,
            equipmentId: item.equipmentId,
          }))
      : [];
    const catalog = this.catalog.catalog();
    return computeExecutable(
      listed,
      items.map((item) => equipmentRef(item, catalog)),
      overrides,
    );
  }

  /** Anpassungen eines Gyms (lokal). */
  overridesOf(gymId: string): ExerciseOverride[] {
    return this.overrides().filter((item) => item.gymId === gymId);
  }

  /**
   * Ergänzt (`added`) oder schließt eine Übung im Gym aus (`excluded`), im ganzen Gym oder nur an einem Gerät; `null`
   * hebt die Anpassung auf. Wirkt lokal sofort, geht über die Warteschlange.
   */
  async setOverride(
    gymId: string,
    exerciseId: string,
    equipmentId: string | null,
    kind: OverrideKind | null,
  ): Promise<void> {
    const id = await exerciseOverrideId(gymId, exerciseId, equipmentId);
    await this.store.write({
      entity: GYM_EXERCISE_OVERRIDE_ENTITY,
      id,
      op: 'COMMUNITY',
      patch: { gymId, exerciseId, equipmentId, kind },
    });
    void this.sync.sync();
  }

  /**
   * Lädt die Anpassungen eines Gyms vom Server in die lokale Tabelle (für Gyms außerhalb des Spiegels, beim Ansehen).
   * Anpassungen mit offener Operation bleiben; `false` heißt „nicht aufgefrischt“.
   */
  async refresh(gymId: string): Promise<boolean> {
    if (this.connectivity.offline()) return false;
    let items: Record<string, unknown>[];
    try {
      items = await firstValueFrom(
        this.http.get<Record<string, unknown>[]>(
          `/api/gyms/${encodeURIComponent(gymId)}/exercise-overrides`,
        ),
      );
    } catch (error) {
      if (error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 400))
        return false;
      throw error;
    }
    const db = await this.store.database();
    const table = db.records(GYM_EXERCISE_OVERRIDE_ENTITY);
    await db.transaction('rw', table, db.outbox, async () => {
      const waiting = new Set(
        (
          await db.outbox.filter((entry) => entry.entity === GYM_EXERCISE_OVERRIDE_ENTITY).toArray()
        ).map((entry) => entry.id),
      );
      const ids = new Set(items.map((item) => String(item['id'])));
      for (const item of items)
        if (!waiting.has(String(item['id'])))
          await table.put({ ...item, id: String(item['id']), fieldClock: {} } as LocalRecord);
      for (const local of await table.where('gymId').equals(gymId).toArray())
        if (!ids.has(local.id) && !waiting.has(local.id)) await table.delete(local.id);
    });
    return true;
  }
}
