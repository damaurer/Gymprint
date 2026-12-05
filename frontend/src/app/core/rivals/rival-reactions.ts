/**
 * Reaktionen im Kontrahenten-Modus (#119, FA-RIVAL-12 bis -15, ADR 0092) im Client. Die Texte kommen fertig vom Server
 * in der Form der Person, die die Reaktion erhält; der Client sieht das Geschlecht nie. Eigene Reaktionen stehen im
 * Spiegel `rival-reaction` (ID = Mitteilung) und gehen über die Warteschlange, auch aus der Benachrichtigung.
 */

/** Name wie `RivalReactionService.ENTITY` und Tabelle in `local-schema.ts`. */
export const RIVAL_REACTION_ENTITY = 'rival-reaction';

/** Präfix der Aktion in der Benachrichtigung (`RivalTexts.REACT_ACTION`, gleich in `sw.ts`). */
export const REACT_ACTION = 'rival-react';

/** Nachricht des Service Workers: eine Reaktion kam während des Trainings an (Toast statt Benachrichtigung). */
export const RIVAL_REACTION_MESSAGE = 'RIVAL_REACTION';

/** Eine Reaktion zur Auswahl (`RivalReactionOptions.OptionDto`). */
export interface RivalReactionOption {
  readonly templateId: string;
  readonly emoji: string | null;
  /** Genau der Text, der beim Empfänger ankommt. */
  readonly text: string;
}

/** Antwort von `GET /api/rivals/events/{id}/reaction-options`. */
export interface RivalReactionOptions {
  readonly eventId: string;
  /** Name der Person, an die die Reaktion geht. */
  readonly recipient: string;
  readonly kind: 'started' | 'record';
  /** Die Mitteilung als Text in der Sprache der Oberfläche, ohne Namen. */
  readonly event: string;
  /** ISO 8601. */
  readonly occurredAt: string;
  readonly options: readonly RivalReactionOption[];
  /** Vorlage der eigenen Reaktion laut Server; `null` ohne. */
  readonly chosen: string | null;
}

/** Eigene Reaktion im Spiegel (`RivalReactionService.state`). */
export interface RivalReactionRecord {
  readonly id: string;
  readonly templateId: string;
  readonly emoji?: string | null;
  readonly textDe?: string;
  readonly textEn?: string;
  readonly reactedAt?: string;
  readonly version?: number;
}

/** Aktion der Benachrichtigung zerlegen: `rival-react:<Mitteilung>:<Vorlage>`; sonst `null`. */
export function parseReactAction(action: string): { eventId: string; templateId: string } | null {
  const parts = action.split(':');
  if (parts.length !== 3 || parts[0] !== REACT_ACTION) return null;
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  return uuid.test(parts[1]!) && uuid.test(parts[2]!)
    ? { eventId: parts[1]!, templateId: parts[2]! }
    : null;
}

/** Beschriftung einer Reaktion mit Emoji davor, wie in der Benachrichtigung. */
export function reactionLabel(option: { emoji?: string | null; text: string }): string {
  return option.emoji ? `${option.emoji} ${option.text}` : option.text;
}
