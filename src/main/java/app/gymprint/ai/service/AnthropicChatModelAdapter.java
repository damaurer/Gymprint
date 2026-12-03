package app.gymprint.ai.service;

import com.anthropic.errors.AnthropicIoException;
import com.anthropic.errors.AnthropicServiceException;
import org.springframework.ai.anthropic.AnthropicChatOptions;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.StructuredOutputChatOptions;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.web.client.ResourceAccessException;
import reactor.core.publisher.Flux;

/**
 * Passt die Anfragen von Gymprint an die aktuellen Claude-Modelle an (#252, ADR 0108), ohne dass Aufrufer den Anbieter
 * kennen:
 *
 * <ul>
 *   <li>Temperatur, {@code top_p} und {@code top_k} entfallen: Opus 5.5 lehnt jede Angabe mit 400 ab, Haiku und Sonnet
 *       5.5 jede vom Standard abweichende. Aufrufer setzen sie weiter für andere Anbieter.
 *   <li>Mit Denken gilt eine Mindestgrenze der Ausgabe ({@link AnthropicProperties#minMaxTokens()}), weil das Denken zur
 *       Ausgabe zählt.
 *   <li>Schemas der strukturierten Ausgabe bringt {@link AnthropicSchemas} in die angenommene Form.
 *   <li>Fehler des SDK werden wie bei den anderen Anbietern gemeldet: 429, 5xx und 529 als vorübergehend (das SDK hat
 *       dann schon wiederholt), andere Status als {@link AiHttpErrors.ProviderRejected}, Netzfehler als
 *       {@link ResourceAccessException}. Die Meldung enthält nur den Status, nie den Antworttext (TNFA-05).
 * </ul>
 */
final class AnthropicChatModelAdapter implements ChatModel {

    private final ChatModel delegate;
    private final boolean thinking;
    private final int minMaxTokens;

    AnthropicChatModelAdapter(ChatModel delegate, boolean thinking, int minMaxTokens) {
        this.delegate = delegate;
        this.thinking = thinking;
        this.minMaxTokens = minMaxTokens;
    }

    @Override
    public ChatResponse call(Prompt prompt) {
        try {
            return delegate.call(prepare(prompt));
        } catch (RuntimeException e) {
            throw translate(e);
        }
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        Prompt prepared;
        try {
            prepared = prepare(prompt);
        } catch (RuntimeException e) {
            return Flux.error(translate(e));
        }
        return delegate.stream(prepared).onErrorMap(RuntimeException.class, AnthropicChatModelAdapter::translate);
    }

    @Override
    public ChatOptions getOptions() {
        return delegate.getOptions();
    }

    /** Anfrage ohne Stichprobenparameter, mit Mindestgrenze der Ausgabe. */
    Prompt prepare(Prompt prompt) {
        ChatOptions options = prompt.getOptions();
        if (options == null) {
            // Das Modell nimmt dann seine Vorgaben (ohne Temperatur, mit maxTokens aus der Konfiguration)
            return prompt;
        }
        // Allgemeine Optionen (Aufruf ohne ChatClient) auf die Vorgaben des Modells legen, sonst fehlten Modell,
        // Schlüssel und Denken
        ChatOptions.Builder<?> builder = options instanceof AnthropicChatOptions ? options.mutate() : delegate.getOptions().mutate().combineWith(options.mutate());
        builder.temperature(null).topP(null).topK(null);
        Integer maxTokens = options.getMaxTokens();
        if (thinking && (maxTokens == null || maxTokens < minMaxTokens)) {
            builder.maxTokens(minMaxTokens);
        }
        if (options instanceof StructuredOutputChatOptions structured && structured.getOutputSchema() != null
            && builder instanceof StructuredOutputChatOptions.Builder<?> schema) {
            schema.outputSchema(AnthropicSchemas.normalize(structured.getOutputSchema()));
        }
        return prompt.mutate().chatOptions(builder.build()).build();
    }

    static RuntimeException translate(RuntimeException error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof AnthropicServiceException service) {
                int status = service.statusCode();
                String message = "AI provider responded " + status;
                if (status == 429 || status >= 500) {
                    return new TransientAiException(message);
                }
                return new AiHttpErrors.ProviderRejected(message, status);
            }
            if (t instanceof AnthropicIoException) {
                return new ResourceAccessException("AI provider unreachable");
            }
        }
        return error;
    }
}
