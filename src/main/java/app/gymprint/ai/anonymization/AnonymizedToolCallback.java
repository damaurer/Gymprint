package app.gymprint.ai.anonymization;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Werkzeug eines Laufs (#97): Platzhalter in den Argumenten werden vor dem Aufruf zu echten IDs ({@link AiRun#restore});
 * unbekannte oder fremde Platzhalter und erfundene UUIDs ergeben eine Fehlermeldung an das Modell, das Werkzeug läuft
 * dann nicht. Das Ergebnis geht beim nächsten Modellaufruf durch {@link AnonymizationAdvisor}; Werkzeuge melden IDs
 * darin über {@link AiRun#ref}.
 */
public final class AnonymizedToolCallback implements ToolCallback {

    /** Antwort an das Modell bei unbekanntem Verweis; nennt nur den Platzhalter, den es selbst geschickt hat. */
    static final String UNKNOWN_REFERENCE = "{\"error\":\"unknown_reference\",\"message\":\"Use only references from this conversation.\"}";
    static final String INVALID_ARGUMENTS = "{\"error\":\"invalid_arguments\"}";

    private final ToolCallback delegate;
    private final AiRun run;
    private final JsonMapper json;

    AnonymizedToolCallback(ToolCallback delegate, AiRun run, JsonMapper json) {
        this.delegate = delegate;
        this.run = run;
        this.json = json;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        return call(toolInput, null);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        JsonNode restored;
        try {
            restored = run.restore(json.readTree(toolInput == null || toolInput.isBlank() ? "{}" : toolInput));
        } catch (UnknownReferenceException e) {
            return UNKNOWN_REFERENCE;
        } catch (JacksonException e) {
            return INVALID_ARGUMENTS;
        }
        String input = json.writeValueAsString(restored);
        return toolContext == null ? delegate.call(input) : delegate.call(input, toolContext);
    }
}
