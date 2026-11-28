import { DOCUMENT } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ToastService } from '../../shared/ui/toast/toast.service';
import { LocalStore } from '../offline/local-store.service';
import type { RivalHistoryEntry } from './rival-overview';
import {
  RIVAL_REACTION_ENTITY,
  RIVAL_REACTION_MESSAGE,
  type RivalReactionOption,
  type RivalReactionOptions,
  type RivalReactionRecord,
} from './rival-reactions';

/** Gemerkte Auswahl im Lese-Cache: so lange, wie Mitteilungen aufbewahrt werden (90 Tage, E-69). */
const OPTIONS_TTL_MS = 90 * 24 * 60 * 60_000;
const OPTIONS_CACHE_PREFIX = 'rival-reaction-options/';
const LANGUAGES = ['de', 'en'] as const;

/** Nachricht des Service Workers, nachdem er eine Reaktion aus der Benachrichtigung in IndexedDB geschrieben hat. */
export const RIVAL_REACTION_CHANGED_MESSAGE = 'RIVAL_REACTION_CHANGED';

/**
 * Reaktionen im Client (#119, ADR 0092). Die Auswahl lädt der Server mit fertigen Texten (nur online, je Mitteilung
 * im Lese-Cache gemerkt, auch aus dem Verlauf der Übersicht (#120), damit das Blatt ohne Netz weiter wählt, auch nach einem
 * Neustart der App und für Mitteilungen, deren Blatt nie online offen war); gesetzt, geändert und
 * zurückgenommen wird lokal über die Warteschlange (`rival-reaction`, ID = Mitteilung), auch offline. Eingehende
 * Reaktionen während des Trainings meldet der Service Worker hierher; sie erscheinen als kurzer Toast oben.
 */
