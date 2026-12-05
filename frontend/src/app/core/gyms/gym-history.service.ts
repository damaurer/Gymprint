import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import type { LocalRecord } from '../offline/local-db';
import { LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { type Gym, GYM_ENTITY } from './gym';
import {
  type AbuseReason,
  changedSince,
  GYM_CHANGE_ENTITY,
  type GymChange,
  newestFirst,
  toGymChange,
} from './gym-history';

/** Stand eines Rückgängig, das noch nicht bestätigt ist. */
export type RevertState =
  | { readonly kind: 'sending' }
  | { readonly kind: 'conflict'; readonly conflictId: string; readonly later: readonly GymChange[] }
  | { readonly kind: 'rejected'; readonly conflictId: string; readonly errorKey?: string };

/** Ergebnis einer Seite vom Server; `null`, wenn er nicht erreichbar war. */
export interface HistoryPage {
  readonly next: string | null;
  readonly count: number;
}

/** Stammdaten, die jedes Mitglied ändern kann (`GymService.MASTER_FIELDS`). */
/** Bei Homegyms (#89) nur der Name; fehlende Felder bleiben unverändert. */
export interface GymMasterData {
  readonly name: string;
  readonly address?: string | null;
  readonly postalCode?: string | null;
  readonly city?: string;
}

/**
 * Änderungsverlauf, Rückgängig, Stammdaten und Melden (#88, FA-GYM-14, FA-GYM-15, ADR 0061). Gelesen wird lokal aus
 * der Tabelle `gym-change` (für gespiegelte Gyms über die Bereichsänderungen, sonst aus dem letzten Laden), deshalb
 * offline lesbar. Rückgängig und Stammdaten gehen als Gemeinschaftsoperation in die Warteschlange und werden in
 * Eingangsreihenfolge angewendet; einen Konflikt (Wert inzwischen geändert) klärt die Person im Konflikt-Sheet. Melden
 * geht nur online.
 */
@Injectable({ providedIn: 'root' })
export class GymHistoryStore {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly connectivity = inject(ConnectivityService);

  /** Alle bekannten Einträge, neueste zuerst. */
  readonly changes = this.store.live(
    async (db) =>
      (await db.records(GYM_CHANGE_ENTITY).toArray()).map(toGymChange).sort(newestFirst),
    [] as GymChange[],
  );

  /** Noch nicht bestätigte Rückgängig nach Eintrag. */
  readonly reverts = this.store.live(async (db) => {
    const states = new Map<string, RevertState>();
    const conflicts = await db.conflicts
      .filter((item) => item.entity === GYM_CHANGE_ENTITY)
      .toArray();
    for (const entry of await db.outbox
      .filter((item) => item.entity === GYM_CHANGE_ENTITY)
      .toArray()) {
      const conflict = conflicts.find((item) => item.id === entry.idempotencyKey);
      if (conflict?.kind === 'conflict') {
        const later = Array.isArray(conflict.server?.['later'])
          ? (conflict.server['later'] as Record<string, unknown>[]).map(toGymChange)
          : [];
        states.set(entry.id, { kind: 'conflict', conflictId: conflict.id, later });
      } else if (conflict) {
        states.set(entry.id, {
          kind: 'rejected',
          conflictId: conflict.id,
          errorKey: conflict.errorKey,
        });
      } else {
        states.set(entry.id, { kind: 'sending' });
      }
    }
    return states;
  }, new Map<string, RevertState>());

  /** Einträge eines Gyms, optional nur eines Geräts. */
  inGym(gymId: string, equipmentId: string | null = null): GymChange[] {
    return this.changes().filter(
      (change) =>
        change.gymId === gymId && (equipmentId === null || change.equipmentId === equipmentId),
    );
  }

  /**
   * Lädt eine Seite vom Server in die lokale Tabelle (`before`: Marke der vorigen Seite). Einträge mit offenem
   * Rückgängig bleiben, bis es bestätigt ist. `null` ohne Verbindung oder Antwort.
   */
  async refresh(gymId: string, before: string | null = null): Promise<HistoryPage | null> {
    if (this.connectivity.offline()) return null;
    let page: { items: Record<string, unknown>[]; next: string | null };
    try {
      const query = before ? `?before=${encodeURIComponent(before)}` : '';
      page = await firstValueFrom(
        this.http.get<{ items: Record<string, unknown>[]; next: string | null }>(
          `/api/gyms/${encodeURIComponent(gymId)}/changes${query}`,
        ),
      );
    } catch (error) {
      if (
        error instanceof HttpErrorResponse &&
        (error.status === 0 || error.status >= 500 || error.status === 404)
      )
        return null;
      throw error;
    }
    const db = await this.store.database();
    const table = db.records(GYM_CHANGE_ENTITY);
    await db.transaction('rw', table, db.outbox, async () => {
      const waiting = new Set(
        (await db.outbox.filter((entry) => entry.entity === GYM_CHANGE_ENTITY).toArray()).map(
          (entry) => entry.id,
        ),
      );
      for (const item of page.items)
        if (!waiting.has(String(item['id'])))
          await table.put({ ...item, id: String(item['id']), fieldClock: {} } as LocalRecord);
    });
    return { next: page.next, count: page.items.length };
  }

  /** Spätere Änderungen am selben Objekt, die lokal bekannt sind (Rückfrage vor dem Rückgängig). */
  laterThan(change: GymChange): GymChange[] {
    return changedSince(change, this.inGym(change.gymId));
  }

  /**
   * Rückgängig (FA-GYM-14) als Gemeinschaftsoperation; `force` nach der Rückfrage „trotzdem rückgängig machen“. Der
   * Eintrag bleibt, bis der Server antwortet (dann trägt er „rückgängig gemacht“).
   */
  async revert(change: GymChange, force = false): Promise<void> {
    await this.store.write({
      entity: GYM_CHANGE_ENTITY,
      id: change.id,
      op: 'COMMUNITY',
      patch: force ? { action: 'revert', force: true } : { action: 'revert' },
      record: {},
    });
    void this.sync.sync();
  }

  /**
   * Stammdaten ändern (#88): lokal sofort, dann als Gemeinschaftsoperation (`action: update`). Ein Gym, das dieses
   * Gerät noch nicht kennt, kommt vorher mit dem geladenen Stand in die Tabelle, damit der lokale Datensatz vollständig
   * ist. Nur geänderte Felder gehen an den Server.
   */
  async updateMasterData(gym: Gym, data: GymMasterData): Promise<boolean> {
    const next: Record<string, unknown> = { name: data.name.trim() };
    if (data.address !== undefined) next['address'] = blankToNull(data.address);
    if (data.postalCode !== undefined) next['postalCode'] = blankToNull(data.postalCode);
    if (data.city !== undefined) next['city'] = data.city.trim();
    const patch: Record<string, unknown> = {};
    for (const [field, value] of Object.entries(next))
      if ((gym as unknown as Record<string, unknown>)[field] !== value) patch[field] = value;
    if (Object.keys(patch).length === 0) return false;
    const db = await this.store.database();
    if (!(await db.records(GYM_ENTITY).get(gym.id)))
      await db.records(GYM_ENTITY).put({ ...gym, fieldClock: {} } as unknown as LocalRecord);
    await this.store.write({
      entity: GYM_ENTITY,
      id: gym.id,
      op: 'COMMUNITY',
      patch: { action: 'update', ...patch },
      record: patch,
    });
    void this.sync.sync();
    return true;
  }

  /** Missbrauch melden (FA-GYM-15) für das Gym oder eine Änderung; nur online. */
  async report(
    gymId: string,
    reason: AbuseReason,
    text: string,
    changeId: string | null,
  ): Promise<void> {
    const body: Record<string, unknown> = { reason };
    const clean = text.trim();
    if (clean) body['text'] = clean;
    if (changeId) body['changeId'] = changeId;
    await firstValueFrom(
      this.http.post(`/api/gyms/${encodeURIComponent(gymId)}/abuse-reports`, body),
    );
  }

  /** Klärt einen Konflikt: `local` macht trotzdem rückgängig, `server` lässt es. */
  resolve(conflictId: string, choice: 'local' | 'server'): Promise<void> {
    return this.sync.resolve(conflictId, choice);
  }
}

function blankToNull(value: string | null | undefined): string | null {
  const trimmed = value?.trim() ?? '';
  return trimmed === '' ? null : trimmed;
}
