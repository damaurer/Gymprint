import { HttpErrorResponse } from '@angular/common/http';

/**
 * Regeln des Verbindens im Client (#117, docs/04 §5.22, ADR 0090) zum Server aus #116 (ADR 0089). Alles hier ist rein
 * und ohne Angular-Dienste testbar; Ablauf und Aufrufe stehen in `RivalPairingService` und im Bildschirm
 * `/rivals/connect`.
 */

/** Der QR-Code wechselt alle 10 Sekunden (E-70, FA-RIVAL-26). */
export const TOKEN_ROTATION_MS = 10_000;
/** Der nächste QR-Token wird rund 2 Sekunden vor dem Wechsel geholt, damit er ohne Flackern bereitliegt. */
export const TOKEN_PREFETCH_MS = 2_000;
/** Gültigkeit eines QR-Tokens auf dem Server (`gymprint.rival.pairing.token-validity`). */
export const TOKEN_VALIDITY_MS = 15_000;
/** Beide bestätigen innerhalb von 2 Minuten (`gymprint.rival.pairing.confirm-window`). */
export const CONFIRM_WINDOW_MS = 120_000;
/** Ohne Ereignisstrom liest der Client den Stand eines offenen Vorgangs so oft nach. */
export const PAIRING_POLL_MS = 4_000;
/** Länge des Zahlencodes. */
export const CODE_LENGTH = 6;
/** Pfad des Bildschirms; der QR-Code trägt `https://<host>/rivals/connect#<token>`. */
export const CONNECT_PATH = '/rivals/connect';

/** Antwort von `POST /api/rivals/pairing/displays` und `…/displays/{id}/token` (`RivalPairingService.DisplayDto`). */
export interface PairingDisplay {
  readonly displayId: string;
  readonly token: string;
  readonly tokenExpiresAt: string;
  /** Nur gesetzt, wenn ein neuer Zahlencode entstanden ist; sonst gilt der bisherige weiter. */
  readonly code: string | null;
  readonly codeExpiresAt: string;
  readonly displayEndsAt: string;
}

export type PairingRole = 'owner' | 'scanner';
export type PairingState = 'pending' | 'connected' | 'not_connected' | 'expired';

/** Ein Vorgang aus Sicht der Person (`RivalPairingService.PairingDto`). */
export interface Pairing {
  readonly pairingId: string;
  readonly role: PairingRole;
  /** Name der Gegenseite. */
  readonly name: string;
  readonly confirmDeadline: string;
  readonly confirmed: boolean;
  readonly otherConfirmed: boolean;
  readonly state: PairingState;
}

/** Ereignis aus `GET /api/rivals/pairing/events` (`RivalPairingNotice`). */
export interface PairingNotice {
  readonly type: 'scanned' | 'confirmed' | 'connected' | 'not-connected';
  readonly pairingId: string;
  readonly name?: string;
  readonly confirmDeadline?: string;
}

/**
 * Fehler im Sheet `VerbindenFehler` (docs/04 §5.22, docs/07 11.10), jeweils mit Text und Handlung:
 * `expired` „Code abgelaufen – neu scannen“, `deadline` „Zeit abgelaufen – noch einmal versuchen“, `notConnected`
 * „Nicht verbunden“, `limit` „Höchstens 100 Kontrahenten“, `unavailable` „Verbinden ist gerade nicht möglich“ (ohne
 * Grund), `offline` „Keine Internetverbindung“, dazu `already`, `rateLimited` und `failed`.
 */
export type PairingErrorKind =
  | 'expired'
  | 'deadline'
  | 'notConnected'
  | 'limit'
  | 'unavailable'
  | 'already'
  | 'offline'
  | 'rateLimited'
  | 'failed';

const PROBLEM_KINDS: Readonly<Record<string, PairingErrorKind>> = {
  '/problems/rival-pairing-expired': 'expired',
  '/problems/rival-pairing-deadline': 'deadline',
  '/problems/rival-pairing-unavailable': 'unavailable',
  '/problems/rival-limit-reached': 'limit',
  '/problems/rival-already-connected': 'already',
  // Eigener Modus aus oder Einwilligung weg: für das Gegenüber ist das ebenfalls „nicht möglich“
  '/problems/rival-paused': 'unavailable',
  '/problems/rival-excluded': 'unavailable',
  '/problems/rival-consent-required': 'unavailable',
  '/problems/rival-consent-outdated': 'unavailable',
};

