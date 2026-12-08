import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Injectable, Injector, effect, inject, untracked } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { LocalStore } from '../offline/local-store.service';
import type { EquipmentCatalog } from './equipment-catalog';

/** Schlüssel in `meta`: gespiegelter Katalog mit ETag. */
export const EQUIPMENT_CATALOG_META = 'equipmentCatalog';

interface CatalogMirror {
  readonly etag: string;
  readonly catalog: EquipmentCatalog;
}

/**
 * Spiegel des Gerätekatalogs (#132, ADR 0104) in `meta` der lokalen Datenbank, damit die Ausführbarkeit über den
 * Gerätetyp auch offline gilt. Beim Öffnen der Datenbank und nach jeder Wiederverbindung fragt sie
 * `GET /api/equipment-catalog` mit `If-None-Match`; 304 heißt unverändert. Ein Lesespiegel: nichts geht über die
 * Warteschlange.
 */
@Injectable({ providedIn: 'root' })
export class EquipmentCatalogService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);
  private readonly account = inject(AccountService);
  private readonly injector = inject(Injector);
  private started = false;
  private running: Promise<void> | null = null;

  private readonly mirror = this.store.live(
    async (db) =>
      ((await db.meta.get(EQUIPMENT_CATALOG_META))?.value as CatalogMirror | undefined) ?? null,
    null,
    this.injector,
  );

  /** Gespiegelter Katalog; `null`, solange keiner geladen ist (dann gelten nur die Übungen der Datensätze). */
  catalog(): EquipmentCatalog | null {
    this.start();
    return this.mirror()?.catalog ?? null;
  }

  /** Abgleich beim Öffnen der Datenbank und nach jeder Wiederverbindung. */
  start(): void {
    if (this.started) return;
    this.started = true;
    // catalog() wird auch aus computed() gelesen (GymPage.exerciseCount über ExecutabilityService); effect() ist dort
    // verboten (NG0602), daher außerhalb des reaktiven Kontexts anlegen
    untracked(() =>
      effect(
        () => {
          if (this.store.ready() && this.connectivity.online() && !this.account.sessionExpired())
            untracked(() => void this.refresh());
        },
        { injector: this.injector },
      ),
    );
  }

  /** Gleicht den Spiegel ab; eine laufende Abfrage wird geteilt, Fehler bleiben still (der alte Stand gilt). */
  refresh(): Promise<void> {
    this.running ??= this.run().finally(() => (this.running = null));
    return this.running;
  }

  private async run(): Promise<void> {
    try {
      const db = await this.store.database();
      const mirrored = (await db.meta.get(EQUIPMENT_CATALOG_META))?.value as
        CatalogMirror | undefined;
      const headers = mirrored ? new HttpHeaders({ 'If-None-Match': mirrored.etag }) : undefined;
      const response = await firstValueFrom(
        this.http.get<EquipmentCatalog>('/api/equipment-catalog', { headers, observe: 'response' }),
      );
      if (response.status === 304 || !response.body) return;
      const etag = response.headers.get('ETag') ?? `"catalog-${response.body.revision}"`;
      await db.meta.put({ key: EQUIPMENT_CATALOG_META, value: { etag, catalog: response.body } });
    } catch (error) {
      // 304 meldet HttpClient als Fehler: der Spiegel stimmt
      if (error instanceof HttpErrorResponse && error.status === 0)
        this.connectivity.markUnreachable();
    }
  }
}
