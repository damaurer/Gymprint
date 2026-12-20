import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Injectable, computed, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import { SettingsService } from '../settings/settings.service';
import { PHOTO_MAX_EDGE, PHOTO_QUALITY, type PhotoResult, scaledSize } from './equipment-photo';

/** Warum eine Erkennung nicht ging: für den passenden Hinweis. */
export type PhotoFailure = 'invalid' | 'limit' | 'unavailable' | 'offline';

export class PhotoRecognitionError extends Error {
  constructor(readonly reason: PhotoFailure) {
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

  /** Schaltfläche zeigen: nur mit eingeschalteter KI (sonst gar nicht sichtbar). */
  readonly enabled = computed(() => this.settings.aiEnabled());
  /** Erkennen geht nur online. */
  readonly online = this.connectivity.online;

  async recognize(file: Blob): Promise<PhotoResult> {
    const photo = await this.prepare(file);
    try {
      return await firstValueFrom(
        this.http.post<PhotoResult>('/api/ai/equipment-photo', photo, {
          headers: new HttpHeaders({ 'Content-Type': 'image/jpeg' }),
        }),
      );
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
