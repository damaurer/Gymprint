import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, firstValueFrom, map } from 'rxjs';

/** Adressvorschlag bzw. Ergebnis der Rückwärtssuche (#81), wie ihn `/api/geo/**` liefert. */
export interface GeoAddress {
  /** Anzeigetext, z. B. „Kraftwerk Fitness, Hohenzollernring 2, 50672 Köln, Deutschland“. */
  readonly label: string;
  /** Name eines benannten Orts (z. B. eines Studios), sonst leer. */
  readonly name: string | null;
  readonly street: string | null;
  readonly houseNumber: string | null;
  readonly postalCode: string | null;
  readonly city: string | null;
  /** ISO-3166-Code, groß (DE, AT, CH). */
  readonly country: string | null;
  readonly latitude: number;
  readonly longitude: number;
  /** Art des Treffers aus Photon (house, street, city …). */
  readonly type: string | null;
}

export interface GeoLocation {
  readonly latitude: number;
  readonly longitude: number;
}

/** Mindestlänge des Suchtexts für Vorschläge (docs/02 §3.7.11). */
export const MIN_SUGGEST_LENGTH = 3;

/** Standort für die Sortierung nach Nähe nur auf etwa einen Kilometer genau übermitteln (FR-21). */
const BIAS_DECIMALS = 2;

function round(value: number, decimals: number): number {
  const factor = 10 ** decimals;
  return Math.round(value * factor) / factor;
}

/**
 * Geokodierung über Gymprint (#81, E-23): Der Server fragt den selbst betriebenen Photon-Dienst; der Browser spricht
 * nur mit Gymprint (CSP `connect-src 'self'`). Suchtext und Standort stehen im Body, nie in der URL. Fehler (offline,
 * 503 `geo-unavailable`, 429) reicht der Dienst weiter; das Adressfeld wechselt dann still auf die Eingabe von Hand.
 */
@Injectable({ providedIn: 'root' })
export class GeocodingService {
  private readonly http = inject(HttpClient);

  /** Vorschläge zum Suchtext; mit Standort nach Nähe sortiert. Abbestellen bricht die Anfrage ab. */
  suggest(query: string, near?: GeoLocation | null): Observable<readonly GeoAddress[]> {
    const body: Record<string, unknown> = { query };
    if (near) {
      body['latitude'] = round(near.latitude, BIAS_DECIMALS);
      body['longitude'] = round(near.longitude, BIAS_DECIMALS);
    }
    return this.http
      .post<{ suggestions: GeoAddress[] }>('/api/geo/suggest', body)
      .pipe(map((response) => response.suggestions));
  }

  /** Adresse zum Standort, z. B. beim Anlegen aus der Standortbestimmung; leer, wenn dort keine bekannt ist. */
  async reverse(location: GeoLocation): Promise<GeoAddress | null> {
    const response = await firstValueFrom(
      this.http.post<{ address: GeoAddress | null }>('/api/geo/reverse', {
        latitude: location.latitude,
        longitude: location.longitude,
      }),
    );
    return response.address;
  }
}

/** Straße und Hausnummer, wie sie im Gym unter `address` stehen. */
export function streetAddress(address: GeoAddress): string | null {
  if (!address.street) return null;
  return address.houseNumber ? `${address.street} ${address.houseNumber}` : address.street;
}
