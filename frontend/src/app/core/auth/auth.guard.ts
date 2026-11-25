import { HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { CanMatchFn, Router } from '@angular/router';

import { AccountService } from './account.service';

/**
 * Nur angemeldet (#42): ohne Sitzung zur Willkommensseite. Ohne Verbindung bleibt die App mit den lokalen
 * Daten nutzbar (offline zuerst, docs/02 §3.6); geprüft wird beim nächsten Aufruf mit Verbindung.
 */
export const signedInGuard: CanMatchFn = async () => {
  const router = inject(Router);
  try {
    const account = await inject(AccountService).ensureLoaded();
    return account ? true : router.parseUrl('/welcome');
  } catch (error) {
    if (error instanceof HttpErrorResponse && error.status === 0) return true;
    throw error;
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
