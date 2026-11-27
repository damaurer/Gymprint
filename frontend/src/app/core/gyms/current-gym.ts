import { type Gym, type GymPreference, distanceMeters } from './gym';

/**
 * Regeln zur Bestimmung des aktuellen Gyms (#86, docs/02 §3.7.13, ADR 0059): wann ein Gym „am Standort“ liegt
 * (FR-22, E-21), wie aus den Treffern eine Entscheidung wird (FA-GYM-22, FA-GYM-23) und was ohne Bestimmung
 * vorausgewählt ist (FA-GYM-24). Ohne Angular, damit die Tabelle in `current-gym.spec.ts` sie vollständig prüft.
 */

/** Art der Bestimmung wie `GymSource` auf dem Server. */
export type GymSource = 'location' | 'chosen' | 'fixed' | 'none';

export const GYM_SOURCES: readonly GymSource[] = ['location', 'chosen', 'fixed', 'none'];

/** Das Gym, in dem gerade trainiert wird; `gymId` leer = ohne Gym. */
export interface CurrentGym {
  readonly gymId: string | null;
  readonly source: GymSource;
}

/** Umkreis um die Koordinaten eines Gyms (FR-22, E-21: Startwert 150 m). */
export const AT_GYM_RADIUS_METERS = 150;
/** Ab dieser gemeldeten Genauigkeit gilt die Bestimmung als unsicher (FA-GYM-23): Auswahl statt Entscheidung. */
export const UNCERTAIN_ACCURACY_METERS = 300;
/** Bei unsicherer Ortung bietet die Auswahl Gyms bis zu dieser Entfernung an. */
export const CHOICE_RADIUS_METERS = 2000;
/** Höchstzahl der Gyms in der Auswahl. */
export const MAX_CHOICES = 5;
/** Wartezeit auf den Standort (docs/02 §3.7.13); danach bleibt das bisherige Gym. */
export const DETECTION_TIMEOUT_MS = 5000;
/** Neue Bestimmung beim Zurückkehren in die App nach so langer Zeit im Hintergrund. */
export const RETURN_AFTER_MS = 30 * 60_000;
/**
 * So lange gilt ein selbst gewähltes oder erkanntes Gym (auch „ohne Gym“); danach ist wieder das feste Gym bzw. der
 * zuletzt genutzte Standort des Anbieters vorausgewählt. Ein Besuch im Gym dauert kaum länger.
 */
export const CHOICE_VALID_MS = 6 * 60 * 60_000;

/** Treffer mit Entfernung, lokal aus dem Spiegel oder vom Server (`/api/gyms/nearby`). */
export interface GymDistance {
  readonly gym: Gym;
  readonly distanceMeters: number;
}

/**
 * Ergebnis einer Bestimmung: `known` setzt ohne Rückfrage (festes Gym oder ein Standort des Anbieters), `other` setzt
 * mit Hinweis und „Ändern“, `choice` bietet die nächstgelegenen an, `none` lässt das bisherige Gym und bietet „Gym hier
 * anlegen“ an.
 */
export type Detection =
  | { readonly kind: 'known'; readonly gym: Gym }
  | { readonly kind: 'other'; readonly gym: Gym }
  | { readonly kind: 'choice'; readonly hits: readonly GymDistance[] }
  | { readonly kind: 'none' };

/**
 * „Am Standort“ (FR-22): innerhalb von 150 m, erweitert um die gemeldete Genauigkeit, aber höchstens um noch einmal
 * 150 m (eine grobe Ortung macht nicht jedes Gym im Viertel zum Treffer; sie gilt ohnehin als unsicher).
 */
export function atGym(distance: number, accuracy: number): boolean {
  return distance <= AT_GYM_RADIUS_METERS + Math.min(Math.max(accuracy, 0), AT_GYM_RADIUS_METERS);
}

export function uncertain(accuracy: number): boolean {
  return !(accuracy <= UNCERTAIN_ACCURACY_METERS);
}

/** Entfernungen zu den Gyms mit Koordinaten (ohne zusammengeführte), nächstes zuerst. */
export function distances(
  gyms: readonly Gym[],
  from: { latitude: number; longitude: number },
): GymDistance[] {
  const result: GymDistance[] = [];
  for (const gym of gyms) {
    if (gym.status === 'merged') continue;
    const distance = distanceMeters(gym, from);
    if (distance !== null) result.push({ gym, distanceMeters: distance });
  }
  return result.sort((a, b) => a.distanceMeters - b.distanceMeters);
}

