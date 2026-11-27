import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  DOCUMENT,
  InjectionToken,
  Injectable,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { LocaleService } from '../i18n/locale.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { InstallService } from '../pwa/install.service';
import { RestNotificationService } from '../workout/rest-notification.service';
import { DeviceInfo, blockedGuide, deviceInfo, deviceLabel, fromBase64Url, sameKey } from './push';

/**
 * Zustand von Web Push auf diesem Gerät:
 * `unsupported` Browser kann kein Web Push, `ios-install` iOS außerhalb der installierten App (Installationshinweis),
 * `unavailable` Server ohne VAPID-Schlüssel, `blocked` Erlaubnis verweigert, `off` nicht abonniert, `on` abonniert.
 */
export type PushStatus = 'unsupported' | 'ios-install' | 'unavailable' | 'blocked' | 'off' | 'on';

/** Ein Gerät mit Benachrichtigungen, wie `GET /api/push/subscriptions` es liefert. */
export interface PushDevice {
  readonly id: string;
  readonly deviceLabel: string | null;
  readonly platform: string | null;
  readonly createdAt: string;
  readonly lastSuccessAt: string | null;
  /** Dieses Gerät. */
  readonly current: boolean;
}

/** Stand dieses Browsers; gilt für die Person in `account`. */
interface StoredPush {
  readonly account: string;
  /** Abonnement dieses Geräts auf dem Server. */
  readonly id: string | null;
  /** VAPID-Schlüssel, mit dem abonniert wurde. */
  readonly key: string | null;
  /** Hier oder auf einem anderen Gerät entfernt: nicht wieder von selbst abonnieren. */
  readonly optOut: boolean;
}

/** Fenster mit Service Worker, Push und Speicher; Tests setzen ein eigenes. */
export const PUSH_WINDOW = new InjectionToken<Window | null>('PUSH_WINDOW', {
  factory: () => inject(DOCUMENT).defaultView,
});

const STORAGE_KEY = 'gp.push';
const API = '/api/push';
/** So lange darf das Abmelden auf das Entfernen des Abonnements warten. */
const SIGN_OUT_TIMEOUT_MS = 3000;

/**
 * Web Push auf diesem Gerät (#91, FA-NOTI-02/-05/-06, ADR 0064). Abonniert nie mit eigener Frage: Die Erlaubnis
 * erfragt die App nur im passenden Moment mit Erklärung (erstes Training, #66; erste Erinnerung, #92) oder unter
 * Einstellungen → Geräte. Ist sie erteilt, abonniert dieses Gerät von selbst, solange es nicht entfernt wurde. Beim
 * Öffnen erneuert es das Abonnement (neuer Endpoint, VAPID-Wechsel); `sw.ts` erneuert bei `pushsubscriptionchange`.
 * Abmelden entfernt das Abonnement dieses Geräts (`beforeSignOut`).
 */