@Injectable({ providedIn: 'root' })
export class RivalReactionService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly toasts = inject(ToastService);
  private readonly cache = new Map<string, RivalReactionOptions>();
  private queue: Promise<unknown> = Promise.resolve();
  private listening = false;

  /** Eigene Reaktionen aus dem Spiegel, je Mitteilung. */
  private readonly records = this.store.live(
    async (db) =>
      (await db.records(RIVAL_REACTION_ENTITY).toArray()) as unknown as RivalReactionRecord[],
    [] as RivalReactionRecord[],
  );

  /** In dieser Sitzung zurückgenommen: gilt vor der Angabe des Servers, bis der Verlauf neu geladen ist. */
  private readonly withdrawn = signal<ReadonlySet<string>>(new Set());

  /**
   * Eigene Reaktion je Mitteilung nach lokalem Stand: Vorlage, oder `null`, wenn sie hier zurückgenommen wurde (auch
   * offline, bevor der Server es weiß). Fehlt die Mitteilung, gilt die Angabe des Servers.
   */
  readonly chosen = computed(() => {
    const result = new Map<string, string | null>([...this.withdrawn()].map((id) => [id, null]));
    for (const record of this.records()) result.set(record.id, record.templateId);
    return result as ReadonlyMap<string, string | null>;
  });

  private readonly document = inject(DOCUMENT);
  private readonly destroyRef = inject(DestroyRef);

  /** Meldet sich beim Service Worker an (einmal, aus dem App-Rahmen). */
  start(): void {
    if (this.listening) return;
    this.listening = true;
    const container = this.document.defaultView?.navigator.serviceWorker;
    const onMessage = (event: MessageEvent) => {
      const data = event.data as {
        type?: string;
        id?: unknown;
        title?: unknown;
        body?: unknown;
      } | null;
      if (data?.type === RIVAL_REACTION_CHANGED_MESSAGE && typeof data.id === 'string') {
        void this.store.refresh(RIVAL_REACTION_ENTITY, data.id);
      } else if (data?.type === RIVAL_REACTION_MESSAGE && typeof data.title === 'string') {
        // Während des Trainings: kurz, oben, ohne Ton und ohne die Erfassung zu blockieren (docs/04 §5.7)
        const body = typeof data.body === 'string' ? data.body : '';
        this.toasts.show(`${data.title} ${body}`.trim(), { placement: 'top', duration: 4000 });
      }
    };
    container?.addEventListener('message', onMessage);
    this.destroyRef.onDestroy(() => container?.removeEventListener('message', onMessage));
  }

  /**
   * Auswahl für eine Mitteilung in der Sprache der Oberfläche; ohne Netz die zuletzt geladene (aus dieser Sitzung oder
   * dem Lese-Cache, den der Verlauf füllt, #120), sonst Fehler.
   */
  async options(eventId: string, language: string): Promise<RivalReactionOptions> {
    const key = `${eventId}/${language}`;
    try {
      const options = await firstValueFrom(
        this.http.get<RivalReactionOptions>(
          `/api/rivals/events/${encodeURIComponent(eventId)}/reaction-options`,
          { params: { language } },
        ),
      );
      this.cache.set(key, options);
      await this.store
        .cache(OPTIONS_CACHE_PREFIX + key, options, OPTIONS_TTL_MS)
        .catch(() => undefined);
      return options;
    } catch (error) {
      // 404: Mitteilung nicht mehr erreichbar, die gemerkte Auswahl gilt nicht mehr
      if (error instanceof HttpErrorResponse && error.status === 404) throw error;
      const cached =
        this.cache.get(key) ??
        (await this.store
          .cached<RivalReactionOptions>(OPTIONS_CACHE_PREFIX + key)
          .catch(() => undefined));
      if (cached) {
        this.cache.set(key, cached);
        return cached;
      }
      throw error;
    }
  }

  /**
   * Spiegel der Auswahl (#120, ADR 0092/0093): Der Verlauf liefert zu jeder fremden Mitteilung die Reaktionen mit
   * fertigen Texten; sie landen im Lese-Cache, damit das Reaktionsblatt auch offline wählt.
   */
  async remember(entries: readonly RivalHistoryEntry[], language: string): Promise<void> {
    for (const entry of entries) {
      if (entry.own || entry.options.length === 0) continue;
      const options: RivalReactionOptions = {
        eventId: entry.id,
        recipient: entry.sender ?? '',
        kind: entry.kind,
        event: entry.text,
        occurredAt: entry.occurredAt,
        options: entry.options,
        chosen: entry.chosen,
      };
      const key = `${entry.id}/${language}`;
      this.cache.set(key, options);
      await this.store
        .cache(OPTIONS_CACHE_PREFIX + key, options, OPTIONS_TTL_MS)
        .catch(() => undefined);
    }
  }

  /** Vergisst die Auswahl zu diesen Mitteilungen (Verbindung beendet oder blockiert, #120). */
  async forget(eventIds: readonly string[]): Promise<void> {
    const keys = eventIds.flatMap((id) => LANGUAGES.map((language) => `${id}/${language}`));
    for (const key of keys) this.cache.delete(key);
    await this.store.uncache(keys.map((key) => OPTIONS_CACHE_PREFIX + key));
  }

  /** Text einer Vorlage aus einer schon geladenen Auswahl (z. B. nach einer Änderung, bevor der Verlauf neu lädt). */
  cachedOption(eventId: string, templateId: string): RivalReactionOption | null {
    for (const [key, options] of this.cache) {
      if (!key.startsWith(eventId + '/')) continue;
      const option = options.options.find((entry) => entry.templateId === templateId);
      if (option) return option;
    }
    return null;
  }

  /** Setzt oder ändert die eigene Reaktion (sofort lokal, dann über die Warteschlange). Liefert die vorige Vorlage. */
  react(eventId: string, templateId: string): Promise<string | null> {
    return this.enqueue(async () => {
      const db = await this.store.database();
      const existing = (await db.records(RIVAL_REACTION_ENTITY).get(eventId)) as
        RivalReactionRecord | undefined;
      if (existing?.templateId === templateId) return templateId;
      await this.store.write({
        entity: RIVAL_REACTION_ENTITY,
        id: eventId,
        op: existing ? 'UPDATE' : 'CREATE',
        patch: { templateId },
      });
      this.markWithdrawn(eventId, false);
      await this.rememberChosen(eventId, templateId);
      return existing?.templateId ?? null;
    });
  }

  /** Nimmt die eigene Reaktion zurück; ohne Reaktion ohne Wirkung. */
  withdraw(eventId: string): Promise<void> {
    return this.enqueue(async () => {
      const db = await this.store.database();
      if (!(await db.records(RIVAL_REACTION_ENTITY).get(eventId))) return;
      await this.store.write({ entity: RIVAL_REACTION_ENTITY, id: eventId, op: 'DELETE' });
      this.markWithdrawn(eventId, true);
      await this.rememberChosen(eventId, null);
    });
  }

  /** „Rückgängig“ im Toast: vorige Reaktion wieder setzen oder die neue zurücknehmen. */
  restore(eventId: string, previous: string | null): Promise<unknown> {
    return previous ? this.react(eventId, previous) : this.withdraw(eventId);
  }

  private markWithdrawn(eventId: string, withdrawn: boolean): void {
    this.withdrawn.update((ids) => {
      if (ids.has(eventId) === withdrawn) return ids;
      const next = new Set(ids);
      if (withdrawn) next.add(eventId);
      else next.delete(eventId);
      return next;
    });
  }

  /** Gemerkte Auswahl auf den neuen Stand bringen, damit sie offline nach einem Neustart nicht Altes zeigt. */
  private async rememberChosen(eventId: string, chosen: string | null): Promise<void> {
    for (const language of LANGUAGES) {
      const key = `${eventId}/${language}`;
      const options = this.cache.get(key);
      if (!options) continue;
      const updated = { ...options, chosen };
      this.cache.set(key, updated);
      await this.store
        .cache(OPTIONS_CACHE_PREFIX + key, updated, OPTIONS_TTL_MS)
        .catch(() => undefined);
    }
  }

  private enqueue<T>(work: () => Promise<T>): Promise<T> {
    const next = this.queue.then(work);
    this.queue = next.catch(() => undefined);
    return next;
  }
}
