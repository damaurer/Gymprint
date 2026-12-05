import { HttpClient } from '@angular/common/http';
import { Injectable, Injector, computed, effect, inject, signal, untracked } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { LANGUAGES } from '../i18n/i18n.config';
import { ShellStateService } from '../../layout/shell-state.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { LocalStore } from '../offline/local-store.service';
import { RivalReactionService } from './rival-reaction.service';
import {
  RIVAL_MUTE_ENTITY,
  type RivalBlocked,
  type RivalContacts,
  type RivalDetail,
  type RivalHistoryPage,
  type RivalMuteRecord,
  type RivalReportReason,
  unreadCount,
  withoutRival,
  withLocalMutes,
} from './rival-overview';
import { RivalService } from './rival.service';

/** Gelesenes bleibt so lange lesbar wie der Verlauf selbst (90 Tage, E-69). */
const CACHE_TTL_MS = 90 * 24 * 60 * 60_000;
const CONTACTS_KEY = 'rivals:contacts';

function historyKey(language: string, rival: string | null): string {
  return `rivals:history:${language}:${rival ?? 'all'}`;
}

/** Ergebnis eines Abrufs: Daten und ob sie aus dem Lese-Cache kommen (offline). */
export interface Loaded<T> {
  readonly value: T;
  readonly cached: boolean;
}

/**
 * Übersicht des Kontrahenten-Modus im Client (#120, ADR 0093). Kontrahenten und Verlauf kommen vom Server mit fertigen
 * Texten und liegen im Lese-Cache, damit sie offline lesbar sind (die erste Seite je Person und Sprache, 90 Tage). Die
 * Auswahl der Reaktionen kommt mit dem Verlauf und landet beim Reaktionsblatt (offline wählbar). Stummschalten und
 * Lesestand gehen über die Warteschlange (`rival-mute`, `rival-profile.readAt`); Beenden, Blockieren, Freigeben und Melden
 * nur online, weil der Server bei beiden Seiten löscht.
 */
