package app.gymprint.ai.service;

import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Spiegel der Nachrichten im Client (#98, FA-AI-10). Eine entstehende Antwort erscheint mit {@code status}
 * {@code streaming} und {@code runId}; den Text liefert bis zum Ende der Ereignisstrom, danach die Änderungsfolge.
 * Nur der Server schreibt.
 */
@Component
public class ChatMessageSyncHandler implements SyncHandler {

    public static final String ENTITY = "chat-message";

    private final ChatMessageRepository messages;

    ChatMessageSyncHandler(ChatMessageRepository messages) {
        this.messages = messages;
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
        return messages.findByIdAndOwnerId(id, ownerId).map(ChatMessageSyncHandler::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        messages.findAllByOwnerIdOrderBySentAtAscIdAsc(ownerId).forEach(message -> sink.accept(state(message)));
    }

    static Map<String, Object> state(ChatMessage message) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", message.getId());
        state.put("version", message.getVersion());
        state.put("conversationId", message.getConversationId());
        state.put("role", message.getRole().wire());
        state.put("content", message.getContent());
        state.put("sentAt", message.getSentAt().toString());
        state.put("status", message.getStatus().wire());
        state.put("errorKey", message.getErrorKey());
        state.put("runId", message.getRunId());
        return state;
    }
}
