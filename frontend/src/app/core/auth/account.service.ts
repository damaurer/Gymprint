import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { Account } from './account';
import { CSRF_FIELD, maskCsrfToken, readCsrfCookie } from './csrf';
import { storeCsrfToken } from './csrf-store';

/** Seiten des Servers für Anmeldung und Abmeldung (Spring Security, #42). */
export const LOGIN_URL = '/oauth2/authorization/keycloak';
export const LOGOUT_URL = '/logout';

/**
 * Hält die angemeldete Person. Die Anmeldung läuft vollständig über den Server
 * (OAuth 2.0 Authorization Code mit Keycloak, Sitzungscookie); der Browser sieht keine Tokens.
 */
@Injectable({ providedIn: 'root' })
export class AccountService {
  private readonly http = inject(HttpClient);
  private readonly accountState = signal<Account | null>(null);
  private readonly expired = signal(false);

  readonly account = this.accountState.asReadonly();
  readonly authenticated = computed(() => this.accountState() !== null);
  /**
   * Die Sitzung ist abgelaufen, während die App lief (401 auf einen API-Aufruf). Die Person und alle lokalen
   * Daten bleiben erhalten; die App bittet nur um eine erneute Anmeldung (docs/02 §3.1).
   */
  readonly sessionExpired = this.expired.asReadonly();

  private pending?: Promise<Account | null>;
  private readonly unverifiedState = signal(false);
  /**
   * Die Person konnte nicht geladen werden (offline, Server gestört): Sitzung unbekannt, nicht abgemeldet. Die App
   * arbeitet dann mit der lokalen Kopie der zuletzt angemeldeten Person weiter (#49).
   */
  readonly unverified = this.unverifiedState.asReadonly();

  /** Lädt die Person einmal je Sitzung; weitere Aufrufe teilen sich die Anfrage. */
  ensureLoaded(): Promise<Account | null> {
    this.pending ??= this.load().catch((error: unknown) => {
      this.pending = undefined;
      throw error;
    });
    return this.pending;
  }

  /** Lädt die Person; 401 bedeutet „nicht angemeldet“. Netzfehler (offline) werden weitergereicht. */
  async load(): Promise<Account | null> {
    try {
      const account = await firstValueFrom(this.http.get<Account>('/api/account'));
      this.accountState.set(account);
      this.unverifiedState.set(false);
      this.expired.set(false);
      this.rememberCsrfToken();
      this.adoptDeviceTimeZone(account);
      return account;
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 401) {
        this.accountState.set(null);
        this.unverifiedState.set(false);
        return null;
      }
      this.unverifiedState.set(true);
      throw error;
    }
  }

  /**
   * Vom Interceptor: ein API-Aufruf kam mit 401 zurück. Gilt auch, wenn die App offline gestartet ist und die
   * Person noch nicht laden konnte; sonst schlügen Übertragungen nach dem Wiederverbinden still fehl.
   */
  markSessionExpired(): void {
    if (this.authenticated() || this.unverified()) this.expired.set(true);
  }

  /** Startet die Anmeldung bei Keycloak. */
  login(): void {
    globalThis.location.assign(LOGIN_URL);
  }

  /**
   * Meldet per Formular-POST mit CSRF-Token ab. Der Server beendet die Sitzung, meldet bei Keycloak ab
   * (RP-initiiert) und Keycloak leitet zur Willkommensseite zurück.
   */
  logout(): void {
    const form = document.createElement('form');
    form.method = 'post';
    form.action = LOGOUT_URL;
    const token = readCsrfCookie();
    if (token) {
      const field = document.createElement('input');
      field.type = 'hidden';
      field.name = CSRF_FIELD;
      field.value = maskCsrfToken(token);
      form.append(field);
    }
    document.body.append(form);
    form.submit();
  }

  /**
   * Die Zeitzone kommt vom Gerät (Tagesgrenzen für Statistik und Erinnerungen, #43). Gesetzt wird sie nur, solange
   * das Profil noch keine hat; ändern lässt sie sich danach in den Einstellungen.
   */
  private adoptDeviceTimeZone(account: Account): void {
    if (account.timeZone !== null) return;
    const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (!timeZone) return;
    this.http.put<Account>('/api/account/time-zone', { timeZone }).subscribe({
      next: (updated) => this.accountState.set(updated),
      // Offline oder abgelehnt: beim nächsten Laden erneut
      error: () => undefined,
    });
  }

  private rememberCsrfToken(): void {
    const token = readCsrfCookie();
    if (token && typeof indexedDB !== 'undefined')
      void storeCsrfToken(token).catch(() => undefined);
  }
}
