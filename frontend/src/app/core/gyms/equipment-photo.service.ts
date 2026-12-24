import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Injectable, Injector, computed, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import { PreferencesService } from '../preferences/preferences.service';
import { SettingsService } from '../settings/settings.service';
import { EQUIPMENT_LIMITS, type EquipmentModel } from './equipment';
import { EquipmentCatalogService } from './equipment-catalog.service';
import {
  PHOTO_MAX_EDGE,
  PHOTO_QUALITY,
  PHOTO_SURVEY_MAX_FILES,
  type PhotoCandidateView,
  type PhotoDeviceView,
  type PhotoExisting,
  type PhotoResult,
  photoValues,
  scaledSize,
} from './equipment-photo';
import { EquipmentStore } from './equipment.service';
import { typeModel } from './gym-stock';

/** Warum eine Erkennung nicht ging: für den passenden Hinweis. */
export type PhotoFailure = 'invalid' | 'limit' | 'unavailable' | 'offline';

export class PhotoRecognitionError extends Error {
  constructor(
    readonly reason: PhotoFailure,
    /** Nummer des Fotos (ab 1), das sich nicht lesen ließ, wenn mehrere ausgewertet werden. */
    readonly photo: number | null = null,
  ) {
    super(reason);
  }
}

/**
 * Geräteerkennung per Foto im Client (#253, ADR 0109): verkleinert das Bild auf dem Gerät, kodiert es über ein Canvas
 * als JPEG neu (dabei fallen EXIF, GPS und Gerätekennung weg) und schickt nur die Pixel an
 * `POST /api/ai/equipment-photo`. Das Bild wird weder gespeichert noch synchronisiert und ist nach der Antwort
 * verworfen. Verfügbar nur mit „KI-Trainer verwenden“ und Verbindung; offline bleibt die Suche von Hand.
 */
@Injectable({ providedIn: 'root' })
export class EquipmentPhotoService {
  private readonly http = inject(HttpClient);
  private readonly connectivity = inject(ConnectivityService);
  private readonly settings = inject(SettingsService);
  /** Bestand und Katalog erst beim Übernehmen, damit die Erkennung allein (Plan vom Foto) ohne sie auskommt. */
  private readonly injector = inject(Injector);

  /** Schaltfläche zeigen: nur mit eingeschalteter KI (sonst gar nicht sichtbar). */
  readonly enabled = computed(() => this.settings.aiEnabled());
  /** Erkennen geht nur online. */
  readonly online = this.connectivity.online;

  async recognize(file: Blob): Promise<PhotoResult> {
    const photo = await this.prepare(file);
    try {
      const result = await firstValueFrom(
        this.http.post<PhotoResult>('/api/ai/equipment-photo', photo, {
          headers: new HttpHeaders({ 'Content-Type': 'image/jpeg' }),
        }),
      );
      return { ...result, photoCount: 1 };
    } catch (error) {
      throw new PhotoRecognitionError(this.failure(error));
    }
  }

  /**
   * Ein ganzes Studio erfassen (ADR 0124): alle Fotos (höchstens {@link PHOTO_SURVEY_MAX_FILES}) einzeln verkleinert
   * und neu kodiert, dann in einer Anfrage (`multipart/form-data`, Teile `photo` mit neutralem Dateinamen) an
   * `POST /api/ai/equipment-photos`; ein Modellaufruf, jedes Gerät nur einmal mit den Nummern seiner Fotos.
   */
  async survey(files: readonly Blob[]): Promise<PhotoResult> {
    if (files.length === 0 || files.length > PHOTO_SURVEY_MAX_FILES)
      throw new PhotoRecognitionError('invalid');
    const form = new FormData();
    for (const [index, file] of files.entries()) {
      let photo: Blob;
      try {
        photo = await this.prepare(file);
      } catch {
        throw new PhotoRecognitionError('invalid', index + 1);
      }
      form.append('photo', photo, `foto-${index + 1}.jpg`);
    }
    try {
      const result = await firstValueFrom(
        this.http.post<PhotoResult>('/api/ai/equipment-photos', form),
      );
      return { ...result, photoCount: files.length };
    } catch (error) {
      throw new PhotoRecognitionError(this.failure(error));
    }
  }

  /** Verkleinert und kodiert neu; ohne lesbares Bild `invalid`. Auch für den Plan vom Foto (größere Kante). */
  async prepare(file: Blob, maxEdge = PHOTO_MAX_EDGE): Promise<Blob> {
    let bitmap: ImageBitmap;
    try {
      bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
    } catch {
      throw new PhotoRecognitionError('invalid');
    }
    try {
      const size = scaledSize(bitmap.width, bitmap.height, maxEdge);
      const canvas = document.createElement('canvas');
      canvas.width = size.width;
      canvas.height = size.height;
      const context = canvas.getContext('2d');
      if (!context) throw new PhotoRecognitionError('invalid');
      context.drawImage(bitmap, 0, 0, size.width, size.height);
      const blob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob(resolve, 'image/jpeg', PHOTO_QUALITY),
      );
      if (!blob) throw new PhotoRecognitionError('invalid');
      return blob;
    } finally {
      bitmap.close();
    }
  }

  /**
   * Datensatz für einen gewählten Kandidaten: das Herstellermodell aus dem Katalog, wenn es eindeutig passt, sonst das
   * Typmodell des Gerätetyps.
   */
  async modelFor(view: PhotoCandidateView): Promise<EquipmentModel | null> {
    const match = view.candidate.catalogModel;
    const model = match
      ? await this.injector
          .get(EquipmentStore)
          .model(match.id)
          .catch(() => null)
      : null;
    if (model) return model;
    const catalog = this.injector.get(EquipmentCatalogService).catalog();
    const language = this.injector.get(PreferencesService).language();
    return catalog ? typeModel(view.type, view.candidate.typeModelId, catalog, language) : null;
  }

  /**
   * Übernimmt ein erkanntes Gerät aus dem KI-Chat ins Gym über die bestehenden Wege: schon hinterlegt eines mehr
   * (Anzahl + 1 am vorhandenen Gerät), sonst ein neues Gerät mit der erkannten Anzahl und den abgelesenen Gewichten,
   * sonst denen des Datensatzes (`photoValues`, ADR 0124). Liefert die ID des Geräts und die Zahl danach; `null`, wenn
   * der Gerätetyp nicht mehr bekannt ist.
   */
  async addToGym(
    gymId: string,
    view: PhotoCandidateView,
    existing: PhotoExisting | null,
    device: Pick<PhotoDeviceView, 'count' | 'weights'> | null = null,
  ): Promise<{ id: string; count: number } | null> {
    const equipment = this.injector.get(EquipmentStore);
    if (existing) {
      const quantity = Math.min(existing.item.quantity + 1, EQUIPMENT_LIMITS.quantity);
      if (quantity > existing.item.quantity) await equipment.update(existing.item, { quantity });
      return { id: existing.item.id, count: existing.count + (quantity - existing.item.quantity) };
    }
    const model = await this.modelFor(view);
    if (!model) return null;
    const values = photoValues(model, device, EQUIPMENT_LIMITS.quantity);
    const id = await equipment.adopt(gymId, model, values);
    return { id, count: values.quantity ?? 1 };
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
