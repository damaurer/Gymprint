import { HttpClient } from '@angular/common/http';
import { InjectionToken, Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { BillingStatus } from './billing';

/** Öffnet eine Seite von Stripe im selben Fenster (in Tests ersetzt). */
export const OPEN_STRIPE = new InjectionToken<(url: string) => void>('OPEN_STRIPE', {
  factory: () => (url) => globalThis.location.assign(url),
});

interface Redirect {
  readonly url: string;
}

/**
 * Abrechnung der eigenen Person (#255, ADR 0112): Zustand laden, Stripe Checkout zum Hinterlegen eines
 * Zahlungsmittels und das Customer Portal öffnen. Beide Seiten hostet Stripe; Gymprint bekommt nur deren Adresse und
 * leitet die ganze Seite dorthin (kein Einbetten, keine Zahlungsdaten im Client). Nur online.
 */
@Injectable({ providedIn: 'root' })
export class BillingService {
  private readonly http = inject(HttpClient);

  status(): Promise<BillingStatus> {
    return firstValueFrom(this.http.get<BillingStatus>('/api/billing'));
  }

  /** Adresse von Stripe Checkout; die Person bestätigt dabei die Fassung der Nutzungsvereinbarung. */
  async checkoutUrl(termsVersion: number): Promise<string> {
    const answer = await firstValueFrom(
      this.http.post<Redirect>('/api/billing/checkout', { termsVersion }),
    );
    return stripeUrl(answer.url);
  }

  /** Adresse des Customer Portals. */
  async portalUrl(): Promise<string> {
    const answer = await firstValueFrom(this.http.post<Redirect>('/api/billing/portal', {}));
    return stripeUrl(answer.url);
  }
}

/** Nur Adressen über HTTPS werden geöffnet (Antwort des eigenen Servers, trotzdem geprüft). */
export function stripeUrl(url: string): string {
  const parsed = new URL(url);
  if (parsed.protocol !== 'https:') throw new Error('billing redirect must use https');
  return parsed.toString();
}
