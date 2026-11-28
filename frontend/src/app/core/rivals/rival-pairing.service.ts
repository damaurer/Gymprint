import { HttpClient } from '@angular/common/http';
import { Injectable, InjectionToken, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { SseParser } from '../coach/coach-stream';
import { type Pairing, type PairingDisplay, type PairingNotice, toNotice } from './rival-pairing';

/** Austauschbares `fetch` für den Ereignisstrom (Tests spielen Ströme vor). */
export const PAIRING_FETCH = new InjectionToken<typeof fetch>('PAIRING_FETCH', {
  providedIn: 'root',
  factory: () => (input, init) => globalThis.fetch(input, init),
});

/** Der Strom ist offen (erstes Element) oder ein Ereignis kam an. */
export type PairingStreamItem = { readonly type: 'open' } | PairingNotice;

/** Der Server hat den Strom abgelehnt (z. B. 409 Modus aus). */
export class PairingStreamError extends Error {
  constructor(readonly status: number) {
    super(`pairing stream ${status}`);
  }
}

const BASE = '/api/rivals/pairing';

/**
 * Aufrufe zum Verbinden (#117, ADR 0090) gegen `/api/rivals/pairing` aus #116. Token und Zahlencode gehen nur im Body,
 * nie in der URL; alles geht nur online. Der Ereignisstrom läuft wie beim Trainer über `fetch` (Cookies, Abbruch per
 * `AbortSignal`).
 */
@Injectable({ providedIn: 'root' })
export class RivalPairingService {
  private readonly http = inject(HttpClient);
  private readonly fetchFn = inject(PAIRING_FETCH);

  /** „Meinen Code zeigen“: neue Anzeige mit QR-Token und Zahlencode. */
  startDisplay(): Promise<PairingDisplay> {
    return firstValueFrom(this.http.post<PairingDisplay>(`${BASE}/displays`, {}));
  }

  /** Nächster QR-Token derselben Anzeige. */
  nextToken(displayId: string): Promise<PairingDisplay> {
    return firstValueFrom(
      this.http.post<PairingDisplay>(`${BASE}/displays/${encodeURIComponent(displayId)}/token`, {}),
    );
  }

  /** Code ausgeblendet oder Bildschirm verlassen: Token sofort ungültig. Fehler sind egal. */
  stopDisplay(displayId: string): void {
    this.http
      .delete(`${BASE}/displays/${encodeURIComponent(displayId)}`)
      .subscribe({ error: () => undefined });
  }

  /** QR-Token (aus dem Fragment) oder Zahlencode einlösen. */
  redeem(secret: { token: string } | { code: string }): Promise<Pairing> {
    return firstValueFrom(this.http.post<Pairing>(`${BASE}/redeem`, secret));
  }

  get(pairingId: string): Promise<Pairing> {
    return firstValueFrom(this.http.get<Pairing>(`${BASE}/${encodeURIComponent(pairingId)}`));
  }

  confirm(pairingId: string): Promise<Pairing> {
    return firstValueFrom(
      this.http.post<Pairing>(`${BASE}/${encodeURIComponent(pairingId)}/confirm`, {}),
    );
  }

  async decline(pairingId: string): Promise<void> {
    await firstValueFrom(this.http.post(`${BASE}/${encodeURIComponent(pairingId)}/decline`, {}));
  }

  /**
   * Ereignisstrom der Person, bis der Server ihn schließt oder `signal` abbricht. Zuerst `{ type: 'open' }`, sobald der
   * Server angenommen hat; danach `scanned`, `confirmed`, `connected` und `not-connected`.
   */
  async *events(signal: AbortSignal): AsyncGenerator<PairingStreamItem> {
    const response = await this.fetchFn(`${BASE}/events`, {
      headers: { Accept: 'text/event-stream' },
      credentials: 'same-origin',
      cache: 'no-store',
      signal,
    });
    if (!response.ok || !response.body) throw new PairingStreamError(response.status);
    yield { type: 'open' };
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    const parser = new SseParser();
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done) return;
        for (const event of parser.feed(value)) {
          const notice = toNotice(event.type, event.data);
          if (notice) yield notice;
        }
      }
    } finally {
      await reader.cancel().catch(() => undefined);
    }
  }
}
