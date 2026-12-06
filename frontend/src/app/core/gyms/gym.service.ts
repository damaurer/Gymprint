import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, computed, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { ConnectivityService } from '../offline/connectivity.service';
import type { LocalRecord } from '../offline/local-db';
import { LocalChangeError, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import {
  type DuplicateCandidate,
  GYM_ENTITY,
  GYM_PREFERENCE_ENTITY,
  type Gym,
  type GymInput,
  type GymPreference,
  MAX_FAVORITES,
  isHomegym,
  distanceMeters,
  matchesGym,
} from './gym';
import { type OneTimeLocation, roundLocation } from './location';

/** Ein Treffer der Suche; `distanceMeters` nur mit Standort. */
export interface GymHit {
  readonly gym: Gym;
  readonly distanceMeters: number | null;
}

export interface GymSearchResult {
  readonly hits: readonly GymHit[];
  readonly total: number;
  /** Ohne Verbindung: nur die gespiegelten Gyms durchsucht. */
  readonly offline: boolean;
}

/**
 * Zustand eines Gyms, das auf diesem Gerät angelegt und noch nicht beim Server ist: `sending` (wartet auf
 * Übertragung), `later` (Tageslimit oder Ausschluss, `retryAt` nennt den nächsten Versuch), `duplicate` (der Server
 * kennt ein ähnliches, Konflikt-Sheet), `rejected` (abgelehnt).
 */
export type LocalGymState =
  | { readonly kind: 'sending' }
  | { readonly kind: 'later'; readonly reason: string; readonly retryAt: string }
  | { readonly kind: 'duplicate'; readonly conflictId: string; readonly existingId: string | null }
  | { readonly kind: 'rejected'; readonly conflictId: string; readonly errorKey?: string };

/** Ergebnis von `load`: das Gym, ggf. unter anderer ID (zusammengeführt), und ob es aus dem Spiegel stammt. */
export interface LoadedGym {
  readonly gym: Gym;
  readonly fromMirror: boolean;
}

export const DUPLICATE_DAILY_LIMIT = 'error.gym.dailyLimit';
export const CONTRIBUTION_BANNED = 'error.gym.banned';

/**
 * Gyms im Client (#82, ADR 0055): Spiegel (Tabelle `gym`) und Vorlieben (`gym-preference`) als Signals, Suche und
 * Seite online über `/api/gyms`, ohne Verbindung über den Spiegel. Festes Gym, Anbieter und Favoriten gehen über die
 * Warteschlange, ebenso das Anlegen (Gemeinschaftsoperation, auch online: so gibt es nur einen Weg und offline
 * angelegte Gyms verhalten sich wie andere).
 */
@Injectable({ providedIn: 'root' })
export class GymStore {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly account = inject(AccountService);
  /** Vorlieben nacheinander schreiben, damit zwei schnelle Wechsel nicht zweimal anlegen. */
  private queue: Promise<unknown> = Promise.resolve();

  /** Gespiegelte und offline angelegte Gyms, nach Name. */
  readonly gyms = this.store.live(
    async (db) =>
      ((await db.records(GYM_ENTITY).toArray()) as unknown as Gym[])
        // Gelöschte Homegyms (#89) sind bis zur Quittung nur noch markiert
        .filter((gym) => !(gym as { deletedLocally?: boolean }).deletedLocally)
        .sort((a, b) => a.name.localeCompare(b.name)),
    [] as Gym[],
  );

  readonly preference = this.store.live(
    async (db) =>
      ((await db.records(GYM_PREFERENCE_ENTITY).toCollection().first()) as unknown as
        GymPreference | undefined) ?? null,
    null as GymPreference | null,
  );

  /** Zustand noch nicht übertragener Gyms, nach ID. */
  readonly localStates = this.store.live(async (db) => {
    const states = new Map<string, LocalGymState>();
    const conflicts = await db.conflicts.filter((item) => item.entity === GYM_ENTITY).toArray();
    // Nur Anlegen; Stammdaten (`action: update`, #88) und Löschen eines Homegyms (#89) sind kein „noch nicht übertragen“
    const creating = (item: { entity: string; patch?: Record<string, unknown> }) =>
      item.entity === GYM_ENTITY && item.patch?.['action'] === undefined;
    for (const entry of await db.outbox.filter(creating).toArray()) {
      const conflict = conflicts.find((item) => item.id === entry.idempotencyKey);
      if (conflict?.kind === 'conflict') {
        const existing = conflict.server?.['id'];
        states.set(entry.id, {
          kind: 'duplicate',
          conflictId: conflict.id,
          existingId: existing === undefined ? null : String(existing),
        });
      } else if (conflict) {
        states.set(entry.id, {
          kind: 'rejected',
          conflictId: conflict.id,
          errorKey: conflict.errorKey,
        });
      } else if (entry.notBefore && entry.lastError) {
        states.set(entry.id, { kind: 'later', reason: entry.lastError, retryAt: entry.notBefore });
      } else {
        states.set(entry.id, { kind: 'sending' });
      }
    }
    return states;
  }, new Map<string, LocalGymState>());

  readonly homeGymId = computed(() => this.preference()?.homeGymId ?? null);
  readonly providerId = computed(() => this.preference()?.providerId ?? null);
  readonly favorites = computed(() => this.preference()?.favorites ?? []);

  /** Gespiegeltes Gym nach ID. */
  mirrored(id: string): Gym | null {
    return this.gyms().find((gym) => gym.id === id) ?? null;
  }

  isHome(gym: Pick<Gym, 'id'>): boolean {
    return this.homeGymId() === gym.id;
  }

  isProvider(gym: Pick<Gym, 'providerId'>): boolean {
    return gym.providerId !== null && this.providerId() === gym.providerId;
  }

  isFavorite(gym: Pick<Gym, 'id'>): boolean {
    return this.favorites().includes(gym.id);
  }

  /**
   * Suche über Name, Anbieter und Ort; mit Standort mit Entfernung. Ohne Verbindung (oder wenn der Server nicht
   * antwortet) nur über die gespiegelten Gyms.
   */
  async search(query: string, near: OneTimeLocation | null = null): Promise<GymSearchResult> {
    if (this.connectivity.online()) {
      try {
        const params = new HttpParams().set('q', query.trim()).set('size', 50);
        const page = await firstValueFrom(
          this.http.get<{ items: Gym[]; total: number }>('/api/gyms', { params }),
        );
        return {
          hits: page.items.map((gym) => ({ gym, distanceMeters: distanceMeters(gym, near) })),
          total: page.total,
          offline: false,
        };
      } catch (error) {
        if (!unreachable(error)) throw error;
      }
    }
    const hits = this.gyms()
      // Homegyms nie in der Suche (#89), auch nicht offline
      .filter((gym) => gym.status !== 'merged' && !isHomegym(gym) && matchesGym(gym, query))
      .map((gym) => ({ gym, distanceMeters: distanceMeters(gym, near) }));
    return { hits: near ? byDistance(hits) : hits, total: hits.length, offline: true };
  }

  /**
   * Gyms in der Nähe (FA-GYM-17): der Standort nur für diese Abfrage, gerundet und im Body. Ohne Verbindung über den
   * Spiegel, nach Entfernung.
   */
  async nearby(location: OneTimeLocation): Promise<GymSearchResult> {
    if (this.connectivity.online()) {
      try {
        const response = await firstValueFrom(
          this.http.post<{ gyms: { gym: Gym; distanceMeters: number }[] }>('/api/gyms/nearby', {
            latitude: roundLocation(location.latitude),
            longitude: roundLocation(location.longitude),
            accuracyMeters: Math.min(10_000, Math.round(location.accuracy)),
            radiusMeters: 5000,
            limit: 50,
          }),
        );
        return { hits: response.gyms, total: response.gyms.length, offline: false };
      } catch (error) {
        if (!unreachable(error)) throw error;
      }
    }
    const hits = byDistance(
      this.gyms()
        .filter((gym) => gym.status !== 'merged')
        .map((gym) => ({ gym, distanceMeters: distanceMeters(gym, location) }))
        .filter((hit) => hit.distanceMeters !== null),
    );
    return { hits, total: hits.length, offline: true };
  }

  /**
   * Ein Gym für seine Seite: online frisch vom Server (ein zusammengeführtes liefert sein Ziel, andere ID), sonst aus
   * dem Spiegel. `null`, wenn es das Gym nicht gibt oder es nicht lesbar ist.
   */
  async load(id: string): Promise<LoadedGym | null> {
    // Online gleich anfragen, während die lokale Datenbank öffnet (#280; der Server lädt die Abfrage mit der Seite vor)
    const remote = this.connectivity.online()
      ? firstValueFrom(this.http.get<Gym>(`/api/gyms/${encodeURIComponent(id)}`))
      : null;
    remote?.catch(() => undefined);
    const db = await this.store.database();
    const local = (await db.records(GYM_ENTITY).get(id)) as unknown as Gym | undefined;
    // Noch nicht übertragen: nur hier bekannt
    if (local && local.version === undefined) return { gym: local, fromMirror: true };
    if (remote) {
      try {
        const gym = await remote;
        // Gespiegelte Gyms gleich mit auffrischen (sonst erst mit der nächsten Bereichsänderung)
        if (local && gym.id === id)
          await db.records(GYM_ENTITY).put({ ...gym, fieldClock: {} } as LocalRecord);
        return { gym, fromMirror: false };
      } catch (error) {
        if (error instanceof HttpErrorResponse && error.status === 404) return null;
        if (!unreachable(error)) throw error;
      }
    }
    if (!local) return null;
    if (local.status === 'merged' && local.mergedIntoId) {
      const target = (await db.records(GYM_ENTITY).get(local.mergedIntoId)) as unknown as
        Gym | undefined;
      if (target) return { gym: target, fromMirror: true };
    }
    return { gym: local, fromMirror: true };
  }

  /** Mögliche Dubletten (FA-GYM-02); ohne Verbindung keine Prüfung (der Server prüft beim Eingang erneut). */
  async duplicates(input: GymInput): Promise<readonly DuplicateCandidate[] | null> {
    if (this.connectivity.offline()) return null;
    try {
      const response = await firstValueFrom(
        this.http.post<{ candidates: DuplicateCandidate[] }>('/api/gyms/duplicate-check', input),
      );
      return response.candidates;
    } catch (error) {
      if (unreachable(error)) return null;
      throw error;
    }
  }

  /**
   * Legt ein Gym an (FA-GYM-01): sofort lokal mit „wird übertragen“, dann als Gemeinschaftsoperation über die
   * Warteschlange, auch online. Liefert die ID; der Abgleich startet sofort.
   */
  async create(input: GymInput): Promise<string> {
    const id = crypto.randomUUID();
    const patch: Record<string, unknown> = {
      name: input.name.trim(),
      address: blankToNull(input.address),
      postalCode: blankToNull(input.postalCode),
      city: input.city.trim(),
      country: input.country,
    };
    if (input.providerId) patch['providerId'] = input.providerId;
    if (input.latitude != null && input.longitude != null) {
      patch['latitude'] = input.latitude;
      patch['longitude'] = input.longitude;
    }
    if (input.createDespiteDuplicates) patch['createDespiteDuplicates'] = true;
    await this.store.write({ entity: GYM_ENTITY, id, op: 'COMMUNITY', patch });
    void this.sync.sync();
    return id;
  }

  /**
   * Legt ein Homegym an (#89, FA-GYM-18): nur Name und Zeitzone des Geräts, wie jedes Gym über die Warteschlange. Es
   * erscheint nie in Suche oder Umkreis, nur unter „Meine Gyms“.
   */
  async createHome(name: string): Promise<string> {
    const id = crypto.randomUUID();
    const patch: Record<string, unknown> = {
      kind: 'home',
      name: name.trim(),
      timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    };
    await this.store.write({
      entity: GYM_ENTITY,
      id,
      op: 'COMMUNITY',
      patch,
      record: { ...patch, access: 'owner', status: 'active', providerId: null, city: null },
    });
    void this.sync.sync();
    return id;
  }

  /**
   * Löscht ein eigenes Homegym (#89, FA-GYM-18c), auch offline: lokal sofort ausgeblendet, auf dem Server als gelöscht
   * markiert. Mitnutzende verlieren den Zugriff; ein festes Gym wird zurückgesetzt.
   */
  async deleteHome(id: string): Promise<void> {
    if (this.homeGymId() === id) await this.setHomeGym(null);
    await this.store.write({
      entity: GYM_ENTITY,
      id,
      op: 'COMMUNITY',
      patch: { action: 'delete' },
      record: { deletedLocally: true },
    });
    void this.sync.sync();
  }

  /** Festes Gym setzen (ersetzt einen hinterlegten Anbieter) oder mit `null` entfernen. */
  setHomeGym(gymId: string | null): Promise<void> {
    return this.writePreference({ homeGymId: gymId, providerId: null });
  }

  /** Anbieter hinterlegen (ersetzt ein festes Gym) oder mit `null` entfernen. */
  setProvider(providerId: string | null): Promise<void> {
    return this.writePreference({ providerId, homeGymId: null });
  }

  /**
   * Favorit an oder aus; `false`, wenn schon die Höchstzahl erreicht ist. Die Liste kommt aus dem gespeicherten Stand
   * in der Reihe der Schreibvorgänge: Zwei schnelle Wechsel (z. B. zwei Favoriten entfernen) würden sonst beide vom
   * selben Signal-Stand ausgehen, und der zweite höbe den ersten wieder auf.
   */
  toggleFavorite(gymId: string): Promise<boolean> {
    let allowed = true;
    return this.writePreference((current) => {
      const favorites = current?.favorites ?? [];
      if (favorites.includes(gymId)) return { favorites: favorites.filter((id) => id !== gymId) };
      if (favorites.length >= MAX_FAVORITES) {
        allowed = false;
        return null;
      }
      return { favorites: [...favorites, gymId] };
    }).then(() => allowed);
  }

  /**
   * Zuletzt genutzter Standort des Anbieters (FA-GYM-24), beim Trainingsstart fortgeschrieben (#86). Nur für Gyms, die
   * der Server kennt; ohne Änderung wird nichts geschrieben.
   */
  markUsed(gym: Gym): Promise<void> {
    const providerId = gym.providerId;
    if (!providerId || gym.version === undefined || gym.status === 'merged')
      return Promise.resolve();
    return this.writePreference((current) =>
      current?.lastUsed[providerId] === gym.id
        ? null
        : { lastUsed: { ...(current?.lastUsed ?? {}), [providerId]: gym.id } },
    );
  }

  /** Klärt ein offline angelegtes Gym mit Dublette: `server` übernimmt das vorhandene, `local` legt trotzdem an. */
  resolveDuplicate(conflictId: string, choice: 'local' | 'server'): Promise<void> {
    return this.sync.resolve(conflictId, choice);
  }

  private writePreference(
    patch:
      Partial<GymPreference> | ((current: GymPreference | null) => Partial<GymPreference> | null),
  ): Promise<void> {
    const work = this.queue.then(() => this.write(patch));
    this.queue = work.catch(() => undefined);
    return work;
  }

  private async write(
    patch:
      Partial<GymPreference> | ((current: GymPreference | null) => Partial<GymPreference> | null),
  ): Promise<void> {
    const db = await this.store.database();
    const id = this.account.account()?.id ?? (await this.store.profileId());
    if (!id) return;
    const existing = (await db.records(GYM_PREFERENCE_ENTITY).get(id)) as unknown as
      GymPreference | undefined;
    const fields = typeof patch === 'function' ? patch(existing ?? null) : patch;
    if (!fields) return;
    const change = { entity: GYM_PREFERENCE_ENTITY, id, patch: fields };
    try {
      await this.store.write({ ...change, op: existing ? 'UPDATE' : 'CREATE' });
    } catch (error) {
      if (!(error instanceof LocalChangeError) || error.reason !== 'exists') throw error;
      await this.store.write({ ...change, op: 'UPDATE' });
    }
  }
}

/** Keine Antwort oder Serverfehler: wie ohne Verbindung weiter. */
function unreachable(error: unknown): boolean {
  return error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 500);
}

function byDistance(hits: GymHit[]): GymHit[] {
  return [...hits].sort((a, b) => (a.distanceMeters ?? Infinity) - (b.distanceMeters ?? Infinity));
}

function blankToNull(value: string | null | undefined): string | null {
  const trimmed = value?.trim() ?? '';
  return trimmed === '' ? null : trimmed;
}
