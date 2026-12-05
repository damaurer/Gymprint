import { HttpInterceptorFn } from '@angular/common/http';

/** Kopfzeile der Korrelations-ID; der Server übernimmt sie (`CorrelationIdFilter`) und schreibt sie in jedes Log. */
export const REQUEST_ID_HEADER = 'X-Request-Id';

/** Nur Aufrufe an den eigenen Server, nie an fremde Adressen (z. B. Push-Dienste). */
const OWN_PATH = /^\/(?:api|management|voice)\//;

/**
 * Jede Anfrage an den eigenen Server bekommt eine eigene Korrelations-ID (TNFA-06, docs/03 B6). Der Server schreibt
 * sie in jeden Logeintrag und gibt sie in Problem Details zurück, so lassen sich Fehlerberichte zuordnen; die ID
 * enthält nichts über die Person oder die Anfrage.
 */
export const requestIdInterceptor: HttpInterceptorFn = (request, next) => {
  if (!OWN_PATH.test(request.url) || request.headers.has(REQUEST_ID_HEADER)) {
    return next(request);
  }
  return next(request.clone({ setHeaders: { [REQUEST_ID_HEADER]: newRequestId() } }));
};

function newRequestId(): string {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  // Ohne sicheren Kontext (lokal über IP) fehlt randomUUID; getRandomValues gibt es immer
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}
