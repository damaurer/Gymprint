import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { consented } from './rival';
import { RivalService } from './rival.service';

/**
 * `/rivals/...` nur mit gültiger Einwilligung und ohne Ausschluss (#115, docs/02 §4.3); sonst zum Einschalten in drei
 * Schritten. `connect` merkt sich das Ziel, damit es nach der Zustimmung gleich weitergeht.
 */
export const rivalConsentGuard: CanActivateFn = async (_route, state) => {
  const rivals = inject(RivalService);
  const router = inject(Router);
  if (consented(await rivals.currentStatus())) return true;
  const next = state.url.startsWith('/rivals/connect') ? 'connect' : null;
  return router.createUrlTree(['/rivals/consent'], { queryParams: next ? { next } : {} });
};

/**
 * `/rivals/connect` zusätzlich nur bei eingeschaltetem Modus; pausiert führt der Weg über die Einstellungen, wo sich der
 * Modus wieder einschalten lässt.
 */
export const rivalActiveGuard: CanActivateFn = async () => {
  const rivals = inject(RivalService);
  const router = inject(Router);
  return (await rivals.currentStatus()) === 'active'
    ? true
    : router.createUrlTree(['/settings/rivals']);
};
