package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.AiRun;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.DefaultToolDefinition;
import org.springframework.ai.tool.definition.ToolDefinition;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

/**
 * Ein {@link CoachTool} als Spring-AI-Werkzeug für genau einen Lauf: die Person steht fest, die Argumente kommen schon
 * mit echten IDs ({@code AnonymizedToolCallback} liegt außen). Ergebnis immer JSON; Fehler im Werkzeug werden zu
 * {@code tool_failed} ohne Inhalt, protokolliert nur mit Name und Fehlerklasse (TNFA-05).
 */
final class CoachToolCallback implements ToolCallback {

    private static final Logger LOG = LoggerFactory.getLogger(CoachToolCallback.class);

    private final CoachTool tool;
    private final UUID ownerId;
    private final AiRun run;
    private final ToolSession session;
    private final JsonMapper json;
    private final ToolDefinition definition;

    CoachToolCallback(CoachTool tool, UUID ownerId, AiRun run, ToolSession session, JsonMapper json) {
        this.tool = tool;
        this.ownerId = ownerId;
        this.run = run;
        this.session = session;
        this.json = json;
        this.definition = DefaultToolDefinition.builder().name(tool.name()).description(tool.description()).inputSchema(tool.inputSchema()).build();
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return definition;
    }

    @Override
    public String call(String toolInput) {
        ToolResult result;
        try {
            ToolArguments arguments = new ToolArguments(json.readTree(toolInput == null || toolInput.isBlank() ? "{}" : toolInput));
            result = tool.call(new ToolRequest(ownerId, run, arguments, session));
        } catch (JacksonException e) {
            result = ToolResult.error("invalid_arguments", "Arguments must be a JSON object.");
        } catch (ToolArgumentException e) {
            result = ToolResult.error("invalid_arguments", e.getMessage());
        } catch (UnknownToolReferenceException e) {
            result = ToolResult.error("unknown_reference", "Use only references from this conversation.");
        } catch (RuntimeException e) {
            LOG.warn("Werkzeug {} fehlgeschlagen ({})", tool.name(), e.getClass().getSimpleName());
            result = ToolResult.error("tool_failed", null);
        }
        return json.writeValueAsString(result.payload());
    }
}
