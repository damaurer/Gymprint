/**
 * Regeln der Mitteilungen im Kontrahenten-Modus (#118, FR-33, ADR 0091) im Client: Gegenstück zu `RivalEventRules` auf
 * dem Server, beide gegen `docs/formate/kontrahenten-mitteilungen-fixtures.json` geprüft. Der Client sendet keine
 * eigenen Mitteilungen; er zeigt nur „wird deinen Kontrahenten mitgeteilt“, wenn der Server dieselbe Bestleistung
 * mitteilen wird.
 */

/** Arten nach FR-33 (nicht die geringste Unterstützung, nie Körperdaten). */
export const RIVAL_SHARED_KINDS: readonly string[] = [
  'heaviest_weight',
  'estimated_max',
  'most_reps',
  'longest_hold',
  'longest_distance',
  'fastest_pace',
  'most_rounds',
  'amrap_rounds',
];

/** So viele frühere Trainings mit der Übung braucht eine Bestleistung, damit sie mitgeteilt wird. */
export const MIN_PRIOR_SESSIONS = 2;

/** „Vor Kurzem gestartet“ leitet der Client allein aus dem Startzeitpunkt ab (docs/02 §3.8a). */
export const RECENTLY_STARTED_MINUTES = 60;

/** Wird diese Bestleistung mitgeteilt (FR-33)? */
export function shareableRecord(
  kind: string,
  value: number | null | undefined,
  previous: number | null | undefined,
  priorSessions: number | null | undefined,
): boolean {
  return (
    RIVAL_SHARED_KINDS.includes(kind) &&
    priorSessions != null &&
    priorSessions >= MIN_PRIOR_SESSIONS &&
    plausible(kind, value, previous)
  );
}

/** Höchstens das Doppelte des bisherigen Werts (FA-VOICE-04), beim Tempo höchstens doppelt so schnell. */
function plausible(
  kind: string,
  value: number | null | undefined,
  previous: number | null | undefined,
): boolean {
  if (value == null || previous == null || value <= 0 || previous <= 0) return false;
  return kind === 'fastest_pace' ? previous <= value * 2 : value <= previous * 2;
}

/**
 * Eintrag der Liste unter `/rivals` (`RivalEventService.FeedEntryDto`): Text fertig vom Server. Eine Mitteilung
 * (`started`, `record`) trägt die eigene Reaktion darauf, eine Reaktion (`reaction`) eines Kontrahenten auf eine eigene
 * Mitteilung hat selbst keine (#119).
 */
export interface RivalFeedEntry {
  readonly id: string;
  readonly kind: 'started' | 'record' | 'reaction';
  readonly sender: string;
  readonly text: string;
  /** ISO 8601. */
  readonly occurredAt: string;
  readonly late: boolean;
  /** Eigene Reaktion, wie sie beim Absender ankam; `null` ohne. */
  readonly reaction?: {
    readonly templateId: string;
    readonly emoji: string | null;
    readonly text: string;
  } | null;
}
