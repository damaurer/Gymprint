import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Injectable, computed, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { LibraryExercise } from '../exercises/exercise-library';
import {
  EquipmentPhotoService,
  type PhotoFailure,
  PhotoRecognitionError,
} from '../gyms/equipment-photo.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { PlanService } from '../plans/plan.service';
import { SettingsService } from '../settings/settings.service';
import {
  PLAN_PHOTO_MAX_EDGE,
  type PlanPhotoResult,
  type PlanPhotoView,
  photoPlanDraft,
} from './plan-photo';

/**
 * Trainingsplan vom Foto im Client (ADR 0122): verkleinert das Bild auf dem Gerät und kodiert es über ein Canvas neu
 * (wie die Geräteerkennung, ohne EXIF und GPS, aber mit größerer Kante für lesbare Schrift), schickt nur die Pixel an
 * `POST /api/ai/plan-photo` und bekommt eine Vorschau der Pläne mit zugeordneten Übungen. Übernommen wird erst nach
 * Bestätigung über `PlanService.create` (lokal und Warteschlange, Herkunft `imported`). Das Bild wird weder gespeichert
 * noch synchronisiert. Verfügbar nur mit „KI-Trainer verwenden“ und Verbindung.
 */
@Injectable({ providedIn: 'root' })
export class PlanPhotoService {
  private readonly http = inject(HttpClient);
  private readonly connectivity = inject(ConnectivityService);
  private readonly settings = inject(SettingsService);
  private readonly photos = inject(EquipmentPhotoService);
  private readonly plans = inject(PlanService);

  /** Schaltfläche zeigen: nur mit eingeschalteter KI. */
  readonly enabled = computed(() => this.settings.aiEnabled());
  /** Lesen geht nur online. */
  readonly online = this.connectivity.online;

  async read(file: Blob): Promise<PlanPhotoResult> {
    const photo = await this.photos.prepare(file, PLAN_PHOTO_MAX_EDGE);
    try {
      return await firstValueFrom(
        this.http.post<PlanPhotoResult>('/api/ai/plan-photo', photo, {
          headers: new HttpHeaders({ 'Content-Type': 'image/jpeg' }),
        }),
      );
    } catch (error) {
      throw new PhotoRecognitionError(this.failure(error));
    }
  }

  /** Legt die markierten Pläne an, auch offline; liefert ihre IDs in der Reihenfolge der Vorschau. */
  async adopt(
    views: readonly PlanPhotoView[],
    lookup: (id: string) => LibraryExercise | undefined,
  ): Promise<string[]> {
    const ids: string[] = [];
    for (const view of views) {
      if (!view.adopt) continue;
      const draft = photoPlanDraft(view, lookup);
      if (draft.exercises.length === 0) continue;
      ids.push(await this.plans.create(draft, 'imported'));
    }
    return ids;
  }

  private failure(error: unknown): PhotoFailure {
    if (!(error instanceof HttpErrorResponse)) return 'unavailable';
    if (error.status === 0) {
      this.connectivity.markUnreachable();
      return 'offline';
    }
    if (error.status === 400 || error.status === 413 || error.status === 415) return 'invalid';
    if (error.status === 429) return 'limit';
    return 'unavailable';
  }
}
