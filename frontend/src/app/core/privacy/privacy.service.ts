import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DOCUMENT, Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ConsentStatus, PrivacyNotice } from './privacy';

const NOTICE_KEY = 'gp.privacyNotice';

/**
 * Datenschutzhinweise und Einwilligung (#45, FA-AUTH-06, FA-SET-11). Die Hinweise werden bei jedem Laden auf dem
 * Gerät gespiegelt, damit sie auch im Flugmodus lesbar sind. Der Stand der Einwilligung gehört zur Person und bleibt
 * nur im Speicher; ohne Verbindung lässt der Guard die App weiterlaufen. Die Bestätigung braucht eine Verbindung.
 */
@Injectable({ providedIn: 'root' })
export class PrivacyService {
  private readonly http = inject(HttpClient);
  private readonly storage = inject(DOCUMENT).defaultView?.localStorage;

  private readonly noticeState = signal<PrivacyNotice | null>(
    read<PrivacyNotice>(this.storage, NOTICE_KEY),
  );
  private readonly statusState = signal<ConsentStatus | null>(null);

  /** Zuletzt geladene oder gespiegelte Hinweise. */
  readonly notice = this.noticeState.asReadonly();
  /** Stand der Einwilligung seit dem letzten Laden. */
  readonly status = this.statusState.asReadonly();

  private pendingStatus?: Promise<ConsentStatus>;

  /** Lädt den Stand einmal je App-Start; Netzfehler (offline) werden weitergereicht. */
  ensureStatus(): Promise<ConsentStatus> {
    this.pendingStatus ??= this.loadStatus().catch((error: unknown) => {
      this.pendingStatus = undefined;
      throw error;
    });
    return this.pendingStatus;
  }

  async loadStatus(): Promise<ConsentStatus> {
    const status = await firstValueFrom(this.http.get<ConsentStatus>('/api/account/consent'));
    this.setStatus(status);
    return status;
  }

  /**
   * Lädt die aktuellen Hinweise und spiegelt sie. Ohne Verbindung bleibt der Spiegel; gibt es keinen, kommt
   * `null` zurück.
   */
  async loadNotice(): Promise<PrivacyNotice | null> {
    try {
      const notice = await firstValueFrom(
        this.http.get<PrivacyNotice>('/api/public/privacy-notice'),
      );
      this.noticeState.set(notice);
      write(this.storage, NOTICE_KEY, notice);
      return notice;
    } catch (error) {
      if (error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 500))
        return this.noticeState();
      throw error;
    }
  }

  /**
   * Bestätigt die gelesene Fassung. War sie schon abgelöst (409), lädt der Dienst Hinweise und Stand neu und
   * reicht den Fehler weiter, damit die Seite die neue Fassung zeigt.
   */
  async accept(noticeVersion: number): Promise<ConsentStatus> {
    try {
      const status = await firstValueFrom(
        this.http.post<ConsentStatus>('/api/account/consent', { noticeVersion }),
      );
      this.setStatus(status);
      return status;
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 409) {
        await Promise.allSettled([this.loadNotice(), this.loadStatus()]);
      }
      throw error;
    }
  }

  /** Vom Interceptor: Der Server verlangt eine (neue) Einwilligung. */
  markRequired(): void {
    this.pendingStatus = undefined;
    const status = this.statusState();
    this.setStatus({
      currentVersion: status?.currentVersion ?? null,
      acceptedVersion: status?.acceptedVersion ?? null,
      acceptedAt: status?.acceptedAt ?? null,
      required: true,
    });
  }

  private setStatus(status: ConsentStatus): void {
    this.statusState.set(status);
    this.pendingStatus = Promise.resolve(status);
  }
}

function read<T>(storage: Storage | undefined, key: string): T | null {
  try {
    const raw = storage?.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function write(storage: Storage | undefined, key: string, value: unknown): void {
  try {
    storage?.setItem(key, JSON.stringify(value));
  } catch {
    // Speicher gesperrt (privates Fenster): Die Hinweise sind dann nur online lesbar.
  }
}
