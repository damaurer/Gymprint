package app.gymprint.ai.anonymization;

import app.gymprint.ai.service.AiRequestAdvisor;
import app.gymprint.ai.service.AiUnavailableException;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

/**
 * Pflicht in jedem {@code ChatClient} (#97, docs/02 §3.7.16): sitzt hinter dem Ausfallschutz und damit innerhalb der
 * Werkzeugschleife, sieht also jeden einzelnen Modellaufruf mit dem ganzen Verlauf (Systemtext, Nachrichten,
 * Werkzeugaufrufe und -ergebnisse). Ohne {@link AiRun} im Kontext, mit Ton, mit Bildern, die der Lauf nicht selbst
 * angemeldet hat ({@link AiRun#image}), oder mit Text aus dem
 * Kontrahenten-Modus geht nichts hinaus ({@link AiUnavailableException}, Grund {@code not_anonymized}). Sonst läuft
 * jede Nachricht durch {@link AiRun#scrub}; die gesendete Fassung behält der Lauf für Debug-Ansicht und
 * Verbindungstest. Kennzahl {@code gymprint.ai.anonymization.masked} (Tags {@code task}, {@code kind}) und
 * {@link #FAILURES} ({@code check}), nie Inhalte.
 *
 * <p>Auch {@link StreamAdvisor}: {@code ChatClient.stream()} durchläuft nur Stream-Advisor, ein reiner
 * {@code CallAdvisor} würde dort übersprungen und die Anfrage ginge unverändert zum Anbieter.
 */
@Component
public class AnonymizationAdvisor implements AiRequestAdvisor, StreamAdvisor {

    /** Nach dem Ausfallschutz ({@code AiResilienceAdvisor.ORDER}), vor dem Modell. */
    public static final int ORDER = org.springframework.core.Ordered.HIGHEST_PRECEDENCE + 2_000;

    /** Gesperrte Anfragen und durchgefallene Kanarienprüfungen ({@code check}), #124. */
    public static final String FAILURES = "gymprint.ai.anonymization.failures";

    private final ObjectProvider<MeterRegistry> meters;

    public AnonymizationAdvisor(ObjectProvider<MeterRegistry> meters) {
        this.meters = meters;
    }

    @Override
    public ChatClientResponse adviseCall(ChatClientRequest request, CallAdvisorChain chain) {
        return chain.nextCall(anonymize(request));
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(ChatClientRequest request, StreamAdvisorChain chain) {
        // Vor dem Abonnieren anonymisieren: ein Fehler bricht ab, bevor etwas gesendet wird
        return Flux.defer(() -> chain.nextStream(anonymize(request)));
    }

    private ChatClientRequest anonymize(ChatClientRequest request) {
        try {
            return anonymizeOrThrow(request);
        } catch (ExcludedContentException e) {
            failed("excluded_content");
            throw e;
        } catch (AiUnavailableException e) {
            failed(e.reason() == AiUnavailableException.Reason.NOT_ANONYMIZED ? "not_anonymized" : "other");
            throw e;
        }
    }

    /**
     * Fehlgeschlagene Prüfung (#124, docs/03 B6 „Anonymisierung“): Anfrage gesperrt, weil kein Lauf, Ton, Bilder,
     * unbekannte Nachrichten oder Kontrahenten-Text. Jede einzelne löst einen Alarm aus; nie Inhalte.
     */
    private void failed(String check) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            registry.counter(FAILURES, "check", check).increment();
        }
    }

    private ChatClientRequest anonymizeOrThrow(ChatClientRequest request) {
        AiRun run = AiRun.from(request.context()).orElseThrow(() -> new AiUnavailableException(AiUnavailableException.Reason.NOT_ANONYMIZED));
        Prompt prompt = request.prompt();
        List<Message> anonymized = new ArrayList<>();
        List<String> texts = new ArrayList<>();
        for (Message message : prompt.getInstructions()) {
            Message clean = anonymize(message, run);
            anonymized.add(clean);
            texts.add(text(clean));
        }
        count(run);
        run.recordSent(texts);
        return request.mutate().prompt(prompt.mutate().messages(anonymized).build()).build();
    }

    private static Message anonymize(Message message, AiRun run) {
        return switch (message) {
            case SystemMessage system -> SystemMessage.builder().text(orEmpty(run.scrub(system.getText()))).metadata(system.getMetadata()).build();
            case UserMessage user -> {
                // Ton geht nie an den Anbieter (docs/02 §3.7.16 „Audio“); Bilder nur, wenn der Lauf sie selbst angemeldet
                // hat (Geräteerkennung, #253: vom Server neu kodiert, ohne Metadaten)
                if (!user.getMedia().stream().allMatch(run::allowsImage)) {
                    throw new AiUnavailableException(AiUnavailableException.Reason.NOT_ANONYMIZED);
                }
                yield UserMessage.builder().text(orEmpty(run.scrub(user.getText()))).media(user.getMedia()).metadata(user.getMetadata()).build();
            }
            case AssistantMessage assistant -> {
                if (!assistant.getMedia().isEmpty()) {
                    throw new AiUnavailableException(AiUnavailableException.Reason.NOT_ANONYMIZED);
                }
                List<AssistantMessage.ToolCall> calls = assistant
                    .getToolCalls()
                    .stream()
                    .map(call -> new AssistantMessage.ToolCall(call.id(), call.type(), call.name(), run.scrub(call.arguments())))
                    .toList();
                yield AssistantMessage.builder().content(run.scrub(assistant.getText())).properties(assistant.getMetadata()).toolCalls(calls).build();
            }
            case ToolResponseMessage tool -> ToolResponseMessage.builder()
                .responses(tool.getResponses().stream().map(response -> new ToolResponseMessage.ToolResponse(response.id(), response.name(), run.scrub(response.responseData()))).toList())
                .metadata(tool.getMetadata())
                .build();
            default -> throw new AiUnavailableException(AiUnavailableException.Reason.NOT_ANONYMIZED);
        };
    }

    /** Text einer Nachricht wie gesendet, mit Werkzeugaufrufen. */
    static String text(Message message) {
        StringBuilder text = new StringBuilder(message.getMessageType().getValue()).append(": ");
        if (message instanceof ToolResponseMessage tool) {
            tool.getResponses().forEach(response -> text.append(response.name()).append(" → ").append(response.responseData()).append('\n'));
            return text.toString();
        }
        text.append(message.getText() == null ? "" : message.getText());
        if (message instanceof UserMessage user) {
            // Bilder nur als Vermerk (Debug-Ansicht, Verbindungstest), nie ihr Inhalt
            user.getMedia().forEach(media -> text.append("\n[Bild ").append(media.getMimeType()).append(']'));
        }
        if (message instanceof AssistantMessage assistant) {
            assistant.getToolCalls().forEach(call -> text.append('\n').append(call.name()).append('(').append(call.arguments()).append(')'));
        }
        return text.toString();
    }

    private void count(AiRun run) {
        Map<MaskKind, Integer> masked = run.drainMasked();
        MeterRegistry registry = meters.getIfAvailable();
        if (registry == null) {
            return;
        }
        masked.forEach((kind, n) -> registry.counter("gymprint.ai.anonymization.masked", "task", run.task().wire(), "kind", kind.wire()).increment(n));
    }

    private static String orEmpty(String text) {
        return text == null ? "" : text;
    }

    @Override
    public String getName() {
        return "gymprint-anonymization";
    }

    @Override
    public int getOrder() {
        return ORDER;
    }
}
