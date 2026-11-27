package app.gymprint.ai.service;

import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.util.EnumSet;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * „Verlauf leeren“ (#98, FA-AI-10): löscht Konversation, Nachrichten, Werkzeugaufrufe und Läufe (Fremdschlüssel mit
 * {@code on delete cascade}) und meldet jede gelöschte Nachricht an die Änderungsfolge, damit sie auf allen Geräten
 * verschwindet. Solange ein Lauf in der Konversation arbeitet, geht das nicht (409 „Der Trainer arbeitet noch“).
 */
@Service
public class ConversationService {

    private static final EnumSet<AgentRunStatus> ACTIVE = EnumSet.of(AgentRunStatus.QUEUED, AgentRunStatus.RUNNING);

    private final ConversationRepository conversations;
    private final ChatMessageRepository messages;
    private final AgentRunRepository runs;
    private final SyncChangeRecorder changes;

    ConversationService(ConversationRepository conversations, ChatMessageRepository messages, AgentRunRepository runs, SyncChangeRecorder changes) {
        this.conversations = conversations;
        this.messages = messages;
        this.runs = runs;
        this.changes = changes;
    }

    /** Löscht eine eigene Konversation; fremde und unbekannte ergeben 404. */
    @Transactional
    public void clear(UUID ownerId, UUID conversationId) {
        Conversation conversation = conversations.requireOwned(conversationId, ownerId);
        delete(ownerId, conversation);
    }

    /** Löscht alle Konversationen der Person. */
    @Transactional
    public int clearAll(UUID ownerId) {
        List<Conversation> all = conversations.findAllByOwnerIdOrderByLastActivityAtDescIdAsc(ownerId);
        runs.findFirstByOwnerIdAndStatusIn(ownerId, ACTIVE).ifPresent(run -> {
            throw new CoachBusyException(run.getId());
        });
        all.forEach(conversation -> delete(ownerId, conversation));
        return all.size();
    }

    private void delete(UUID ownerId, Conversation conversation) {
        if (runs.existsByOwnerIdAndConversationIdAndStatusIn(ownerId, conversation.getId(), ACTIVE)) {
            throw new CoachBusyException(runs.findFirstByOwnerIdAndStatusIn(ownerId, ACTIVE).map(run -> run.getId()).orElse(null));
        }
        for (ChatMessage message : messages.findAllByOwnerIdAndConversationIdOrderBySentAtAscIdAsc(ownerId, conversation.getId())) {
            changes.record(ownerId, ChatMessageSyncHandler.ENTITY, message.getId(), SyncChangeKind.DELETED, message.getVersion());
        }
        changes.record(ownerId, ConversationSyncHandler.ENTITY, conversation.getId(), SyncChangeKind.DELETED, conversation.getVersion());
        // Nachrichten, Werkzeugaufrufe und Läufe löscht die Datenbank mit (on delete cascade)
        conversations.deleteByIdAndOwnerId(conversation.getId(), ownerId);
    }
}
