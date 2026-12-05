import type { LocalExportSection } from '../data/user-data-export';
import {
  CHAT_MESSAGE_ENTITY,
  CONVERSATION_ENTITY,
  byLastActivity,
  bySentAt,
  type ChatMessageRecord,
  type ConversationRecord,
} from './coach';

/**
 * Abschnitt `coach` der Datenauskunft ohne Server (#98), wie `CoachDataContributor`: Konversationen und Nachrichten aus
 * dem Spiegel; Werkzeugaufrufe, Läufe und Tageszähler führt nur der Server (aus dem letzten Abruf).
 */
export const coachExportSection: LocalExportSection = {
  section: 'coach',
  mirrored: ['toolInvocation', 'run', 'usage'],
  async build(db): Promise<Record<string, unknown[]>> {
    const conversations = (await db
      .records(CONVERSATION_ENTITY)
      .toArray()) as unknown as ConversationRecord[];
    const messages = (await db
      .records(CHAT_MESSAGE_ENTITY)
      .toArray()) as unknown as ChatMessageRecord[];
    const result: Record<string, unknown[]> = {};
    if (conversations.length > 0)
      result['conversation'] = [...conversations].sort(byLastActivity).map((conversation) => ({
        id: conversation.id,
        title: conversation.title ?? null,
        lastActivityAt: conversation.lastActivityAt,
      }));
    if (messages.length > 0)
      result['message'] = [...messages].sort(bySentAt).map((message) => ({
        id: message.id,
        conversationId: message.conversationId,
        role: message.role,
        content: message.content,
        sentAt: message.sentAt,
        status: message.status,
        errorKey: message.errorKey ?? null,
      }));
    return result;
  },
};
