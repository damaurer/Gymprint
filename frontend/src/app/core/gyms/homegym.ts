import type { LocalRecord } from '../offline/local-db';
import type { EquipmentArea, GymEquipment } from './equipment';
import type { Gym, GymAccess } from './gym';

/** Berechtigung eines Teilen-Links (#89, FA-GYM-18b); Standard „Nur ansehen“. */
export type GymSharePermission = 'view' | 'edit';
export const GYM_SHARE_PERMISSIONS: readonly GymSharePermission[] = ['view', 'edit'];

/** Pfad des Bildschirms `GeteiltesHomegym`; das Token folgt als letzter Teil. */
export const GYM_SHARE_ROUTE = '/share/gym';

/** Vorschlag für den Namen eines neuen Homegyms (FA-GYM-18). */
export const HOMEGYM_DEFAULT_NAME_KEY = 'gyms.home.defaultName';

/** Höchstlänge des Namens wie `GymInput`. */
export const HOMEGYM_NAME_MAX = 200;

/** Schlüssel in `meta`: Homegyms, deren Mitnutzung endete, mit dem zuletzt gespiegelten Stand (FA-GYM-18c). */
export const ENDED_HOMEGYMS_KEY = 'endedHomegyms';

/** Ein eigener Teilen-Link, wie ihn der Abgleich liefert; das Token selbst kennt nur das erzeugende Gerät. */
export interface GymShareLink {
  readonly id: string;
  readonly gymId: string;
  readonly permission: GymSharePermission;
  readonly expiresAt: string | null;
  readonly revoked: boolean;
  /** Vom Server; fehlt, solange der Link nur auf diesem Gerät existiert. */
  readonly createdAt: string | null;
  /** Noch nicht abgeglichen: Für andere funktioniert der Link erst danach. */
  readonly pending: boolean;
}

export type GymShareLinkState = 'pending' | 'active' | 'expired' | 'revoked';

export function toGymShareLink(record: LocalRecord): GymShareLink {
  return {
    id: record.id,
    gymId: (record['gymId'] as string | undefined) ?? '',
    permission: record['permission'] === 'edit' ? 'edit' : 'view',
    expiresAt: (record['expiresAt'] as string | null | undefined) ?? null,
    revoked: (record['revoked'] as boolean | undefined) ?? false,
    createdAt: (record['createdAt'] as string | null | undefined) ?? null,
    pending: record.version === undefined,
  };
}

export function gymLinkState(link: GymShareLink, now: Date): GymShareLinkState {
  if (link.revoked) return 'revoked';
  if (link.expiresAt !== null && new Date(link.expiresAt).getTime() <= now.getTime())
    return 'expired';
  return link.pending ? 'pending' : 'active';
}

/** Vollständiger Link für das Teilen-Menü. */
export function gymShareUrl(origin: string, token: string): string {
  return `${origin}${GYM_SHARE_ROUTE}/${token}`;
}

/** Vorschau eines geteilten Homegyms (`HomegymSharing.PreviewDto`); nennt nie Eigentümer, Adresse oder Standort. */
export interface HomegymPreview {
  readonly gymId: string;
  readonly name: string;
  readonly permission: GymSharePermission;
  /** Die Person nutzt es schon (oder es ist ihr eigenes); sonst `null`. */
  readonly access: GymAccess | null;
  readonly equipment: { readonly gymId: string; readonly areas: readonly EquipmentArea[] };
}

/** Gerät der Kopie eines beendeten Homegyms: was `EquipmentStore.adopt` braucht. */
export interface EndedHomegymDevice {
  readonly modelId: string;
  readonly name: string;
  readonly typeId: string;
  readonly manufacturerText: string | null;
  readonly modelText: string | null;
  readonly weightKind: GymEquipment['weightKind'];
  readonly exerciseIds: readonly string[];
  readonly exercisesMissing: boolean;
  readonly quantity: number;
  readonly area: string | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  /** Am Gerät abweichend vom Datensatz gesetzt; nur diese gehen als eigene Werte in die Kopie. */
  readonly weightMinCustom: boolean;
  readonly weightMaxCustom: boolean;
  readonly weightStepCustom: boolean;
}

/**
 * Ein Homegym, dessen Mitnutzung endete (FA-GYM-18c): Name und Geräte im zuletzt gespiegelten Stand. Die App weist
 * darauf hin, dass die Ausführbarkeit dort nicht mehr geprüft wird, und bietet eine eigene Kopie an.
 */
export interface EndedHomegym {
  readonly gymId: string;
  readonly name: string;
  readonly endedAt: string;
  readonly devices: readonly EndedHomegymDevice[];
}

/** Hält den letzten Stand fest; entfernte Geräte gehören nicht in die Kopie. */
export function endedHomegym(
  gym: Gym,
  items: readonly LocalRecord[],
  endedAt: string,
): EndedHomegym {
  const devices = (items as unknown as GymEquipment[])
    .filter((item) => item.status !== 'removed' && item.effectiveStatus !== 'removed')
    .map((item) => ({
      modelId: item.modelId,
      name: item.name,
      typeId: item.typeId,
      manufacturerText: item.manufacturerText ?? null,
      modelText: item.modelText ?? null,
      weightKind: item.weightKind ?? null,
      exerciseIds: item.exerciseIds ?? [],
      exercisesMissing: item.exercisesMissing ?? false,
      quantity: item.quantity ?? 1,
      area: item.area ?? null,
      weightMin: item.weightMin ?? null,
      weightMax: item.weightMax ?? null,
      weightStep: item.weightStep ?? null,
      weightMinCustom: item.weightMinCustom ?? false,
      weightMaxCustom: item.weightMaxCustom ?? false,
      weightStepCustom: item.weightStepCustom ?? false,
    }));
  return { gymId: gym.id, name: gym.name, endedAt, devices };
}
