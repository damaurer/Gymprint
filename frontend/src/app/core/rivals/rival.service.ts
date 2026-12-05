import { HttpClient } from '@angular/common/http';
import { Injectable, Injector, computed, effect, inject, untracked } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ShellStateService } from '../../layout/shell-state.service';
import { AccountService } from '../auth/account.service';
import { LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import {
  RIVAL_CONSENT_VERSION,
  RIVAL_PROFILE_ENTITY,
  type RivalProfile,
  type RivalStatus,
  type RivalSettingsPatch,
  consented,
  rivalStatus,
} from './rival';
import type { RivalFeedEntry } from './rival-events';

/** Antwort von `GET /api/rivals/preview` (`RivalProfileService.PreviewDto`): fertige Texte, nie das Geschlecht. */
export interface RivalPreview {
  readonly name: string | null;
  readonly sender: string;
  readonly reaction: string;
  readonly form: string;
}

/** Antwort von `GET /api/rivals` (`RivalProfileService.OverviewDto`). */
export interface RivalOverview {
  readonly status: string;
  readonly rivals: number;
  readonly blocked: number;
}

/**
 * Kontrahenten-Modus im Client (#115, ADR 0088). Der Stand kommt aus dem Spiegel `rival-profile` (auch offline);
 * Einstellungen und Pausieren gehen über die Warteschlange. Einwilligung und Widerruf gehen nur online, weil der Server
 * die Fassung prüft bzw. auch bei den Kontrahenten löscht; danach holt der Abgleich den neuen Stand.
 */
@Injectable({ providedIn: 'root' })
export class RivalService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly account = inject(AccountService);
  private readonly shell = inject(ShellStateService);
  private readonly injector = inject(Injector);
  private queue: Promise<unknown> = Promise.resolve();
  private started = false;

  /** Gespiegeltes Profil; `null` ohne Profil (nie eingewilligt). `undefined`, solange die Datenbank lädt. */
  readonly profile = this.store.live(
    async (db) =>
      ((await db
        .records(RIVAL_PROFILE_ENTITY)
        .toCollection()
        .first()) as unknown as RivalProfile) ?? null,
    undefined as RivalProfile | null | undefined,
  );

  readonly loaded = computed(() => this.profile() !== undefined);
  readonly status = computed(() => rivalStatus(this.profile()));
  readonly consented = computed(() => consented(this.status()));
  readonly active = computed(() => this.status() === 'active');

  /** Navigation zeigt „Kontrahenten“ nur bei eingeschaltetem Modus; sonst führt der Weg über die Einstellungen. */
  start(): void {
    if (this.started) return;
    this.started = true;
    effect(
      () => {
        const active = this.active();
        untracked(() => this.shell.rivalsEnabled.set(active));
      },
      { injector: this.injector },
    );
  }

  /** Aktueller Zustand direkt aus der lokalen Datenbank (Guards beim direkten Aufruf, bevor `profile` geladen ist). */
  async currentStatus(): Promise<RivalStatus> {
    try {
      const db = await this.store.database();
      return rivalStatus(
        ((await db
          .records(RIVAL_PROFILE_ENTITY)
          .toCollection()
          .first()) as unknown as RivalProfile) ?? null,
      );
    } catch {
      return rivalStatus(this.profile());
    }
  }

  /** Vorschau für die Schritte 2 und 3 in der Sprache der Oberfläche (nur online). */
  preview(language: string): Promise<RivalPreview> {
    return firstValueFrom(
      this.http.get<RivalPreview>('/api/rivals/preview', { params: { language } }),
    );
  }

  overview(): Promise<RivalOverview> {
    return firstValueFrom(this.http.get<RivalOverview>('/api/rivals'));
  }

  /**
   * Mitteilungen der Kontrahenten für die Liste unter `/rivals` (#118, nur online): Texte fertig in der Sprache der
   * Oberfläche, Kontrahenten mit Pause, Sperre oder ohne Verbindung fehlen.
   */
  events(language: string): Promise<readonly RivalFeedEntry[]> {
    return firstValueFrom(
      this.http.get<RivalFeedEntry[]>('/api/rivals/events', { params: { language } }),
    );
  }

  /** „Zustimmen und einschalten“ in der Fassung dieses Clients (nur online). */
  async consent(shareValues: boolean): Promise<void> {
    await firstValueFrom(
      this.http.post('/api/rivals/consent', { version: RIVAL_CONSENT_VERSION, shareValues }),
    );
    await this.sync.sync();
  }

  /** „Widerrufen und löschen“ (E-71, nur online): beendet alle Verbindungen und löscht eigene Mitteilungen. */
  async revoke(): Promise<void> {
    await firstValueFrom(this.http.post('/api/rivals/consent/revoke', {}));
    await this.sync.sync();
  }

  /** Einstellungen und Pausieren: wirken sofort auf diesem Gerät und gehen über die Warteschlange, auch offline. */
  update(patch: RivalSettingsPatch): Promise<void> {
    const work = this.queue.then(async () => {
      const id = this.account.account()?.id ?? (await this.store.profileId());
      if (!id || !this.profile()) return;
      await this.store.write({ entity: RIVAL_PROFILE_ENTITY, id, op: 'UPDATE', patch });
    });
    this.queue = work.catch(() => undefined);
    return work;
  }
}