/** Fehler eines Aufrufs als Art für das Sheet. */
export function pairingErrorKind(error: unknown): PairingErrorKind {
  if (!(error instanceof HttpErrorResponse)) return 'failed';
  if (error.status === 0) return 'offline';
  if (error.status === 429) return 'rateLimited';
  const type = (error.error as { type?: string } | null)?.type;
  if (type && PROBLEM_KINDS[type]) return PROBLEM_KINDS[type];
  if (error.status === 410) return 'expired';
  return 'failed';
}

/** Ist der Fehler „Anzeige vorbei“ (409 `rival-pairing-display-ended`)? Dann pausiert die Anzeige. */
export function isDisplayEnded(error: unknown): boolean {
  return (
    error instanceof HttpErrorResponse &&
    (error.error as { type?: string } | null)?.type === '/problems/rival-pairing-display-ended'
  );
}

/** Sekunden aus `Retry-After` (nur die Zahlform, wie sie der Server sendet); ohne Angabe `null`. */
export function retryAfterSeconds(error: unknown): number | null {
  if (!(error instanceof HttpErrorResponse)) return null;
  const value = Number.parseInt(error.headers?.get('Retry-After') ?? '', 10);
  return Number.isFinite(value) && value > 0 ? value : null;
}

/**
 * Abstand der Server-Uhr zur Uhr des Geräts (Server minus Gerät), aus der ersten Antwort einer Anzeige: Dort gilt der
 * QR-Token genau {@link TOKEN_VALIDITY_MS} ab „jetzt“ (erst kurz vor dem Ende der Anzeige kürzt der Server ihn).
 * So stimmen Restzeiten, ohne dass die Uhren übereinstimmen müssen.
 */
export function serverClockOffset(display: PairingDisplay, receivedAt: number): number {
  return Date.parse(display.tokenExpiresAt) - TOKEN_VALIDITY_MS - receivedAt;
}

/** Ende von Zahlencode und Anzeige in der Uhr des Geräts. */
export function localDeadlines(
  display: PairingDisplay,
  offset: number,
): { codeEndsAt: number; displayEndsAt: number } {
  return {
    codeEndsAt: Date.parse(display.codeExpiresAt) - offset,
    displayEndsAt: Date.parse(display.displayEndsAt) - offset,
  };
}

/** „482 913“: Zahlencode in zwei Dreiergruppen. */
export function groupCode(code: string): string {
  return code.length === CODE_LENGTH ? `${code.slice(0, 3)} ${code.slice(3)}` : code;
}

/** Restzeit als „0:42“. */
export function countdown(ms: number): string {
  const seconds = Math.max(0, Math.ceil(ms / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

/** Inhalt des QR-Codes: Link auf den Bildschirm mit dem Token im Fragment (geht nie an einen Server). */
export function pairingLink(origin: string, token: string): string {
  return `${origin}${CONNECT_PATH}#${token}`;
}

const TOKEN_PATTERN = /^[A-Za-z0-9_-]{16,64}$/;

/** Token aus dem Fragment der Adresse (`#<token>`); sonst `null`. */
export function tokenFromFragment(hash: string): string | null {
  const token = hash.startsWith('#') ? hash.slice(1) : hash;
  return TOKEN_PATTERN.test(token) ? token : null;
}

/**
 * Token aus einem gescannten Text, nur wenn er ein Gymprint-Link dieses Hosts ist. Fremde Codes (andere Seiten,
 * andere Instanzen) ergeben `null`, damit nichts an einen anderen Server geht.
 */
export function tokenFromScan(text: string, origin: string): string | null {
  let url: URL;
  try {
    url = new URL(text.trim());
  } catch {
    return null;
  }
  if (url.origin !== origin || url.pathname !== CONNECT_PATH) return null;
  return tokenFromFragment(url.hash);
}

/** Nur Ziffern, höchstens sechs. */
export function normalizeCode(input: string): string {
  return input.replace(/\D/g, '').slice(0, CODE_LENGTH);
}

/** Ereignis aus dem Strom in ein {@link PairingNotice}; Unbekanntes ergibt `null`. */
export function toNotice(
  type: string,
  data: Readonly<Record<string, unknown>>,
): PairingNotice | null {
  if (!['scanned', 'confirmed', 'connected', 'not-connected'].includes(type)) return null;
  if (typeof data['pairingId'] !== 'string') return null;
  return {
    type: type as PairingNotice['type'],
    pairingId: data['pairingId'],
    name: typeof data['name'] === 'string' ? data['name'] : undefined,
    confirmDeadline:
      typeof data['confirmDeadline'] === 'string' ? data['confirmDeadline'] : undefined,
  };
}
