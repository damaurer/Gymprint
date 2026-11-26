import { DOCUMENT, Injectable, inject, signal } from '@angular/core';

import { DeviceSettingsService } from '../settings/device-settings.service';
import type { WorkoutState } from './workout';

/** Kennung der Pausen-Benachrichtigung; eine neue ersetzt die alte (`sw.ts` nutzt dieselbe). */
export const REST_NOTIFICATION_TAG = 'gp-rest';
/** Kennung der Benachrichtigung nach dem Speichern (FA-WORK-12). */
export const SAVED_NOTIFICATION_TAG = 'gp-workout-saved';
/** Aktion „Satz abschließen“ in der Benachrichtigung (`sw.ts`). */
export const COMPLETE_SET_ACTION = 'complete-set';

/**
 * Was der Service Worker für „Satz abschließen“ braucht (FA-LOG-07, E-32). Die App berechnet den nächsten Stand schon
 * beim Anzeigen mit derselben Fachlogik wie beim Tippen (Vorbelegung FR-26); der Service Worker prüft nur, dass das
 * Training noch so steht, setzt die Zeitpunkte ein und schreibt Stand und Operation in einer Transaktion.
 */
export interface RestNotificationData {
  readonly kind: 'rest';
  readonly workoutId: string;
  /** Der Stand gilt nur, solange diese Pause läuft und der Satz noch offen ist. */
  readonly guard: {
    readonly exerciseIndex: number;
    readonly setIndex: number;
    readonly restStartedAt: string;
  };
  readonly setId: string;
  /** Stand nach dem Satz; Abschlusszeit, letzte Eingabe und Pause setzt der Service Worker. */
  readonly state: WorkoutState;
  /** Pause nach diesem Satz; 0 ohne. */
  readonly restSeconds: number;
  /** Sprache für die Uhrzeit im Text. */
  readonly language: string;
  /** Benachrichtigung danach; `{end}` wird durch das Pausenende als Uhrzeit ersetzt. */
  readonly followUp: { readonly title: string; readonly body: string };
}

export interface RestNotice {
  readonly title: string;
  readonly body: string;
  /** Pause vorbei: mit Ton und Vibration des Systems, sonst still. */
  readonly alert: boolean;
  /** Ohne Daten keine Aktion (z. B. kein nächster Satz). */
  readonly data?: RestNotificationData;
  /** Beschriftung der Aktion („Satz abschließen“). */
  readonly actionTitle?: string;
}

type Permission = NotificationPermission | 'unsupported';

/** `actions`, `renotify` und `timestamp` fehlen in der DOM-Bibliothek von TypeScript. */
type ExtendedOptions = NotificationOptions & {
  actions?: { action: string; title: string }[];
  renotify?: boolean;
  timestamp?: number;
  vibrate?: number[];
};

/**
 * Systembenachrichtigungen im Training (#66, docs/02 §4.3a): Pausen-Benachrichtigung mit Pausenende als Uhrzeit,
 * nächstem Satz und, wo die Plattform Aktionen kann (Android, Chromium), „Satz abschließen“; nach dem Speichern eine
 * Benachrichtigung mit Planname, Dauer und Sätzen (FA-WORK-12). Gezeigt über den Service Worker; ohne ihn oder ohne
 * Erlaubnis läuft alles in der App weiter. Die Erlaubnis wird erst im Training erfragt, mit Erklärung.
 */
@Injectable({ providedIn: 'root' })
export class RestNotificationService {
  private readonly window = inject(DOCUMENT).defaultView;
  private readonly device = inject(DeviceSettingsService);

  readonly permission = signal<Permission>(this.readPermission());

  /**
   * Anzeigen und Schließen nacheinander: Ein noch laufendes Schließen darf eine eben gezeigte Benachrichtigung nicht
   * wieder entfernen.
   */
  private queue: Promise<void> = Promise.resolve();

  /** Frage im Training anbieten: unterstützt, noch nicht entschieden und nicht weggeklickt. */
  shouldAsk(): boolean {
    return this.permission() === 'default' && !this.device.notificationsAsked();
  }

