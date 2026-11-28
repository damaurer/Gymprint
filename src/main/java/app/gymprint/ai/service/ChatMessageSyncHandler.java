package app.gymprint.ai.service;

import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ToolInvocationRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;

/**
 * Spiegel der Nachrichten im Client (#98, FA-AI-10). Eine entstehende Antwort erscheint mit {@code status}
 * {@code streaming} und {@code runId}; den Text liefert bis zum Ende der Ereignisstrom, danach die Änderungsfolge.
 * Nur der Server schreibt. {@code actions} nennt die Werkzeugaufrufe der Antwort für die Chips (#101, FA-AI-07): Name,
 * Erfolg, ggf. der betroffene Plan und der Ausgang ({@code outcome}, #102); Argumente und Ergebnisse bleiben auf dem Server.
 */
@Component
public class ChatMessageSyncHandler implements SyncHandler {

    public static final String ENTITY = "chat-message";

    private final ChatMessageRepository messages;
    private final ToolInvocationRepository invocations;

    ChatMessageSyncHandler(ChatMessageRepository messages, ToolInvocationRepository invocations) {
        this.messages = messages;
        this.invocations = invocations;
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
        return messages
            .findByIdAndOwnerId(id, ownerId)
            .map(message -> state(message, invocations.findAllByOwnerIdAndMessageIdOrderByCreatedAtAscIdAsc(ownerId, id)));
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        Map<UUID, List<ToolInvocation>> byMessage = invocations
            .findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)
            .stream()
            .collect(Collectors.groupingBy(ToolInvocation::getMessageId));
        messages
            .findAllByOwnerIdOrderBySentAtAscIdAsc(ownerId)
            .forEach(message -> sink.accept(state(message, byMessage.getOrDefault(message.getId(), List.of()))));
    }

    static Map<String, Object> state(ChatMessage message, List<ToolInvocation> tools) {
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
        state.put("actions", tools.stream().map(ChatMessageSyncHandler::action).toList());
        return state;
    }

    private static Map<String, Object> action(ToolInvocation tool) {
        Map<String, Object> action = new LinkedHashMap<>();
        action.put("name", tool.getToolName());
        action.put("success", tool.isSuccess());
        action.put("planId", tool.getPlanId());
        if (tool.getOutcome() != null) {
            action.put("outcome", tool.getOutcome());
        }
        return action;
    }
}
