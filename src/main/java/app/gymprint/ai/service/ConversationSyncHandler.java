package app.gymprint.ai.service;

import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.ai.repository.OnboardingConversationRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Spiegel der Konversationen im Client (#98, FA-AI-10): auf allen Geräten sichtbar und offline lesbar. Geschrieben wird
 * nur auf dem Server (Nachricht senden, „Verlauf leeren“ über REST); jede Operation aus der Warteschlange wird
 * abgewiesen. {@code onboarding} kennzeichnet die Konversation eines Erstgesprächs (#112): Der Chat des Trainers zeigt
 * sie nicht, das Erstgespräch liest seinen Verlauf über {@code /api/ai/onboarding}.
 */
@Component
public class ConversationSyncHandler implements SyncHandler {

    public static final String ENTITY = "conversation";

    private final ConversationRepository conversations;
    private final OnboardingConversationRepository onboardings;

    ConversationSyncHandler(ConversationRepository conversations, OnboardingConversationRepository onboardings) {
        this.conversations = conversations;
        this.onboardings = onboardings;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.SERVER_ONLY;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return conversations
            .findByIdAndOwnerId(id, ownerId)
            .map(conversation -> state(conversation, onboardings.existsByOwnerIdAndConversationId(ownerId, conversation.getId())));
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        Set<UUID> onboarding = onboardings
            .findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId)
            .stream()
            .map(entry -> entry.getConversationId())
            .collect(Collectors.toSet());
        conversations
            .findAllByOwnerIdOrderByLastActivityAtDescIdAsc(ownerId)
            .forEach(conversation -> sink.accept(state(conversation, onboarding.contains(conversation.getId()))));
    }

    static Map<String, Object> state(Conversation conversation, boolean onboarding) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", conversation.getId());
        state.put("version", conversation.getVersion());
        state.put("title", conversation.getTitle());
        state.put("lastActivityAt", conversation.getLastActivityAt().toString());
        state.put("onboarding", onboarding);
        return state;
    }
}
