import { inject } from '@angular/core';
import { CanMatchFn, Router } from '@angular/router';

import { CONSENT_ROUTE } from './privacy';
import { PrivacyService } from './privacy.service';

/**
 * Einwilligung erteilt (#45, docs/02 §4.3): Ohne Bestätigung der aktuellen Hinweise geht es zur Abfrage, danach
 * zurück zum Ziel. Ohne Verbindung oder bei gestörtem Server gilt die zuletzt bestätigte Fassung weiter, damit ein Training nie blockiert;
 * gefragt wird beim nächsten Start mit Verbindung. Ohne Sitzung entscheidet `signedInGuard`.
 */
export const consentGuard: CanMatchFn = async () => {
  const router = inject(Router);
  try {
    const status = await inject(PrivacyService).ensureStatus();
    if (!status.required) return true;
    const target = router.currentNavigation()?.extractedUrl.toString();
    return router.createUrlTree([CONSENT_ROUTE], {
      queryParams: target && target !== '/' ? { returnUrl: target } : {},
    });
  } catch {
    // Ohne Verbindung, bei gestörtem Server (5xx, z. B. während eines Deployments) oder ohne Sitzung (401) nie
    // blockieren, wie `signedInGuard`: Fachdaten schützt der Server selbst (403 consent-required).
    return true;
  }
};
