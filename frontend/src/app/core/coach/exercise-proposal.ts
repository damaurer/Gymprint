/**
 * Vorschau einer Übung, die der KI-Trainer im Web gefunden hat (#102, ADR 0075). Der Server schreibt sie
 * (`ExerciseProposalSyncHandler`, `ConflictRule.SERVER_ONLY`); das Gerät spiegelt sie, damit die Karte auch ohne
 * Verbindung sichtbar bleibt. Übernehmen und Verwerfen gehen nur online (Klärung #23 Punkt 5 sinngemäß), weil die
 * Annahme auf dem Server eine Übung anlegt und gegen den aktuellen Stand prüft.
 */
export const EXERCISE_PROPOSAL_ENTITY = 'exercise-proposal';

export type ExerciseProposalStatus = 'open' | 'accepted' | 'discarded' | 'expired';

/** Definition wie bei eigenen Übungen (Felder des Sync-Protokolls von `exercise`). */
export interface ExerciseProposalDefinition {
  readonly nameDe?: string;
  readonly nameEn?: string;
  readonly descriptionDe?: string | null;
  readonly descriptionEn?: string | null;
  readonly aliases?: readonly string[];
  readonly category?: string;
  readonly movementPattern?: string;
  readonly equipment?: string;
  readonly muscleGroups?: readonly string[];
  readonly difficulty?: string | null;
  readonly defaultTrackingType?: string;
  readonly trackingTypes?: readonly string[];
  readonly unilateral?: boolean;
}

export interface ExerciseProposalRecord {
  readonly id: string;
  readonly messageId: string;
  readonly status: ExerciseProposalStatus;
  readonly createdAt: string | null;
  readonly expiresAt: string;
  readonly decidedAt?: string | null;
  readonly exerciseId: string | null;
  readonly exercise: ExerciseProposalDefinition;
  readonly sourceLinks: readonly string[];
}

/** Antwort von `POST /api/ai/exercise-proposals/{id}/accept`. */
export interface AcceptedProposal {
  readonly exerciseId: string;
  /** `false`, wenn es die Übung inzwischen schon gab (Dublette nach der Vorschau). */
  readonly created: boolean;
}

/** Stand zum Zeitpunkt `now`: eine offene Vorschau nach Ablauf gilt als abgelaufen, wie `statusAt` auf dem Server. */
export function proposalStatus(
  proposal: Pick<ExerciseProposalRecord, 'status' | 'expiresAt'>,
  now: number,
): ExerciseProposalStatus {
  if (proposal.status !== 'open') return proposal.status;
  const expires = Date.parse(proposal.expiresAt);
  return Number.isFinite(expires) && expires <= now ? 'expired' : 'open';
}

/** Name in der Sprache der Oberfläche, sonst in der anderen. */
export function proposalName(definition: ExerciseProposalDefinition, language: string): string {
  const de = definition.nameDe?.trim() ?? '';
  const en = definition.nameEn?.trim() ?? '';
  return language === 'en' ? en || de : de || en;
}

/** Kurzbeschreibung für die Karte: erster Satz bzw. höchstens `max` Zeichen. */
export function proposalSummary(
  definition: ExerciseProposalDefinition,
  language: string,
  max = 160,
): string | null {
  const de = definition.descriptionDe?.trim() ?? '';
  const en = definition.descriptionEn?.trim() ?? '';
  const text = language === 'en' ? en || de : de || en;
  if (!text) return null;
  const sentence = /^.+?[.!?](\s|$)/.exec(text)?.[0].trim() ?? text;
  return sentence.length <= max ? sentence : `${sentence.slice(0, max - 1).trimEnd()}…`;
}
