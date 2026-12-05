import type { LocalRecord } from '../offline/local-db';
import type { PlanExercise, PlanTag } from './plan';

/** Name wie `SharedPlanSyncHandler.ENTITY` (#62). */
export const SHARED_PLAN_ENTITY = 'shared-plan';

/** Pfad des Bildschirms `GeteilterPlan`; das Token folgt als letzter Teil. */
export const SHARE_ROUTE = '/share';

/** Ablauf eines Links: nie, nach 7 oder nach 30 Tagen (#62). */
export const SHARE_EXPIRY_DAYS = [null, 7, 30] as const;
export type ShareExpiry = (typeof SHARE_EXPIRY_DAYS)[number];

/** Höchstlänge des Hinweises wie `SharedPlan.MAX_NOTE`. */
export const SHARE_NOTE_MAX = 200;

/** Ein eigener Link auf einen Plan, wie ihn der Abgleich liefert; das Token selbst kennt nur das erzeugende Gerät. */
export interface SharedPlanLink {
  readonly id: string;
  readonly planId: string;
  readonly note: string | null;
  readonly expiresAt: string | null;
  readonly revoked: boolean;
  /** Vom Server; fehlt, solange der Link nur auf diesem Gerät existiert. */
  readonly createdAt: string | null;
  /** Noch nicht abgeglichen: Für andere funktioniert der Link erst danach. */
  readonly pending: boolean;
}

export type SharedPlanLinkState = 'pending' | 'active' | 'expired' | 'revoked';

export function toSharedPlanLink(record: LocalRecord): SharedPlanLink {
  return {
    id: record.id,
    planId: (record['planId'] as string | undefined) ?? '',
    note: (record['note'] as string | null | undefined) ?? null,
    expiresAt: (record['expiresAt'] as string | null | undefined) ?? null,
    revoked: (record['revoked'] as boolean | undefined) ?? false,
    createdAt: (record['createdAt'] as string | null | undefined) ?? null,
    pending: record.version === undefined,
  };
}

export function linkState(link: SharedPlanLink, now: Date): SharedPlanLinkState {
  if (link.revoked) return 'revoked';
  if (link.expiresAt !== null && new Date(link.expiresAt).getTime() <= now.getTime())
    return 'expired';
  return link.pending ? 'pending' : 'active';
}

/**
 * Zufälliges Token mit 128 Bit (`crypto.getRandomValues`), Base64url ohne Auffüllung (22 Zeichen). Es entsteht auf
 * dem Gerät, damit ein Link auch offline geteilt werden kann.
 */
export function createShareToken(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
}

/** SHA-256 des Tokens als Hex in Kleinbuchstaben; nur das erfährt der Server beim Anlegen. */
export async function hashShareToken(token: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

/** Vollständiger Link für das Teilen-Menü. */
export function shareUrl(origin: string, token: string): string {
  return `${origin}${SHARE_ROUTE}/${token}`;
}

/** Eine Übung der Vorschau (`SharedPlanService.PreviewDto` auf dem Server). */
export interface SharedPlanPreviewExercise extends Omit<PlanExercise, 'id' | 'exerciseId'> {
  /** Fehlt bei eigenen Übungen des Teilenden; sie werden bei der Übernahme zu eigenen Kopien. */
  readonly exerciseId?: string;
  readonly nameDe: string | null;
  readonly nameEn: string | null;
  readonly defaultTrackingType: string | null;
  readonly own: boolean;
}

/** Vorschau eines geteilten Plans; nennt nie, wer geteilt hat (FA-PLAN-08). */
export interface SharedPlanPreview {
  readonly name: string;
  readonly description: string | null;
  readonly tags: readonly PlanTag[];
  readonly estimatedDurationSeconds: number | null;
  /** Hinweis, den die teilende Person selbst geschrieben hat. */
  readonly note: string | null;
  readonly exercises: readonly SharedPlanPreviewExercise[];
}
