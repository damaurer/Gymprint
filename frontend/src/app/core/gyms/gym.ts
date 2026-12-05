import { normalizeSearchText } from '../exercises/exercise-search';

/** Namen wie `GymSyncHandler` und `GymPreferenceSyncHandler` (ADR 0053). */
export const GYM_ENTITY = 'gym';
export const GYM_PREFERENCE_ENTITY = 'gym-preference';
/** Namen wie `GymShareSyncHandler` und `GymMemberSyncHandler` (#89, ADR 0062). */
export const GYM_SHARE_ENTITY = 'gym-share';
export const GYM_MEMBER_ENTITY = 'gym-member';

export type GymStatus = 'active' | 'blocked' | 'merged';
export type GymKind = 'public' | 'home';
/** Zugriff auf ein Homegym (#89): Eigentümer, mitpflegen oder nur ansehen; bei öffentlichen Gyms leer. */
export type GymAccess = 'owner' | 'edit' | 'view';

/** Ein Gym, wie `GymDto` es liefert und der Spiegel es führt. „Angelegt von“ steht nirgends (E-19). */
export interface Gym {
  readonly id: string;
  /** Fehlt, solange das Gym nur auf diesem Gerät existiert (offline angelegt, noch nicht übertragen). */
  readonly version?: number;
  readonly name: string;
  readonly providerId: string | null;
  readonly providerName: string | null;
  readonly address: string | null;
  readonly postalCode: string | null;
  readonly city: string | null;
  readonly country: string | null;
  readonly latitude: number | null;
  readonly longitude: number | null;
  readonly coordinatesSource?: string | null;
  readonly timeZone?: string | null;
  readonly status?: GymStatus;
  readonly mergedIntoId?: string | null;
  readonly kind?: GymKind;
  readonly updatedAt?: string | null;
  /** Nur Homegyms (#89): Zugriff der angemeldeten Person; offline angelegte eigene haben noch keinen. */
  readonly access?: GymAccess | null;
}

/** Homegym (#89, FA-GYM-18): ohne Adresse, nie in der Suche. */
export function isHomegym(gym: Pick<Gym, 'kind'>): boolean {
  return gym.kind === 'home';
}

/** Ein fremdes Homegym, das die Person mitnutzt („Homegym, geteilt mit dir“). */
export function isSharedWithMe(gym: Pick<Gym, 'kind' | 'access'>): boolean {
  return gym.kind === 'home' && (gym.access === 'view' || gym.access === 'edit');
}

/** Eigenes Homegym; ein offline angelegtes hat noch keinen Zugriff vom Server und ist trotzdem eigen. */
export function isOwnHomegym(gym: Pick<Gym, 'kind' | 'access'>): boolean {
  return gym.kind === 'home' && (gym.access === 'owner' || gym.access == null);
}

/** Pflegen erlaubt: öffentliche Gyms (Ausschluss prüft der Server), eigene und mit „Mitpflegen“ geteilte Homegyms. */
export function canMaintainGym(gym: Pick<Gym, 'kind' | 'access'>): boolean {
  return gym.kind !== 'home' || gym.access !== 'view';
}

/** Festes Gym oder Anbieter (schließen sich aus), Favoriten und zuletzt genutzte Standorte je Anbieter. */
export interface GymPreference {
  readonly id: string;
  readonly version?: number;
  readonly homeGymId: string | null;
  readonly providerId: string | null;
  readonly favorites: readonly string[];
  readonly lastUsed: Readonly<Record<string, string>>;
}

/** Höchstzahl der Favoriten (`UserGymPreference.MAX_FAVORITES`). */
export const MAX_FAVORITES = 50;

export type DuplicateReason = 'similarName' | 'sameCity' | 'samePostalCode' | 'nearby';

export interface DuplicateCandidate {
  readonly gym: Gym;
  readonly similarity: number;
  readonly reasons: readonly DuplicateReason[];
  readonly distanceMeters: number | null;
}

/** Angaben zum Anlegen und für die Dublettenprüfung (`GymRequest`). */
export interface GymInput {
  readonly name: string;
  readonly providerId?: string | null;
  readonly address?: string | null;
  readonly postalCode?: string | null;
  readonly city: string;
  readonly country: string;
  readonly latitude?: number | null;
  readonly longitude?: number | null;
  readonly createDespiteDuplicates?: boolean;
}

