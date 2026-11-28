import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { DestroyRef, Injectable, computed, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ToastService } from '../../shared/ui/toast/toast.service';
import { LocalStore } from '../offline/local-store.service';
import {
  RIVAL_REACTION_ENTITY,
  RIVAL_REACTION_MESSAGE,
  type RivalReactionOption,
  type RivalReactionOptions,
  type RivalReactionRecord,
} from './rival-reactions';

/** Nachricht des Service Workers, nachdem er eine Reaktion aus der Benachrichtigung in IndexedDB geschrieben hat. */
export const RIVAL_REACTION_CHANGED_MESSAGE = 'RIVAL_REACTION_CHANGED';

/**
 * Reaktionen im Client (#119, ADR 0092). Die Auswahl lädt der Server mit fertigen Texten (nur online, je Mitteilung
 * für die Sitzung gemerkt, damit das Blatt nach einem Verbindungsabbruch weiter wählt); gesetzt, geändert und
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

  readonly chosen = computed(
    () => new Map(this.records().map((record) => [record.id, record.templateId] as const)),
  );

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

  /** Auswahl für eine Mitteilung in der Sprache der Oberfläche; ohne Netz die zuletzt geladene, sonst Fehler. */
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
      return options;
    } catch (error) {
      const cached = this.cache.get(key);
      if (cached) return cached;
      throw error;
    }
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
      return existing?.templateId ?? null;
    });
  }

  /** Nimmt die eigene Reaktion zurück; ohne Reaktion ohne Wirkung. */
  withdraw(eventId: string): Promise<void> {
    return this.enqueue(async () => {
      const db = await this.store.database();
      if (!(await db.records(RIVAL_REACTION_ENTITY).get(eventId))) return;
      await this.store.write({ entity: RIVAL_REACTION_ENTITY, id: eventId, op: 'DELETE' });
    });
  }

  /** „Rückgängig“ im Toast: vorige Reaktion wieder setzen oder die neue zurücknehmen. */
  restore(eventId: string, previous: string | null): Promise<unknown> {
    return previous ? this.react(eventId, previous) : this.withdraw(eventId);
  }

  private enqueue<T>(work: () => Promise<T>): Promise<T> {
    const next = this.queue.then(work);
    this.queue = next.catch(() => undefined);
    return next;
  }
}
