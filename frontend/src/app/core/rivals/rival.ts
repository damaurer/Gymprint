/**
 * Regeln des Kontrahenten-Modus im Client (#115, docs/02 §3.8a, ADR 0088). Gegenstück zu `RivalAccessPolicy` auf dem
 * Server: Der Modus wirkt nur mit Einwilligung in der aktuellen Fassung, ohne Ausschluss und eingeschaltet.
 */

/** Name der Entität im Sync-Protokoll und der lokalen Tabelle (`RivalProfileSyncHandler.ENTITY`). */
export const RIVAL_PROFILE_ENTITY = 'rival-profile';

/**
 * Fassung der Einwilligung, deren Texte dieser Client zeigt (`rivals.consent.*`); gleich `gymprint.rival.consent-version`
 * auf dem Server. Ändert sich der Umfang, steigen beide zusammen mit den Texten.
 */
export const RIVAL_CONSENT_VERSION = 1;

/** Ruhezeit, solange die Person keine eigene gewählt hat (Artboard `EinstellungenKontrahenten`). */
export const DEFAULT_QUIET_HOURS = { from: '22:00', to: '07:00' } as const;

/** Gespiegelter Stand (`RivalProfileSyncHandler.fieldsOfProfile`). */
export interface RivalProfile {
  readonly id: string;
  readonly active: boolean;
  readonly shareValues: boolean;
  readonly hideDetails: boolean;
  readonly quietFrom: string | null;
  readonly quietTo: string | null;
  /** Fassung der Einwilligung; `null` ohne Einwilligung (nie erteilt oder widerrufen). */
  readonly consentVersion: number | null;
  readonly consentedAt: string | null;
  readonly excludedAt: string | null;
  /** Ende eines befristeten Ausschlusses (#121); leer bei `excludedAt` = dauerhaft. */
  readonly excludedUntil?: string | null;
  /** Lesestand der Übersicht (#120); synchronisiert, geht nur vorwärts. */
  readonly readAt?: string | null;
}

/** Änderbare Einstellungen (FA-SET-13). */
export type RivalSettingsPatch = Partial<
  Pick<RivalProfile, 'active' | 'shareValues' | 'hideDetails' | 'quietFrom' | 'quietTo' | 'readAt'>
>;

/** Wie `RivalStatus` auf dem Server. */
export type RivalStatus = 'none' | 'outdated' | 'excluded' | 'paused' | 'active';

/** Wirksamer Zustand aus dem Spiegel; ohne Profil `none`. */
export function rivalStatus(
  profile: RivalProfile | null | undefined,
  currentVersion = RIVAL_CONSENT_VERSION,
  now = Date.now(),
): RivalStatus {
  if (!profile) return 'none';
  if (isExcluded(profile, now)) return 'excluded';
  if (profile.consentVersion == null) return 'none';
  if (profile.consentVersion !== currentVersion) return 'outdated';
  return profile.active ? 'active' : 'paused';
}

/**
 * Wirkt ein Ausschluss der Administration (#121)? Dauerhaft oder bis `excludedUntil`; danach ist der Modus aus, und die
 * Person darf ihn selbst wieder einschalten (wie `RivalProfile.isExcluded` auf dem Server).
 */
export function isExcluded(
  profile: Pick<RivalProfile, 'excludedAt' | 'excludedUntil'>,
  now = Date.now(),
): boolean {
  if (!profile.excludedAt) return false;
  return !profile.excludedUntil || Date.parse(profile.excludedUntil) > now;
}

/** Gültige Einwilligung ohne Ausschluss: Übersicht, Verlauf und Einstellungen sind zugänglich. */
export function consented(status: RivalStatus): boolean {
  return status === 'active' || status === 'paused';
}

/** Ruhezeit als Paar; ohne Angabe `null`. */
export function quietHours(
  profile: Pick<RivalProfile, 'quietFrom' | 'quietTo'> | null | undefined,
): { from: string; to: string } | null {
  return profile?.quietFrom && profile.quietTo
    ? { from: profile.quietFrom, to: profile.quietTo }
    : null;
}

/** Ziel nach „Zustimmen und einschalten“: Wer über „Kontrahent hinzufügen“ kam, verbindet gleich (#117). */
export function afterConsent(next: string | null | undefined): string {
  return next === 'connect' ? '/rivals/connect' : '/settings/rivals';
}

/** Ziel nach einer neuen Verbindung (#117): die Übersicht (#120). */
export const AFTER_CONNECT = '/rivals';
