import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import {
  SHARED_PLAN_ENTITY,
  SHARE_NOTE_MAX,
  type ShareExpiry,
  type SharedPlanLink,
  type SharedPlanPreview,
  createShareToken,
  hashShareToken,
  toSharedPlanLink,
} from './shared-plan';

const DAY_MS = 24 * 60 * 60 * 1000;

/** Ergebnis von `create`: der Link mit Token, den nur dieses Gerät kennt. */
export interface CreatedShare {
  readonly id: string;
  readonly token: string;
}

/**
 * Pläne per Link teilen (#62, FA-PLAN-08, ADR 0036). Links entstehen offline über `LocalStore.write` (Entität
 * `shared-plan`) und funktionieren für andere erst nach dem Abgleich. Vorschau und Übernahme eines fremden Links
 * gehen nur online; die Kopie legt der Server an, sie kommt über die Änderungsfolge.
 */
@Injectable({ providedIn: 'root' })
export class SharedPlanService {
  private readonly store = inject(LocalStore);
  private readonly http = inject(HttpClient);
  private readonly sync = inject(SyncService);
  private readonly now = inject(LOCAL_NOW);

  /** Alle eigenen Links, neueste zuerst; `null`, solange die Datenbank nicht offen ist. */
  readonly links = this.store.live<SharedPlanLink[] | null>(
    async (db) =>
      (await db.records(SHARED_PLAN_ENTITY).toArray())
        .map(toSharedPlanLink)
        .sort((a, b) => (b.createdAt ?? '￿').localeCompare(a.createdAt ?? '￿')),
    null,
  );

  /** Erzeugt einen Link auf den Plan, auch offline; das Token verlässt das Gerät nur im Link selbst. */
  async create(
    planId: string,
    options: { expiry: ShareExpiry; note?: string },
  ): Promise<CreatedShare> {
    const token = createShareToken();
    const id = crypto.randomUUID();
    const note = options.note?.trim().slice(0, SHARE_NOTE_MAX);
    await this.store.write({
      entity: SHARED_PLAN_ENTITY,
      id,
      op: 'CREATE',
      patch: {
        planId,
        tokenHash: await hashShareToken(token),
        note: note ? note : null,
        expiresAt:
          options.expiry === null
            ? null
            : new Date(this.now().getTime() + options.expiry * DAY_MS).toISOString(),
        revoked: false,
      },
    });
    return { id, token };
  }

  /** Widerruft den Link endgültig, auch offline; wirksam für andere nach dem Abgleich. */
  async revoke(id: string): Promise<void> {
    await this.store.write({
      entity: SHARED_PLAN_ENTITY,
      id,
      op: 'UPDATE',
      patch: { revoked: true },
    });
  }

  /** Vorschau eines Links; unbekannte, abgelaufene und widerrufene ergeben 404 (`error.share.unavailable`). */
  preview(token: string): Promise<SharedPlanPreview> {
    return firstValueFrom(
      this.http.post<SharedPlanPreview>('/api/shared-plans/preview', { token }),
    );
  }

  /**
   * Übernimmt eine Kopie und wartet, bis sie über die Änderungsfolge auf dem Gerät ist; liefert ihre ID. Die ID
   * entsteht hier, damit eine Wiederholung nach verlorener Antwort nichts doppelt anlegt.
   */
  async accept(token: string, planId: string = crypto.randomUUID()): Promise<string> {
    const result = await firstValueFrom(
      this.http.post<{ planId: string }>('/api/shared-plans/accept', { token, planId }),
    );
    await this.sync.sync();
    return result.planId;
  }
}