/**
 * Entscheidung aus den Treffern (nächstes zuerst) nach FA-GYM-22/23: Ist die Ortung unsicher, die Auswahl der
 * nächstgelegenen. Sonst geht das feste Gym am Standort vor (ohne Rückfrage), dann ein eindeutiger Standort des
 * hinterlegten Anbieters (ohne Rückfrage; mehrere Standorte des Anbieters → Auswahl unter ihnen). Ein anderes
 * eindeutiges Gym wird mit Hinweis gesetzt, mehrere führen zur Auswahl, keines zu `none`. Steht das aktuelle Gym
 * (`currentId`, zuvor gewählt oder erkannt) unter den angebotenen, bleibt es ohne erneute Rückfrage.
 */
export function decide(
  hits: readonly GymDistance[],
  accuracy: number,
  preference: Pick<GymPreference, 'homeGymId' | 'providerId'> | null,
  currentId: string | null = null,
): Detection {
  const detection = decideFresh(hits, accuracy, preference);
  if (detection.kind !== 'choice' || currentId === null) return detection;
  const kept = detection.hits.find((hit) => hit.gym.id === currentId);
  return kept ? { kind: 'known', gym: kept.gym } : detection;
}

function decideFresh(
  hits: readonly GymDistance[],
  accuracy: number,
  preference: Pick<GymPreference, 'homeGymId' | 'providerId'> | null,
): Detection {
  const sorted = [...hits].sort((a, b) => a.distanceMeters - b.distanceMeters);
  if (uncertain(accuracy)) {
    const near = sorted.filter((hit) => hit.distanceMeters <= CHOICE_RADIUS_METERS);
    return near.length > 0
      ? { kind: 'choice', hits: near.slice(0, MAX_CHOICES) }
      : { kind: 'none' };
  }
  const here = sorted.filter((hit) => atGym(hit.distanceMeters, accuracy));
  const home = preference?.homeGymId
    ? here.find((hit) => hit.gym.id === preference.homeGymId)
    : undefined;
  if (home) return { kind: 'known', gym: home.gym };
  const provider = preference?.providerId
    ? here.filter((hit) => hit.gym.providerId === preference.providerId)
    : [];
  if (provider.length === 1) return { kind: 'known', gym: provider[0].gym };
  if (provider.length > 1) return { kind: 'choice', hits: provider.slice(0, MAX_CHOICES) };
  if (here.length === 1) return { kind: 'other', gym: here[0].gym };
  if (here.length > 1) return { kind: 'choice', hits: here.slice(0, MAX_CHOICES) };
  return { kind: 'none' };
}

/**
 * Vorauswahl ohne Bestimmung (FA-GYM-24): das feste Gym, sonst der zuletzt genutzte Standort des Anbieters, sonst
 * ohne Gym.
 */
export function defaultGym(preference: GymPreference | null): CurrentGym {
  if (preference?.homeGymId) return { gymId: preference.homeGymId, source: 'fixed' };
  const last = preference?.providerId ? preference.lastUsed[preference.providerId] : undefined;
  if (last) return { gymId: last, source: 'fixed' };
  return { gymId: null, source: 'none' };
}

/** Gespeicherte Wahl auf diesem Gerät (Tabelle `meta`); Koordinaten nie. */
export interface StoredGym extends CurrentGym {
  /** Name als Momentaufnahme, falls das Gym nicht gespiegelt ist. */
  readonly name: string | null;
  /** Zeitpunkt der Wahl (ISO 8601). */
  readonly at: string;
}

/**
 * Das aktuelle Gym: eine gespeicherte Wahl (selbst gewählt, erkannt oder „ohne Gym“), solange sie gilt, sonst die
 * Vorauswahl.
 */
export function currentGym(
  stored: StoredGym | null,
  preference: GymPreference | null,
  now: number,
): CurrentGym {
  if (
    stored &&
    now - Date.parse(stored.at) < CHOICE_VALID_MS &&
    now >= Date.parse(stored.at) - 60_000
  )
    return { gymId: stored.gymId, source: stored.source };
  return defaultGym(preference);
}

/** Liest eine gespeicherte Wahl; Unbekanntes ergibt `null`. */
export function readStoredGym(value: unknown): StoredGym | null {
  const raw = value as Partial<Record<keyof StoredGym, unknown>> | null | undefined;
  if (!raw || typeof raw.at !== 'string' || Number.isNaN(Date.parse(raw.at))) return null;
  if (!GYM_SOURCES.includes(raw.source as GymSource)) return null;
  const gymId = typeof raw.gymId === 'string' ? raw.gymId : null;
  return {
    gymId,
    source: gymId === null ? 'none' : (raw.source as GymSource),
    name: typeof raw.name === 'string' ? raw.name : null,
    at: raw.at,
  };
}
