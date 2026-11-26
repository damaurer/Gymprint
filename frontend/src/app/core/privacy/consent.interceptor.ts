import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { Injector, inject } from '@angular/core';
import { Router } from '@angular/router';
import { tap } from 'rxjs';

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
          const router = injector.get(Router);
          const current = router.url;
          // Ein laufendes Training wird nie unterbrochen (ADR 0020); gefragt wird beim Verlassen, weil
          // `consentGuard` den Rahmen dann wieder prüft und der Stand jetzt `required` ist.
          if (!current.startsWith(CONSENT_ROUTE) && !WORKOUT_ROUTE.test(current)) {
            void router.navigate([CONSENT_ROUTE], {
              queryParams: current && current !== '/' ? { returnUrl: current } : {},
            });
          }
        }
      },
    }),
  );
};
