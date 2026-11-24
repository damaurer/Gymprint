import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { Account } from './account';

/**
 * Hält die angemeldete Person. Die Anmeldung läuft vollständig über den Server
 * (OAuth 2.0 Authorization Code mit Keycloak, Sitzungscookie); der Browser sieht keine Tokens.
 */
@Injectable({ providedIn: 'root' })
export class AccountService {
  private readonly http = inject(HttpClient);
  private readonly accountState = signal<Account | null>(null);

  readonly account = this.accountState.asReadonly();
  readonly authenticated = computed(() => this.accountState() !== null);

  private pending?: Promise<Account | null>;

  /** Lädt die Person einmal je Sitzung; weitere Aufrufe teilen sich die Anfrage. */
  ensureLoaded(): Promise<Account | null> {
    this.pending ??= this.load().catch((error: unknown) => {
      this.pending = undefined;
      throw error;
    });
    return this.pending;
  }

  /** Lädt die Person; 401 bedeutet „nicht angemeldet“. */
  async load(): Promise<Account | null> {
    try {
      const account = await firstValueFrom(this.http.get<Account>('/api/account'));
      this.accountState.set(account);
      return account;
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 401) {
        this.accountState.set(null);
        return null;
      }
      throw error;
    }
  }

  /** Startet die Anmeldung bei Keycloak. */
  login(): void {
    globalThis.location.assign('/oauth2/authorization/keycloak');
  }
}