@Injectable({ providedIn: 'root' })
export class PushService {
  private readonly http = inject(HttpClient);
  private readonly view = inject(PUSH_WINDOW);
  private readonly account = inject(AccountService);
  private readonly language = inject(LocaleService).language;
  private readonly install = inject(InstallService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly notifications = inject(RestNotificationService);

  private readonly stored = signal<StoredPush | null>(this.read());
  private readonly serverKey = signal<string | null | undefined>(undefined);
  private running: Promise<void> | null = null;
  /** Die erteilte Erlaubnis wurde schon verarbeitet (kein zweites Abonnieren über den Effekt). */
  private grantSeen = false;

  readonly info: DeviceInfo = deviceInfo(
    this.view?.navigator.userAgent ?? '',
    this.view?.navigator.maxTouchPoints ?? 0,
  );
  readonly guide = blockedGuide(this.info);
  readonly supported =
    !!this.view &&
    'serviceWorker' in this.view.navigator &&
    'PushManager' in this.view &&
    'Notification' in this.view;

  /** Abonnement dieses Geräts auf dem Server; `null` ohne. */
  readonly subscriptionId = computed(() => {
    const stored = this.stored();
    return stored && stored.account === this.account.account()?.id ? stored.id : null;
  });

  readonly status = computed<PushStatus>(() => {
    if (!this.supported) return this.install.mode() === 'ios' ? 'ios-install' : 'unsupported';
    if (this.serverKey() === null) return 'unavailable';
    const permission = this.notifications.permission();
    if (permission === 'denied') return 'blocked';
    return permission === 'granted' && this.subscriptionId() ? 'on' : 'off';
  });

  constructor() {
    // Erlaubnis im Training erteilt (#66): dann gleich abonnieren
    effect(() => {
      if (this.notifications.permission() === 'granted' && !this.grantSeen)
        untracked(() => void this.refresh());
    });
  }

  /**
   * Beim Öffnen und nach erteilter Erlaubnis: Abonnement erneuern oder, wenn erlaubt und nicht entfernt, anlegen.
   * Still: Fehler (offline, Server) kommen beim nächsten Öffnen erneut.
   */
  refresh(): Promise<void> {
    if (this.notifications.permission() === 'granted') this.grantSeen = true;
    this.running ??= this.sync()
      .catch(() => undefined)
      .finally(() => (this.running = null));
    return this.running;
  }

  /**
   * „Benachrichtigungen aktivieren“: fragt nach der Erlaubnis (Klick der Person) und abonniert, auch wenn dieses
   * Gerät vorher entfernt wurde.
   */
  async enable(): Promise<PushStatus> {
    const account = this.account.account();
    if (account) this.write({ account: account.id, id: null, key: null, optOut: false });
    if (this.notifications.permission() === 'default') await this.notifications.request();
    if (this.notifications.permission() !== 'granted') return this.status();
    await this.running?.catch(() => undefined);
    await this.refresh();
    return this.status();
  }

  /** Dieses Gerät abmelden; es abonniert danach nicht mehr von selbst. */
  async disable(): Promise<void> {
    const account = this.account.account();
    if (!account) return;
    const stored = this.current(account.id);
    if (stored.id) await this.deleteOnServer(stored.id);
    await this.unsubscribeHere();
    this.write({ account: account.id, id: null, key: null, optOut: true });
  }

  async devices(): Promise<PushDevice[]> {
    const devices = await firstValueFrom(
      this.http.get<Omit<PushDevice, 'current'>[]>(`${API}/subscriptions`),
    );
    const current = this.subscriptionId();
    return devices.map((device) => ({ ...device, current: device.id === current }));
  }

  /** Ein Gerät entfernen; danach erhält es nichts mehr (FA-NOTI-05). */
  async remove(id: string): Promise<void> {
    if (id === this.subscriptionId()) return this.disable();
    await this.deleteOnServer(id);
  }

  /** „Test senden“ an alle Geräte; Anzahl der Geräte. */
  async sendTest(): Promise<number> {
    const result = await firstValueFrom(this.http.post<{ devices: number }>(`${API}/test`, {}));
    return result.devices;
  }

  /**
   * Vor dem Abmelden (#91): Abonnement dieses Geräts auf dem Server und im Browser entfernen. Offline entfernt
   * zumindest der Browser es; der Push-Dienst meldet es dem Server danach als ungültig (410). Hatte die Person
   * Benachrichtigungen auf diesem Gerät ausgeschaltet, bleibt das für ihre nächste Anmeldung vermerkt.
   */
  async beforeSignOut(): Promise<void> {
    const stored = this.stored();
    try {
      await withTimeout(
        (async () => {
          if (stored?.id) await this.deleteOnServer(stored.id).catch(() => undefined);
          await this.unsubscribeHere();
        })(),
        SIGN_OUT_TIMEOUT_MS,
      );
    } catch {
      // Abmelden geht immer vor
    }
    // Ausgeschaltet bleibt ausgeschaltet: Meldet sich dieselbe Person wieder an, abonniert das Gerät nicht von selbst
    this.write(stored?.optOut ? { ...stored, id: null, key: null } : null);
  }

  private async sync(): Promise<void> {
    if (!this.supported || this.connectivity.offline()) return;
    const account = await this.account.ensureLoaded().catch(() => null);
    if (!account) return;
    const registration = await this.view?.navigator.serviceWorker.getRegistration();
    let stored = this.stored();
    if (stored && stored.account !== account.id) {
      // Andere Person auf diesem Browser ohne Abmelden: deren Abonnement gilt hier nicht mehr
      await registration?.pushManager
        .getSubscription()
        .then((s) => s?.unsubscribe())
        .catch(() => undefined);
      stored = null;
    }
    stored ??= { account: account.id, id: null, key: null, optOut: false };
    this.write(stored);

    const key = await this.loadKey();
    if (!key || !registration || this.notifications.permission() !== 'granted') return;
    if (!stored.id && stored.optOut) return;

    let subscription = await registration.pushManager.getSubscription();
    if (subscription && !sameKey(subscription.options.applicationServerKey, key)) {
      // VAPID-Schlüssel gewechselt: Das alte Abonnement nimmt der Push-Dienst nicht mehr an
      await subscription.unsubscribe().catch(() => undefined);
      subscription = null;
    }
    subscription ??= await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: fromBase64Url(key),
    });

