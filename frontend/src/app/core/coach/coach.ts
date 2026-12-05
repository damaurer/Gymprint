/**
 * Gespiegelte Daten des KI-Trainers (#98, FA-AI-10): Konversationen und Nachrichten schreibt nur der Server
 * (`ConversationSyncHandler`, `ChatMessageSyncHandler`, `ConflictRule.SERVER_ONLY`); das Gerät liest sie aus dem
 * Spiegel, auch offline. Eine entstehende Antwort hat `status: 'streaming'` und `runId`; ihren Text liefert bis zum
 * Ende der Ereignisstrom `GET /api/ai/runs/{runId}/events`.
 */
export const CONVERSATION_ENTITY = 'conversation';
export const CHAT_MESSAGE_ENTITY = 'chat-message';

export type ChatRole = 'user' | 'assistant';
export type ChatMessageStatus = 'streaming' | 'done' | 'error';

export interface ConversationRecord {
  readonly id: string;
  readonly title: string | null;
  readonly lastActivityAt: string;
  /** Konversation eines Erstgesprächs (#112); der Chat zeigt sie nicht. Fehlt bei älteren Spiegeln. */
  readonly onboarding?: boolean;
}

export interface ChatMessageRecord {
  readonly id: string;
  readonly conversationId: string;
  readonly role: ChatRole;
  readonly content: string;
  readonly sentAt: string;
  readonly status: ChatMessageStatus;
  readonly errorKey: string | null;
  readonly runId: string | null;
  /** Werkzeugaufrufe der Antwort für die Chips (#101); fehlt bei älteren Spiegeln. */
  readonly actions?: readonly ChatActionRecord[];
}

/** Ein Werkzeugaufruf im Spiegel: Name, Erfolg, ggf. der betroffene Plan und der Ausgang (#102). */
export interface ChatActionRecord {
  readonly name: string;
  readonly success: boolean;
  readonly planId: string | null;
  /** Ausgang eines Werkzeugs mit mehreren Ergebnissen, z. B. `proposed` bei der Websuche; sonst fehlt er. */
  readonly outcome?: string | null;
}

/** Konversationen wie auf dem Server: zuletzt aktive zuerst, dann nach ID. */
export function byLastActivity(a: ConversationRecord, b: ConversationRecord): number {
  return instant(b.lastActivityAt) - instant(a.lastActivityAt) || a.id.localeCompare(b.id);
}

/** Nachrichten wie auf dem Server: nach Zeitpunkt, dann nach ID. */
export function bySentAt(a: ChatMessageRecord, b: ChatMessageRecord): number {
  return instant(a.sentAt) - instant(b.sentAt) || a.id.localeCompare(b.id);
}

/** Zeitpunkt als Zahl; Zeichenketten wie „…00Z“ und „…00.001Z“ lassen sich nicht als Text vergleichen. */
function instant(value: string): number {
  return Date.parse(value);
}