  async request(): Promise<void> {
    this.device.notificationsAsked.set(true);
    const api = this.api();
    if (!api) return;
    try {
      this.permission.set(await api.requestPermission());
    } catch {
      this.permission.set(this.readPermission());
    }
  }

  /** „Nicht jetzt“: nicht wieder fragen; in den Systemeinstellungen bleibt es möglich. */
  decline(): void {
    this.device.notificationsAsked.set(true);
  }

  /** Ob Benachrichtigungen Aktionen zeigen können (auf iOS nicht). */
  supportsActions(): boolean {
    const api = this.api() as (typeof Notification & { maxActions?: number }) | null;
    return (api?.maxActions ?? 0) > 0;
  }

  /** Zeigt oder ersetzt die Pausen-Benachrichtigung. */
  showRest(notice: RestNotice): Promise<void> {
    return this.enqueue(() => this.doShowRest(notice));
  }

  /**
   * Schließt die Pausen-Benachrichtigung. `keepConfirmation`: die Bestätigung des Service Workers nach „Satz
   * abschließen“ („Satz 2 erfasst“, „Alle Sätze erfasst“; `data.kind` `open`) stehen lassen.
   */
  closeRest(keepConfirmation = false): Promise<void> {
    return this.enqueue(() => this.doCloseRest(keepConfirmation));
  }

  /** Nach dem Speichern (FA-WORK-12); ein Tippen öffnet `url`. */
  showSaved(title: string, body: string, url: string): Promise<void> {
    return this.enqueue(async () => {
      await this.doCloseRest();
      await this.show(title, {
        tag: SAVED_NOTIFICATION_TAG,
        body,
        icon: '/icons/icon-192.png',
        data: { kind: 'open', url },
      });
    });
  }

  private enqueue(work: () => Promise<void>): Promise<void> {
    const next = this.queue.then(work, work);
    this.queue = next.catch(() => undefined);
    return next;
  }

  private async doShowRest(notice: RestNotice): Promise<void> {
    const options: ExtendedOptions = {
      tag: REST_NOTIFICATION_TAG,
      body: notice.body,
      icon: '/icons/icon-192.png',
      silent: !notice.alert,
      renotify: notice.alert,
      requireInteraction: !notice.alert,
      data: notice.data,
    };
    if (notice.alert) options.vibrate = this.device.vibration() ? [200, 100, 200] : [];
    if (notice.data && notice.actionTitle && this.supportsActions())
      options.actions = [{ action: COMPLETE_SET_ACTION, title: notice.actionTitle }];
    await this.show(notice.title, options);
  }

  private async doCloseRest(keepConfirmation = false): Promise<void> {
    const registration = await this.registration();
    if (!registration) return;
    try {
      for (const item of await registration.getNotifications({ tag: REST_NOTIFICATION_TAG }))
        if (!keepConfirmation || (item.data as { kind?: string } | null)?.kind !== 'open')
          item.close();
    } catch {
      // Nichts zu schließen
    }
  }

  private async show(title: string, options: ExtendedOptions): Promise<void> {
    if (this.readPermission() !== 'granted') return;
    const registration = await this.registration();
    if (!registration) return;
    try {
      await registration.showNotification(title, options);
    } catch {
      // Abgelehnt oder nicht unterstützt: Die App zeigt alles selbst
    }
  }

  private async registration(): Promise<ServiceWorkerRegistration | null> {
    const container = this.window?.navigator.serviceWorker;
    if (!container || this.readPermission() !== 'granted') return null;
    try {
      return (await container.getRegistration()) ?? null;
    } catch {
      return null;
    }
  }

  private api(): typeof Notification | null {
    const api = (this.window as (Window & { Notification?: typeof Notification }) | null)
      ?.Notification;
    return api && this.window?.navigator.serviceWorker ? api : null;
  }

  private readPermission(): Permission {
    return this.api()?.permission ?? 'unsupported';
  }
}
