import { inject } from '@angular/core';
import { CanMatchFn, Router } from '@angular/router';

import { AccountService } from './account.service';

/**
 * Nur angemeldet (#42): ohne Sitzung zur Willkommensseite. Ohne Verbindung oder bei gestörtem Server (5xx,
 * z. B. während eines Deployments) bleibt die App mit den lokalen Daten nutzbar (offline zuerst, docs/02 §3.6);
 * geprüft wird beim nächsten Seitenwechsel. Nur ein 401 (`load()` liefert dann `null`) führt zur Willkommensseite.
 */
export const signedInGuard: CanMatchFn = async () => {
  const router = inject(Router);
  try {
    const account = await inject(AccountService).ensureLoaded();
    return account ? true : router.parseUrl('/welcome');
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
