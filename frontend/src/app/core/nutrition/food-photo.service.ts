import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import {
  EquipmentPhotoService,
  type PhotoFailure,
  PhotoRecognitionError,
} from '../gyms/equipment-photo.service';
import { ConnectivityService } from '../offline/connectivity.service';
import type { FoodPhotoResult } from './food-photo';

/**
 * Essen per Foto im Client (ADR 0128): verkleinert das Bild auf dem Gerät und kodiert es neu (ohne EXIF und GPS, wie
 * die Geräteerkennung), schickt nur die Pixel an `POST /api/ai/food-photo` und bekommt die Lebensmittel mit Menge und
 * Nährwerten je 100 g. Eingetragen wird erst nach Bestätigung über `NutritionService.add`. Das Bild wird weder
 * gespeichert noch synchronisiert.
 */
@Injectable({ providedIn: 'root' })
export class FoodPhotoService {
  private readonly http = inject(HttpClient);
  private readonly connectivity = inject(ConnectivityService);
  private readonly photos = inject(EquipmentPhotoService);

  async recognize(file: Blob): Promise<FoodPhotoResult> {
    const photo = await this.photos.prepare(file);
    try {
      return await firstValueFrom(
        this.http.post<FoodPhotoResult>('/api/ai/food-photo', photo, {
          headers: new HttpHeaders({ 'Content-Type': 'image/jpeg' }),
        }),
      );
    } catch (error) {
      throw new PhotoRecognitionError(this.failure(error));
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