    try {
      const saved = await this.register(subscription, stored.id);
      this.write({ account: account.id, id: saved.id, key, optOut: false });
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 404) {
        // Auf einem anderen Gerät entfernt: hier ebenfalls aus, nicht von selbst neu
        await subscription.unsubscribe().catch(() => undefined);
        this.write({ account: account.id, id: null, key: null, optOut: true });
        return;
      }
      throw error;
    }
  }

  private async register(
    subscription: PushSubscription,
    id: string | null,
  ): Promise<{ id: string }> {
    const json = subscription.toJSON();
    return firstValueFrom(
      this.http.post<{ id: string }>(`${API}/subscriptions`, {
        ...(id ? { id } : {}),
        endpoint: subscription.endpoint,
        keys: { p256dh: json.keys?.['p256dh'], auth: json.keys?.['auth'] },
        deviceLabel: deviceLabel(this.info, await this.model()),
        platform: this.info.platform,
        language: this.language() === 'en' ? 'en' : 'de',
      }),
    );
  }

  private async loadKey(): Promise<string | null> {
    try {
      const { publicKey } = await firstValueFrom(
        this.http.get<{ publicKey: string }>(`${API}/vapid-public-key`),
      );
      this.serverKey.set(publicKey);
      return publicKey;
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 503) this.serverKey.set(null);
      return null;
    }
  }

  private async deleteOnServer(id: string): Promise<void> {
    try {
      await firstValueFrom(this.http.delete(`${API}/subscriptions/${encodeURIComponent(id)}`));
    } catch (error) {
      if (!(error instanceof HttpErrorResponse && error.status === 404)) throw error;
    }
  }

  private async unsubscribeHere(): Promise<void> {
    const registration = await this.view?.navigator.serviceWorker?.getRegistration();
    const subscription = await registration?.pushManager?.getSubscription();
    await subscription?.unsubscribe().catch(() => undefined);
  }

  /** Gerätemodell aus den User-Agent-Hinweisen (Chromium auf Android), sonst `null`. */
  private async model(): Promise<string | null> {
    const hints = (
      this.view?.navigator as Navigator & {
        userAgentData?: { getHighEntropyValues(keys: string[]): Promise<{ model?: string }> };
      }
    ).userAgentData;
    try {
      return (await hints?.getHighEntropyValues(['model']))?.model ?? null;
    } catch {
      return null;
    }
  }

  private current(account: string): StoredPush {
    const stored = this.stored();
    return stored?.account === account ? stored : { account, id: null, key: null, optOut: false };
  }

  private read(): StoredPush | null {
    try {
      const parsed = JSON.parse(
        this.view?.localStorage.getItem(STORAGE_KEY) ?? 'null',
      ) as Partial<StoredPush> | null;
      if (!parsed || typeof parsed.account !== 'string') return null;
      return {
        account: parsed.account,
        id: typeof parsed.id === 'string' ? parsed.id : null,
        key: typeof parsed.key === 'string' ? parsed.key : null,
        optOut: parsed.optOut === true,
      };
    } catch {
      return null;
    }
  }

  private write(value: StoredPush | null): void {
    this.stored.set(value);
    try {
      if (value) this.view?.localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
      else this.view?.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Speicher gesperrt: gilt nur für diese Sitzung
    }
  }
}

function withTimeout<T>(work: Promise<T>, ms: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('timeout')), ms);
    work.then(
      (value) => {
        clearTimeout(timer);
        resolve(value);
      },
      (error: unknown) => {
        clearTimeout(timer);
        reject(error instanceof Error ? error : new Error(String(error)));
      },
    );
  });
}
