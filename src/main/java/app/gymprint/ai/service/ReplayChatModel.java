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
import reactor.core.publisher.Flux;

/**
 * Modell mit aufgezeichneten Antworten für Tests und Entwicklung (#96, docs/02 §4, ADR 0069): deterministisch, ohne
 * Netz, auch für Werkzeugaufrufe und strukturierte Ausgabe. Die Antwort bestimmt die erste {@link ReplayFixtures.Fixture}
 * , deren Bedingung auf die letzte Nachricht passt; ohne passende Aufzeichnung scheitert der Aufruf (ohne Inhalt in der
 * Meldung). Als Strom ({@link #stream}) kommt der Text wortweise, die Tokens im letzten Teil. Aufzeichnungen entstehen lokal mit echtem Schlüssel über {@link RecordingChatModel}.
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
        return answer(prompt.getInstructions(), fixture(prompt));
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.defer(() -> {
            ReplayFixtures.Fixture fixture = fixture(prompt);
            ChatResponse whole = answer(prompt.getInstructions(), fixture);
            List<String> words = words(fixture.text());
            Flux<ChatResponse> parts = Flux.range(0, Math.max(1, words.size())).map(i -> {
                boolean last = i >= words.size() - 1;
                String text = words.isEmpty() ? "" : words.get(i);
                AssistantMessage.Builder message = AssistantMessage.builder().content(text);
                if (last) {
                    message.toolCalls(whole.getResult().getOutput().getToolCalls());
                }
                ChatResponseMetadata metadata = last ? whole.getMetadata() : ChatResponseMetadata.builder().model(model).build();
                return new ChatResponse(List.of(new Generation(message.build())), metadata);
            });
            return fixture.chunkDelayMs() > 0 ? parts.delayElements(java.time.Duration.ofMillis(fixture.chunkDelayMs())) : parts;
        });
    }

    /** Wörter samt folgendem Leerraum, zusammengesetzt wieder der ganze Text. */
    static List<String> words(String text) {
        if (text == null || text.isEmpty()) {
            return List.of();
        }
        return List.of(text.split("(?<=\\s)(?=\\S)"));
    }

    private ReplayFixtures.Fixture fixture(Prompt prompt) {
        List<Message> messages = prompt.getInstructions();
        Message last = messages.isEmpty() ? null : messages.getLast();
        return fixtures
            .find(last == null ? null : role(last), last == null ? "" : text(last), last == null ? null : image(last))
            .orElseThrow(() -> new NonTransientAiException("Replay: no recorded answer"));
    }

    private ChatResponse answer(List<Message> messages, ReplayFixtures.Fixture fixture) {
        long n = calls.incrementAndGet();
        List<AssistantMessage.ToolCall> toolCalls = new ArrayList<>();
        for (int i = 0; i < fixture.toolCalls().size(); i++) {
            ReplayFixtures.ToolCall call = fixture.toolCalls().get(i);
            toolCalls.add(new AssistantMessage.ToolCall("replay-" + n + "-" + i, "function", call.name(), call.arguments()));
        }
        AssistantMessage answer = AssistantMessage.builder().content(fixture.text()).toolCalls(toolCalls).build();
        int promptTokens = messages.stream().mapToInt(message -> tokens(text(message))).sum();
        int completionTokens = tokens(fixture.text()) + toolCalls.stream().mapToInt(call -> tokens(call.arguments())).sum();
        AiTokens recorded = fixture.usage();
        // Wie Spring AI bei Claude: Eingabe mit Cache-Anteilen, diese zusätzlich einzeln (#254)
        DefaultUsage usage = recorded == null
            ? new DefaultUsage(promptTokens, completionTokens)
            : new DefaultUsage(
                Math.toIntExact(recorded.prompt()),
                Math.toIntExact(recorded.output()),
                Math.toIntExact(recorded.prompt() + recorded.output()),
                null,
                recorded.cacheRead(),
                recorded.cacheWrite()
            );
        ChatResponseMetadata metadata = ChatResponseMetadata.builder().model(model).usage(usage).build();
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

    /** Abmessungen des ersten Bildes einer Nachricht ({@code BREITExHÖHE}), sonst {@code null} (#253). */
    static String image(Message message) {
        if (!(message instanceof org.springframework.ai.chat.messages.UserMessage user) || user.getMedia().isEmpty()) {
            return null;
        }
        if (!(user.getMedia().getFirst().getData() instanceof byte[] bytes)) {
            return "unreadable";
        }
        try {
            java.awt.image.BufferedImage image = javax.imageio.ImageIO.read(new java.io.ByteArrayInputStream(bytes));
            return image == null ? "unreadable" : image.getWidth() + "x" + image.getHeight();
        } catch (java.io.IOException e) {
            return "unreadable";
        }
    }

    /** Grobe Schätzung wie bei den Anbietern: etwa vier Zeichen je Token. */
    private static int tokens(String text) {
        return text == null || text.isEmpty() ? 0 : Math.max(1, text.length() / 4);
    }
}
