package app.gymprint.ai.service;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import tools.jackson.databind.json.JsonMapper;

/**
 * Aufnahmemodus (#96, ADR 0069), nur für lokale Läufe mit echtem Schlüssel ({@code gymprint.ai.record-dir}): reicht
 * jeden Aufruf an den echten Anbieter weiter und schreibt Bedingung und Antwort als Aufzeichnung für
 * {@link ReplayChatModel} in den Ordner. Die Dateien enthalten Prompt-Ausschnitte; sie gehören erst nach Durchsicht ins
 * Repository (keine echten Personendaten).
 */
final class RecordingChatModel implements ChatModel {

    private final ChatModel delegate;
    private final Path dir;
    private final JsonMapper json;
    private final AtomicLong counter = new AtomicLong();

    RecordingChatModel(ChatModel delegate, Path dir, JsonMapper json) {
        this.delegate = delegate;
        this.dir = dir;
        this.json = json;
    }

    @Override
    public ChatResponse call(Prompt prompt) {
        ChatResponse response = delegate.call(prompt);
        List<Message> messages = prompt.getInstructions();
        if (messages.isEmpty() || response.getResult() == null) {
            return response;
        }
        Message last = messages.getLast();
        AssistantMessage answer = response.getResult().getOutput();
        List<Map<String, Object>> calls = answer
            .getToolCalls()
            .stream()
            .map(call -> Map.<String, Object>of("name", call.name(), "arguments", json.readTree(call.arguments())))
            .toList();
        Map<String, Object> fixture = Map.of(
            "role",
            ReplayChatModel.role(last),
            "contains",
            ReplayChatModel.text(last),
            "text",
            answer.getText() == null ? "" : answer.getText(),
            "toolCalls",
            calls
        );
        try {
            Files.createDirectories(dir);
            Path file = dir.resolve("recorded-" + System.currentTimeMillis() + "-" + counter.incrementAndGet() + ".json");
            Files.writeString(file, json.writerWithDefaultPrettyPrinter().writeValueAsString(Map.of("fixtures", List.of(fixture))));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return response;
    }

    @Override
    public ChatOptions getOptions() {
        return delegate.getOptions();
    }
}
