import { DOCUMENT, InjectionToken, inject } from '@angular/core';

/** Standort für genau eine Abfrage (#82); nie gespeichert. */
export interface OneTimeLocation {
  readonly latitude: number;
  readonly longitude: number;
  /** Genauigkeit in Metern. */
  readonly accuracy: number;
}

/** Grund, warum es keinen Standort gibt. */
export type LocationFailure = 'denied' | 'unavailable';

export class LocationError extends Error {
  constructor(readonly reason: LocationFailure) {
    super(reason);
    this.name = 'LocationError';
  }
}

/**
 * Fragt den Standort einmal ab (Geolocation-API, höchstens 10 s, darf eine Minute alt sein). Die Freigabe gilt nur für
 * diese Abfrage; die dauerhafte Zustimmung zur automatischen Erkennung hält `CurrentGymService` (#86). In Tests ersetzt.
 */
export const CURRENT_LOCATION = new InjectionToken<() => Promise<OneTimeLocation>>(
  'CURRENT_LOCATION',
  {
    factory: () => {
      const geolocation = inject(DOCUMENT).defaultView?.navigator.geolocation;
      return () =>
        new Promise<OneTimeLocation>((resolve, reject) => {
          if (!geolocation) {
            reject(new LocationError('unavailable'));
            return;
          }
          geolocation.getCurrentPosition(
            (position) =>
              resolve({
                latitude: position.coords.latitude,
                longitude: position.coords.longitude,
                accuracy: position.coords.accuracy,
              }),
            (error) =>
              reject(
                new LocationError(
                  error.code === error.PERMISSION_DENIED ? 'denied' : 'unavailable',
                ),
              ),
            { enableHighAccuracy: false, timeout: 10_000, maximumAge: 60_000 },
          );
        });
    },
  },
);

/** Auf drei Nachkommastellen (etwa 100 m), wie Client und Server es für die Umkreisabfrage vereinbaren (ADR 0053). */
export function roundLocation(value: number): number {
  return Math.round(value * 1000) / 1000;
}
