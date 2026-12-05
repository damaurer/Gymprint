import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import { LocalStore } from '../offline/local-store.service';
import type { AiUsageOverview, AiUsageState } from './ai-usage';

/** Zuletzt geladener Verbrauch im Lese-Cache (Offline-Speicher der Person). */
const CACHE_KEY = 'ai-usage';
const CACHE_MS = 400 * 24 * 60 * 60_000;

/**
 * „Verbrauch“ der Person (#254, ADR 0110): online frisch von `GET /api/ai/usage` (und in den Lese-Cache), ohne
 * Verbindung oder bei einem Serverfehler der zuletzt geladene Stand mit seinem Zeitpunkt (`generatedAt`).
 */
@Injectable({ providedIn: 'root' })
export class AiUsageService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);

  /** Aktueller oder zuletzt geladener Stand; `null` ohne beides. */
  async load(): Promise<AiUsageState | null> {
    if (this.connectivity.online()) {
      try {
        const overview = await firstValueFrom(this.http.get<AiUsageOverview>('/api/ai/usage'));
        await this.store.cache(CACHE_KEY, overview, CACHE_MS).catch(() => undefined);
        return { overview, stale: false };
      } catch (error) {
        if (!unreachable(error)) throw error;
      }
    }
    const cached = await this.store.cached<AiUsageOverview>(CACHE_KEY).catch(() => undefined);
    return cached ? { overview: cached, stale: true } : null;
  }
}

function unreachable(error: unknown): boolean {
  return error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 500);
}
