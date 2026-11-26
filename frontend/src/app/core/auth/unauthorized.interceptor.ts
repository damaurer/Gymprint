import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { tap } from 'rxjs';

import { AccountService } from './account.service';

/**
 * Antwortet die API mit 401, ist die Sitzung abgelaufen (#42). Der Interceptor löscht nichts: Gepufferte
 * Trainingsdaten und Einstellungen bleiben im Gerät und gehen nach der erneuten Anmeldung hinaus (docs/02 §3.1).
 * Die App zeigt nur „Bitte erneut anmelden“. `/management/**` gehört dazu, weil die Administration die
 * Betriebsansichten direkt aus Actuator liest (#44).
 */
export const unauthorizedInterceptor: HttpInterceptorFn = (request, next) => {
  const account = inject(AccountService);
  return next(request).pipe(
    tap({
      error: (error: unknown) => {
        if (
          error instanceof HttpErrorResponse &&
          error.status === 401 &&
          (request.url.startsWith('/api/') || request.url.startsWith('/management/'))
        ) {
          account.markSessionExpired();
        }
      },
    }),
  );
};
