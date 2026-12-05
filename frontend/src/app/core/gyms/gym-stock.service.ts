import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import { LocalStore } from '../offline/local-store.service';
import type { GymManufacturers, ManufacturerModel } from './gym-stock';

/** Modelle eines Herstellers im Lese-Cache (Offline-Speicher), je Hersteller einmal geladen. */
const MODELS_CACHE_PREFIX = 'manufacturer-models:';
const MODELS_CACHE_MS = 30 * 24 * 60 * 60_000;
const ASSIGNED_CACHE_PREFIX = 'gym-manufacturers:';
const ASSIGNED_CACHE_MS = 30 * 24 * 60 * 60_000;

export interface ManufacturerModels {
  readonly manufacturerId: string;
  readonly name: string;
  readonly models: readonly ManufacturerModel[];
}

/**
 * Hersteller eines Gyms und ihre Modelle (#135, ADR 0107). Zuweisen geht nur online (`gpOnlineOnly`); Hersteller und
 * Modelle liegen danach im Lese-Cache, damit Abhakliste und Gerätesuche auch ohne Verbindung tragen. Übernommen
 * werden die Geräte über `EquipmentStore.adoptAll` (Sammelpflege oder Warteschlange).
 */
@Injectable({ providedIn: 'root' })
export class GymStockService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);

  /** Zugewiesene Hersteller und Vorschläge; ohne Verbindung der zuletzt gesehene Stand, sonst `null`. */
  async manufacturers(gymId: string): Promise<GymManufacturers | null> {
    const key = ASSIGNED_CACHE_PREFIX + gymId;
    if (this.connectivity.online()) {
      try {
        const result = await firstValueFrom(
          this.http.get<GymManufacturers>(`/api/gyms/${encodeURIComponent(gymId)}/manufacturers`),
        );
        await this.store.cache(key, result, ASSIGNED_CACHE_MS).catch(() => undefined);
        return result;
      } catch (error) {
        if (!unreachable(error) && !isNotFound(error)) throw error;
      }
    }
    return (await this.store.cached<GymManufacturers>(key).catch(() => undefined)) ?? null;
  }

  /** Ersetzt die Hersteller des Gyms (nur online). */
  async assign(gymId: string, manufacturerIds: readonly string[]): Promise<GymManufacturers> {
    const result = await firstValueFrom(
      this.http.put<GymManufacturers>(`/api/gyms/${encodeURIComponent(gymId)}/manufacturers`, {
        manufacturerIds,
      }),
    );
    await this.store
      .cache(ASSIGNED_CACHE_PREFIX + gymId, result, ASSIGNED_CACHE_MS)
      .catch(() => undefined);
    return result;
  }

  /** Modelle eines Herstellers: online frisch (und in den Offline-Speicher), sonst aus ihm; `null` ohne beides. */
  async models(manufacturerId: string): Promise<ManufacturerModels | null> {
    const key = MODELS_CACHE_PREFIX + manufacturerId;
    if (this.connectivity.online()) {
      try {
        const result = await firstValueFrom(
          this.http.get<ManufacturerModels>(
            `/api/manufacturers/${encodeURIComponent(manufacturerId)}/models`,
          ),
        );
        const models = result.models.map((model) => ({
          ...model,
          weightMin: numberOrNull(model.weightMin),
          weightMax: numberOrNull(model.weightMax),
          weightStep: numberOrNull(model.weightStep),
        }));
        const compact = { ...result, models };
        await this.store.cache(key, compact, MODELS_CACHE_MS).catch(() => undefined);
        return compact;
      } catch (error) {
        if (!unreachable(error) && !isNotFound(error)) throw error;
      }
    }
    return (await this.store.cached<ManufacturerModels>(key).catch(() => undefined)) ?? null;
  }
}

function numberOrNull(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function unreachable(error: unknown): boolean {
  return error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 500);
}

function isNotFound(error: unknown): boolean {
  return error instanceof HttpErrorResponse && error.status === 404;
}