/** Länder der Geokodierung (DACH); andere Länder nimmt der Server an, Vorschläge gibt es dort keine. */
export const GYM_COUNTRIES = ['DE', 'AT', 'CH'] as const;

/** Rechtsformen wie in `GymSearchText`, nach dem Entfernen der Satzzeichen. */
const LEGAL_FORMS =
  /(?<=^| )(gmbh(?: co kg)?|mbh|ug(?: haftungsbeschraenkt)?|haftungsbeschraenkt|ag|kg|ohg|gbr|e ?v|e ?k|ltd|llc|inc|sarl|s a r l|sas|srl|bv|b v|nv|plc|co kg)(?= |$)/g;

/** Wie `GymSearchText.normalize` auf dem Server: wie die Übungssuche, zusätzlich ohne Rechtsformen. */
export function normalizeGymText(text: string | null | undefined): string {
  const words = normalizeSearchText(text ?? '');
  const result = words.replace(LEGAL_FORMS, '').replace(/ {2,}/g, ' ').trim();
  return result === '' ? words : result;
}

/**
 * Suche ohne Verbindung über die gespiegelten Gyms (#82): Jedes Wort der Anfrage muss als Wortanfang oder Teilwort in
 * Name, Anbieter oder Ort vorkommen. Gröber als die Trigramm-Suche des Servers, für eine Handvoll Gyms reicht das.
 */
export function matchesGym(gym: Gym, query: string): boolean {
  const words = normalizeGymText(query).split(' ').filter(Boolean);
  if (words.length === 0) return true;
  const text = [gym.name, gym.providerName, gym.city, gym.postalCode]
    .map(normalizeGymText)
    .join(' ');
  return words.every((word) => text.includes(word));
}

const EARTH_RADIUS = 6_371_000;

/** Entfernung in Metern (Haversine, wie `GymStore`); `null`, wenn eine Seite keine Koordinaten hat. */
export function distanceMeters(
  gym: Pick<Gym, 'latitude' | 'longitude'>,
  from: { latitude: number; longitude: number } | null,
): number | null {
  if (!from || gym.latitude === null || gym.longitude === null) return null;
  const rad = (degrees: number) => (degrees * Math.PI) / 180;
  const dLat = rad(gym.latitude - from.latitude);
  const dLon = rad(gym.longitude - from.longitude);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(rad(from.latitude)) * Math.cos(rad(gym.latitude)) * Math.sin(dLon / 2) ** 2;
  return Math.round(2 * EARTH_RADIUS * Math.asin(Math.sqrt(a)));
}

/** Straße und Ort in einer Zeile, z. B. „Hohenzollernring 2, 50672 Köln“; leer ohne Angaben. */
export function gymAddressLine(gym: Pick<Gym, 'address' | 'postalCode' | 'city'>): string {
  const place = [gym.postalCode, gym.city].filter(Boolean).join(' ');
  return [gym.address, place].filter(Boolean).join(', ');
}

/** Ersetzt ein Gym in den Vorlieben; `null` entfernt es. Liefert `null`, wenn sich nichts ändert. */
export function replaceGymInPreference(
  fields: Partial<Record<keyof GymPreference, unknown>>,
  from: string,
  to: string | null,
): Record<string, unknown> | null {
  const changed: Record<string, unknown> = {};
  if ('homeGymId' in fields && fields.homeGymId === from) changed['homeGymId'] = to;
  if (Array.isArray(fields.favorites) && fields.favorites.includes(from)) {
    const favorites = (fields.favorites as string[]).map((id) => (id === from ? to : id));
    changed['favorites'] = [...new Set(favorites.filter((id): id is string => id !== null))];
  }
  if (fields.lastUsed && typeof fields.lastUsed === 'object') {
    const entries = Object.entries(fields.lastUsed as Record<string, string>);
    if (entries.some(([, id]) => id === from)) {
      changed['lastUsed'] = Object.fromEntries(
        entries
          .map(([provider, id]) => [provider, id === from ? to : id])
          .filter(([, id]) => id !== null),
      );
    }
  }
  return Object.keys(changed).length > 0 ? changed : null;
}