@Injectable({ providedIn: 'root' })
export class RivalOverviewService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly rivals = inject(RivalService);
  private readonly reactions = inject(RivalReactionService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly shell = inject(ShellStateService);
  private readonly injector = inject(Injector);
  private started = false;
  private queue: Promise<unknown> = Promise.resolve();

  private readonly contactsState = signal<RivalContacts | null>(null);

  /** Eigene Stummschaltungen aus dem Spiegel, je Kontrahent. */
  readonly mutes = this.store.live(
    async (db) =>
      new Map(
        ((await db.records(RIVAL_MUTE_ENTITY).toArray()) as unknown as RivalMuteRecord[]).map(
          (record) => [record.id, record.muted] as const,
        ),
      ),
    new Map<string, boolean>(),
  );

  /** Zuletzt geladene Kontrahenten (Server oder Lese-Cache) mit dem lokalen Stand der Stummschaltung. */
  readonly contacts = computed(() => {
    const contacts = this.contactsState();
    return contacts ? { ...contacts, rivals: withLocalMutes(contacts.rivals, this.mutes()) } : null;
  });

  /** Ungelesene Mitteilungen und Reaktionen nach dem synchronisierten Lesestand. */
  readonly unread = computed(() => {
    const contacts = this.contactsState();
    return contacts && this.rivals.active()
      ? unreadCount(contacts.incoming, this.rivals.profile()?.readAt)
      : 0;
  });

  /** Punkt und Zähler in der Navigation nur bei eingeschaltetem Modus; lädt die Kontrahenten, sobald er an ist. */
  start(): void {
    if (this.started) return;
    this.started = true;
    effect(
      () => {
        const unread = this.unread();
        untracked(() => this.shell.rivalsUnread.set(unread));
      },
      { injector: this.injector },
    );
    effect(
      () => {
        const active = this.rivals.active();
        const consented = this.rivals.consented();
        this.connectivity.online();
        untracked(() => {
          // Nach Widerruf oder Ausschluss nichts mehr anzeigen; pausiert bleibt der Verlauf lesbar
          if (!consented) this.contactsState.set(null);
          else if (active || !this.contactsState()) void this.loadContacts().catch(() => undefined);
        });
      },
      { injector: this.injector },
    );
  }

  /** Kontrahenten: online vom Server (und in den Lese-Cache), sonst der zuletzt geladene Stand. */
  async loadContacts(): Promise<Loaded<RivalContacts>> {
    try {
      const value = await firstValueFrom(this.http.get<RivalContacts>('/api/rivals/contacts'));
      const previous = this.contactsState();
      this.contactsState.set(value);
      const before =
        previous ?? (await this.store.cached<RivalContacts>(CONTACTS_KEY).catch(() => undefined));
      // Hat die andere Seite beendet oder blockiert, verschwindet der gemeinsame Verlauf auch aus dem Lese-Cache
      const current = new Set(value.rivals.map((contact) => contact.id));
      for (const gone of before?.rivals.filter((contact) => !current.has(contact.id)) ?? []) {
        await this.forget(gone.id).catch(() => undefined);
      }
      await this.store.cache(CONTACTS_KEY, value, CACHE_TTL_MS).catch(() => undefined);
      return { value, cached: false };
    } catch (error) {
      const cached = await this.store.cached<RivalContacts>(CONTACTS_KEY).catch(() => undefined);
      if (!cached) throw error;
      if (!this.contactsState()) this.contactsState.set(cached);
      return { value: cached, cached: true };
    }
  }

  /** Zuletzt geladener Verlauf aus dem Lese-Cache (sofort anzeigen, bevor der Server antwortet). */
  async cachedHistory(
    language: string,
    rival: string | null,
  ): Promise<RivalHistoryPage | undefined> {
    return this.store.cached<RivalHistoryPage>(historyKey(language, rival)).catch(() => undefined);
  }

  /**
   * Eine Seite des Verlaufs (alle oder nur mit `rival`). Die erste Seite kommt in den Lese-Cache, ihre Auswahl der
   * Reaktionen zum Reaktionsblatt; offline die zuletzt geladene erste Seite.
   */
  async history(
    language: string,
    rival: string | null,
    before: string | null = null,
  ): Promise<Loaded<RivalHistoryPage>> {
    const params: Record<string, string> = { language, limit: '50' };
    if (rival) params['rival'] = rival;
    if (before) params['before'] = before;
    try {
      const value = await firstValueFrom(
        this.http.get<RivalHistoryPage>('/api/rivals/history', { params }),
      );
      if (!before) {
        await this.store
          .cache(historyKey(language, rival), value, CACHE_TTL_MS)
          .catch(() => undefined);
      }
      await this.reactions.remember(value.entries, language);
      return { value, cached: false };
    } catch (error) {
      const cached = before ? undefined : await this.cachedHistory(language, rival);
      if (!cached) throw error;
      return { value: cached, cached: true };
    }
  }

  /** Kontrahent mit Wochenvergleich (nur online; sonst aus den Kontrahenten ohne Woche). */
  detail(rival: string): Promise<RivalDetail> {
    return firstValueFrom(
      this.http.get<RivalDetail>(`/api/rivals/contacts/${encodeURIComponent(rival)}`),
    );
  }

  /** Alles bis jetzt gelesen: Lesestand über die Warteschlange, wirkt sofort auf allen Anzeigen. */
  async markRead(now: Date = new Date()): Promise<void> {
    const contacts = this.contactsState();
    if (!contacts || unreadCount(contacts.incoming, this.rivals.profile()?.readAt) === 0) return;
    await this.rivals.update({ readAt: now.toISOString() });
  }

  /** Stummschalten (FA-RIVAL-17): sofort lokal, dann über die Warteschlange; die andere Seite erfährt nichts. */
  mute(rival: string, muted: boolean): Promise<void> {
    const work = this.queue.then(async () => {
      const db = await this.store.database();
      const existing = await db.records(RIVAL_MUTE_ENTITY).get(rival);
      await this.store.write({
        entity: RIVAL_MUTE_ENTITY,
        id: rival,
        op: existing ? 'UPDATE' : 'CREATE',
        patch: { muted },
      });
    });
    this.queue = work.catch(() => undefined);
    return work;
  }

  /** Verbindung beenden (nur online); danach die Übersicht neu laden. */
  async end(rival: string): Promise<void> {
    await firstValueFrom(this.http.delete(`/api/rivals/contacts/${encodeURIComponent(rival)}`));
    await this.afterChange(rival);
  }

  /** Blockieren (nur online): beendet die Verbindung, erneutes Verbinden ist nicht möglich. */
  async block(rival: string): Promise<void> {
    await firstValueFrom(
      this.http.post(`/api/rivals/contacts/${encodeURIComponent(rival)}/block`, {}),
    );
    await this.afterChange(rival);
  }

  /** Melden (nur online); mit `end` endet die Verbindung danach. */
  async report(
    rival: string,
    reason: RivalReportReason,
    note: string,
    end: boolean,
  ): Promise<void> {
    await firstValueFrom(
      this.http.post(`/api/rivals/contacts/${encodeURIComponent(rival)}/report`, {
        reason,
        note: note.trim() || null,
        end,
      }),
    );
    if (end) await this.afterChange(rival);
  }

  blocked(): Promise<readonly RivalBlocked[]> {
    return firstValueFrom(this.http.get<RivalBlocked[]>('/api/rivals/blocked'));
  }

  async unblock(id: string): Promise<void> {
    await firstValueFrom(this.http.delete(`/api/rivals/blocked/${encodeURIComponent(id)}`));
  }

  /** Nach Beenden oder Blockieren: Person sofort aus der Liste, Verlauf mit ihr aus dem Lese-Cache, Cache neu. */
  private async afterChange(rival: string): Promise<void> {
    const contacts = this.contactsState();
    if (contacts) {
      this.contactsState.set({
        ...contacts,
        rivals: contacts.rivals.filter((contact) => contact.id !== rival),
      });
    }
    await this.forget(rival).catch(() => undefined);
    await this.loadContacts().catch(() => undefined);
  }

  /**
   * Gemeinsamer Verlauf mit einer Person ist weg (FA-RIVAL-18): ihr gefilterter Verlauf und die Auswahl der Reaktionen
   * zu ihren Mitteilungen verschwinden aus dem Lese-Cache, im Verlauf aller bleiben nur Einträge ohne sie.
   */
  private async forget(rival: string): Promise<void> {
    const events = new Set<string>();
    for (const language of LANGUAGES) {
      const filtered = await this.cachedHistory(language, rival);
      const all = await this.cachedHistory(language, null);
      for (const entry of [...(filtered?.entries ?? []), ...(all?.entries ?? [])]) {
        if (!entry.own && entry.senderId === rival) events.add(entry.id);
      }
      if (all) {
        await this.store.cache(historyKey(language, null), withoutRival(all, rival), CACHE_TTL_MS);
      }
    }
    await this.store.uncache(LANGUAGES.map((language) => historyKey(language, rival)));
    await this.reactions.forget([...events]);
  }
}
