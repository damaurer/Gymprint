import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { Injector, inject } from '@angular/core';
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  NavigationSkipped,
  Router,
} from '@angular/router';
import { filter, take, tap } from 'rxjs';

import { CONSENT_REQUIRED_TYPE, CONSENT_ROUTE } from './privacy';
import { PrivacyService } from './privacy.service';

/** Aktives Training im Vollbild (`app.routes.ts`), nicht z. B. `/workouts`. */
const WORKOUT_ROUTE = /^\/workout(?:[/?#]|$)/;

/**
 * Lehnt der Server einen Aufruf mangels Einwilligung ab (403 `consent-required`, #45), z. B. weil während der
 * Nutzung eine neue Fassung aktiviert wurde, führt die App zur Abfrage und danach zurück. Nichts wird verworfen.
 * Im aktiven Training merkt sie sich das nur und fragt nach dem Training.
 */
export const consentInterceptor: HttpInterceptorFn = (request, next) => {
  // Router erst im Fehlerfall holen: Er hängt über TitleStrategy und Übersetzungen selbst am HttpClient
  const injector = inject(Injector);
  return next(request).pipe(
    tap({
      error: (error: unknown) => {
        if (
          error instanceof HttpErrorResponse &&
          error.status === 403 &&
          (error.error as { type?: string } | null)?.type === CONSENT_REQUIRED_TYPE
        ) {
          injector.get(PrivacyService).markRequired();
          toConsent(injector.get(Router));
        }
      },
    }),
  );
};

/**
 * Führt zur Abfrage, mit der aktuellen Seite als Ziel danach. Läuft gerade eine Navigation (etwa der Start nach der
 * Anmeldung, bei dem `signedInGuard` schon das Ziel von vor der Anmeldung eingelöst hat, z. B. einen geteilten Plan),
 * wartet sie deren Ende ab: Sonst stünde in `router.url` noch die alte Seite, die neue Navigation bräche die laufende
 * ab, und das Ziel ginge verloren. Meist führt dann schon `consentGuard` des Ziels zur Abfrage, mit Ziel.
 */
function toConsent(router: Router): void {
  if (router.currentNavigation()) {
    router.events
      .pipe(
        filter(
          (event) =>
            event instanceof NavigationEnd ||
            event instanceof NavigationCancel ||
            event instanceof NavigationError ||
            event instanceof NavigationSkipped,
        ),
        take(1),
      )
      // Eine abgebrochene Navigation kann gleich eine Umleitung starten: im nächsten Takt erneut prüfen
      .subscribe(() => setTimeout(() => toConsent(router)));
    return;
  }
  const current = router.url;
  // Ein laufendes Training wird nie unterbrochen (ADR 0020); gefragt wird beim Verlassen, weil
  // `consentGuard` den Rahmen dann wieder prüft und der Stand jetzt `required` ist.
  if (!current.startsWith(CONSENT_ROUTE) && !WORKOUT_ROUTE.test(current)) {
    void router.navigate([CONSENT_ROUTE], {
      queryParams: current && current !== '/' ? { returnUrl: current } : {},
    });
  }
}
