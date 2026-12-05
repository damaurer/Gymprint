package app.gymprint.ai.service;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.DefaultUsage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.retry.NonTransientAiException;

/**
 * Modell mit aufgezeichneten Antworten für Tests und Entwicklung (#96, docs/02 §4, ADR 0069): deterministisch, ohne
 * Netz, auch für Werkzeugaufrufe und strukturierte Ausgabe. Die Antwort bestimmt die erste {@link ReplayFixtures.Fixture}
 * , deren Bedingung auf die letzte Nachricht passt; ohne passende Aufzeichnung scheitert der Aufruf (ohne Inhalt in der
 * Meldung). Aufzeichnungen entstehen lokal mit echtem Schlüssel über {@link RecordingChatModel}.
 */
final class ReplayChatModel implements ChatModel {

    private final ReplayFixtures fixtures;
    private final String model;
    private final AtomicLong calls = new AtomicLong();

    ReplayChatModel(ReplayFixtures fixtures, String model) {
        this.fixtures = fixtures;
        this.model = model;
    }

    @Override
    public ChatResponse call(Prompt prompt) {
        List<Message> messages = prompt.getInstructions();
        Message last = messages.isEmpty() ? null : messages.getLast();
        ReplayFixtures.Fixture fixture = fixtures
            .find(last == null ? null : role(last), last == null ? "" : text(last))
            .orElseThrow(() -> new NonTransientAiException("Replay: no recorded answer"));
        long n = calls.incrementAndGet();
        List<AssistantMessage.ToolCall> toolCalls = new ArrayList<>();
        for (int i = 0; i < fixture.toolCalls().size(); i++) {
            ReplayFixtures.ToolCall call = fixture.toolCalls().get(i);
            toolCalls.add(new AssistantMessage.ToolCall("replay-" + n + "-" + i, "function", call.name(), call.arguments()));
        }
        AssistantMessage answer = AssistantMessage.builder().content(fixture.text()).toolCalls(toolCalls).build();
        int promptTokens = messages.stream().mapToInt(message -> tokens(text(message))).sum();
        int completionTokens = tokens(fixture.text()) + toolCalls.stream().mapToInt(call -> tokens(call.arguments())).sum();
        ChatResponseMetadata metadata = ChatResponseMetadata.builder()
            .model(model)
            .usage(new DefaultUsage(promptTokens, completionTokens))
            .build();
        return new ChatResponse(List.of(new Generation(answer)), metadata);
    }

    @Override
    public ChatOptions getOptions() {
        return ReplayChatOptions.create().model(model).build();
    }

    static String role(Message message) {
        return message.getMessageType() == MessageType.TOOL ? "tool" : message.getMessageType().getValue();
    }

    static String text(Message message) {
        if (message instanceof ToolResponseMessage tool) {
            return tool.getResponses().stream().map(ToolResponseMessage.ToolResponse::responseData).collect(Collectors.joining("\n"));
        }
        String text = message.getText();
        return text == null ? "" : text;
    }

    /** Grobe Schätzung wie bei den Anbietern: etwa vier Zeichen je Token. */
    private static int tokens(String text) {
        return text == null || text.isEmpty() ? 0 : Math.max(1, text.length() / 4);
    }
}
