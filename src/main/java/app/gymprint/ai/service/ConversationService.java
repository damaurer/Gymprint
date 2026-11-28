package app.gymprint.ai.service;

import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.domain.ExerciseProposal;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.ExerciseProposalRepository;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.ai.repository.OnboardingConversationRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.util.EnumSet;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * „Verlauf leeren“ (#98, FA-AI-10): löscht Konversation, Nachrichten, Werkzeugaufrufe und Läufe (Fremdschlüssel mit
 * {@code on delete cascade}, auch die Vorschauen des Trainers aus #102) und meldet jede gelöschte Nachricht an die Änderungsfolge, damit sie auf allen Geräten
 * verschwindet. Solange ein Lauf in der Konversation arbeitet, geht das nicht (409 „Der Trainer arbeitet noch“).
 */
@Service
public class ConversationService {

    private static final EnumSet<AgentRunStatus> ACTIVE = EnumSet.of(AgentRunStatus.QUEUED, AgentRunStatus.RUNNING);

    private final ConversationRepository conversations;
    private final ChatMessageRepository messages;
    private final AgentRunRepository runs;
    private final SyncChangeRecorder changes;
    private final ExerciseProposalRepository proposals;
    private final OnboardingConversationRepository onboardings;

    ConversationService(
        ConversationRepository conversations,
        ChatMessageRepository messages,
        AgentRunRepository runs,
        SyncChangeRecorder changes,
        ExerciseProposalRepository proposals,
        OnboardingConversationRepository onboardings
    ) {
        this.proposals = proposals;
        this.onboardings = onboardings;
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

    /**
     * Löscht alle Konversationen des Chats. Erstgespräche (#112) zeigt der Chat nicht; sie bleiben, damit ein offenes
     * Gespräch fortgesetzt werden kann und die Herkunft „aus dem Gespräch“ ihren Bezug behält.
     */
    @Transactional
    public int clearAll(UUID ownerId) {
        List<Conversation> all = conversations
            .findAllByOwnerIdOrderByLastActivityAtDescIdAsc(ownerId)
            .stream()
            .filter(conversation -> !onboardings.existsByOwnerIdAndConversationId(ownerId, conversation.getId()))
            .toList();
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
        List<ChatMessage> all = messages.findAllByOwnerIdAndConversationIdOrderBySentAtAscIdAsc(ownerId, conversation.getId());
        for (ChatMessage message : all) {
            changes.record(ownerId, ChatMessageSyncHandler.ENTITY, message.getId(), SyncChangeKind.DELETED, message.getVersion());
        }
        // Vorschauen des Trainers gehören zu ihrer Antwort (#102) und verschwinden mit ihr
        if (!all.isEmpty()) {
            for (ExerciseProposal proposal : proposals.findAllByOwnerIdAndMessageIdIn(ownerId, all.stream().map(ChatMessage::getId).toList())) {
                changes.record(ownerId, ExerciseProposalSyncHandler.ENTITY, proposal.getId(), SyncChangeKind.DELETED, proposal.getVersion());
            }
        }
        changes.record(ownerId, ConversationSyncHandler.ENTITY, conversation.getId(), SyncChangeKind.DELETED, conversation.getVersion());
        // Nachrichten, Werkzeugaufrufe und Läufe löscht die Datenbank mit (on delete cascade)
        conversations.deleteByIdAndOwnerId(conversation.getId(), ownerId);
    }
}
