import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, Injector, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { FirstRenderService } from '../performance/first-render.service';
import { Account } from './account';
import { CSRF_FIELD, maskCsrfToken, readCsrfCookie } from './csrf';
import { storeCsrfToken } from './csrf-store';
import { rememberSession } from './session-hint';

/** Seiten des Servers für Anmeldung und Abmeldung (Spring Security, #42). */
export const LOGIN_URL = '/oauth2/authorization/keycloak';
/** Passkey einrichten (ADR 0120): Aktion in Keycloak, danach leitet der Server auf `/settings?passkey=<Ergebnis>`. */
export const PASSKEY_SETUP_URL = `${LOGIN_URL}?kc_action=webauthn-register-passwordless`;
export const LOGOUT_URL = '/logout';
/** Schlüssel im `sessionStorage` für das Ziel nach der Anmeldung. */
export const LOGIN_RETURN_KEY = 'gymprint.loginReturn';
/** Zuletzt gesehene Zeitzone dieses Geräts (`localStorage`), um eine Reise zu erkennen (#92). */
export const DEVICE_TIME_ZONE_KEY = 'gp.deviceTimeZone';

/** Nur Pfade dieser App, nie eine fremde Adresse (`//host`, `https:`). */
function isOwnPath(path: string): boolean {
  return path.startsWith('/') && !path.startsWith('//') && !path.startsWith('/\\');
}

/**
 * Hält die angemeldete Person. Die Anmeldung läuft vollständig über den Server
 * (OAuth 2.0 Authorization Code mit Keycloak, Sitzungscookie); der Browser sieht keine Tokens.
 */
@Injectable({ providedIn: 'root' })
export class AccountService {
  private readonly http = inject(HttpClient);
  private readonly injector = inject(Injector);
  private readonly accountState = signal<Account | null>(null);
  private readonly expired = signal(false);

  readonly account = this.accountState.asReadonly();
  readonly authenticated = computed(() => this.accountState() !== null);
  /** Administration (ROLE_ADMIN, wie `ADMIN_ROLE` im Guard): Einstieg in der Navigation. */
  readonly isAdmin = computed(
    () => this.accountState()?.authorities.includes('ROLE_ADMIN') ?? false,
  );
  /**
   * Die Sitzung ist abgelaufen, während die App lief (401 auf einen API-Aufruf). Die Person und alle lokalen
   * Daten bleiben erhalten; die App bittet nur um eine erneute Anmeldung (docs/02 §3.1).
   */
  readonly sessionExpired = this.expired.asReadonly();

  private pending?: Promise<Account | null>;
  private readonly unverifiedState = signal(false);
  private readonly adoptedZone = signal<string | null>(null);

  /**
   * Zeitzone, die die App gerade vom Gerät übernommen hat, weil sich die des Geräts geändert hat (Reise, #92); die
   * Shell zeigt dazu einen kurzen Hinweis. `null` ohne Änderung.
   */
  readonly timeZoneAdopted = this.adoptedZone.asReadonly();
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
      rememberSession(true);
      // Nach der ersten Seite (#278): Die Zeitzone des Geräts zu lesen lädt die Zeitzonendaten der Intl-API, beim
      // ersten Besuch auf einem langsamen Gerät spürbar vor dem ersten Bild
      void this.injector
        .get(FirstRenderService)
        .whenDone.then(() => this.adoptDeviceTimeZone(account));
      return account;
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 401) {
        rememberSession(false);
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

  /**
   * Startet die Anmeldung bei Keycloak. Mit `returnTo` (eigener Pfad, z. B. ein geteilter Plan, #62) geht es nach der
   * Anmeldung dorthin zurück: Der Server leitet immer auf `/`, `signedInGuard` holt das Ziel aus dem Tab-Speicher.
   */
  login(returnTo?: string): void {
    if (returnTo && isOwnPath(returnTo)) {
      try {
        globalThis.sessionStorage.setItem(LOGIN_RETURN_KEY, returnTo);
      } catch {
        // Ohne Speicher (privater Modus mit Sperre): Anmeldung trotzdem, nur ohne Rückkehr
      }
    }
    // Nach der Anmeldung leitet der Server auf `/`: dessen Bausteine schon beim Start laden (#258)
    rememberSession(true);
    globalThis.location.assign(LOGIN_URL);
  }

  /** Passkey einrichten (ADR 0120): Keycloak fragt nach Fingerabdruck, Face ID oder Displaysperre und kehrt zurück. */
  setUpPasskey(): void {
    globalThis.location.assign(PASSKEY_SETUP_URL);
  }

  /** Ziel nach der Anmeldung, einmalig; danach ist es gelöscht. */
  takeLoginReturn(): string | null {
    try {
      const target = globalThis.sessionStorage.getItem(LOGIN_RETURN_KEY);
      globalThis.sessionStorage.removeItem(LOGIN_RETURN_KEY);
      return target && isOwnPath(target) ? target : null;
    } catch {
      return null;
    }
  }

  /**
   * Meldet per Formular-POST mit CSRF-Token ab. Der Server beendet die Sitzung, meldet bei Keycloak ab
   * (RP-initiiert) und Keycloak leitet zur Willkommensseite zurück.
   */
  logout(): void {
    rememberSession(false);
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

  /** Zeitzone von Hand ändern (Einstellungen → Erinnerungen, #92); nur online. */
  async changeTimeZone(timeZone: string): Promise<Account> {
    const updated = await firstValueFrom(
      this.http.put<Account>('/api/account/time-zone', { timeZone }),
    );
    this.accountState.set(updated);
    return updated;
  }

  /**
   * Die Zeitzone kommt vom Gerät (Tagesgrenzen für Statistik und Erinnerungen, #43, FA-NOTI-03). Hat das Profil noch
   * keine, gilt die des Geräts. Danach übernimmt die App eine neue Zeitzone nur, wenn sich die des Geräts seit dem
   * letzten Start geändert hat (Reise), mit kurzem Hinweis; eine von Hand gewählte Zeitzone bleibt sonst stehen.
   */
  private adoptDeviceTimeZone(account: Account): void {
    const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (!timeZone) return;
    const lastSeen = readStorage(DEVICE_TIME_ZONE_KEY);
    writeStorage(DEVICE_TIME_ZONE_KEY, timeZone);
    const changed = lastSeen !== null && lastSeen !== timeZone;
    if (account.timeZone !== null && (!changed || account.timeZone === timeZone)) return;
    this.http.put<Account>('/api/account/time-zone', { timeZone }).subscribe({
      next: (updated) => {
        this.accountState.set(updated);
        if (account.timeZone !== null) this.adoptedZone.set(timeZone);
      },
      // Offline oder abgelehnt: beim nächsten Laden erneut
      error: () => {
        if (lastSeen !== null) writeStorage(DEVICE_TIME_ZONE_KEY, lastSeen);
        else removeStorage(DEVICE_TIME_ZONE_KEY);
      },
    });
  }

  private rememberCsrfToken(): void {
    const token = readCsrfCookie();
    if (token && typeof indexedDB !== 'undefined')
      void storeCsrfToken(token).catch(() => undefined);
  }
}

function readStorage(key: string): string | null {
  try {
    return globalThis.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key: string, value: string): void {
  try {
    globalThis.localStorage.setItem(key, value);
  } catch {
    // Ohne Speicher (privater Modus): keine Reise-Erkennung
  }
}

function removeStorage(key: string): void {
  try {
    globalThis.localStorage.removeItem(key);
  } catch {
    // wie oben
  }
}
