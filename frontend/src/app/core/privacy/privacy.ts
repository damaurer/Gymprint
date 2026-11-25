/** Aktuelle Datenschutzhinweise, wie sie GET /api/public/privacy-notice liefert (#45). Texte als Markdown. */
export interface PrivacyNotice {
  readonly noticeVersion: number;
  readonly textDe: string;
  readonly textEn: string;
  readonly validFrom: string;
}

/** Stand der Einwilligung aus GET /api/account/consent. */
export interface ConsentStatus {
  /** Nummer der aktuellen Fassung; `null`, solange keine aktiviert ist. */
  readonly currentVersion: number | null;
  readonly acceptedVersion: number | null;
  readonly acceptedAt: string | null;
  /** Die App muss vor der weiteren Nutzung fragen. */
  readonly required: boolean;
}

/** Problemtyp, mit dem der Server Fachendpunkte ohne Einwilligung ablehnt. */
export const CONSENT_REQUIRED_TYPE = '/problems/consent-required';
/** Die bestätigte Fassung war schon abgelöst. */
export const CONSENT_OUTDATED_KEY = 'error.privacy.consentOutdated';

/** Route der Abfrage vor der Nutzung (außerhalb des Rahmens). */
export const CONSENT_ROUTE = '/consent';
