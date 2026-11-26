import { inject } from '@angular/core';
import { CanMatchFn, Router } from '@angular/router';

import { AccountService } from './account.service';

/**
 * Nur angemeldet (#42): ohne Sitzung zur Willkommensseite. Ohne Verbindung oder bei gestörtem Server (5xx,
 * z. B. während eines Deployments) bleibt die App mit den lokalen Daten nutzbar (offline zuerst, docs/02 §3.6);
 * geprüft wird beim nächsten Seitenwechsel. Nur ein 401 (`load()` liefert dann `null`) führt zur Willkommensseite.
 * Wartet ein Ziel von vor der Anmeldung (`AccountService.login(returnTo)`), geht es dorthin.
 */
export const signedInGuard: CanMatchFn = async () => {
  const router = inject(Router);
  try {
    const service = inject(AccountService);
    const account = await service.ensureLoaded();
    if (!account) return router.parseUrl('/welcome');
    // Zurück zum Ziel vor der Anmeldung, z. B. einem geteilten Plan (#62)
    const target = service.takeLoginReturn();
    return target ? router.parseUrl(target) : true;
  } catch {
    return true;
  }
};

/** Willkommensseite nur ohne Anmeldung; wer angemeldet ist, landet im Dashboard. */
export const guestGuard: CanMatchFn = async () => {
  const router = inject(Router);
  try {
    const account = await inject(AccountService).ensureLoaded();
    return account ? router.parseUrl('/') : true;
  } catch {
    return true;
  }
};

/** Rolle für die Administration (Keycloak-Realmrolle, #41). */
export const ADMIN_ROLE = 'ROLE_ADMIN';

/**
 * Administration nur mit ROLE_ADMIN (#44); alle anderen landen im Dashboard. Schützt nur die Oberfläche:
 * Daten und Aktionen prüft der Server selbst (`/api/admin/**`, `/management/**`).
 */
export const adminGuard: CanMatchFn = async () => {
  const router = inject(Router);
  try {
    const account = await inject(AccountService).ensureLoaded();
    return account?.authorities.includes(ADMIN_ROLE) ? true : router.parseUrl('/');
  } catch {
    return router.parseUrl('/');
  }
};
