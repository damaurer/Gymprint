package app.gymprint.ai.service;

import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.ToolInvocationRepository;
import app.gymprint.ai.tool.ToolRegistry;
import app.gymprint.profile.service.HealthDataConsentRevoked;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Widerruf der Einwilligung in Gesundheitsangaben (#105, docs/03 B8): Gespeicherte Ergebnisse von
 * {@code get_fitness_profile} sind Momentaufnahmen mit Gesundheitsangaben. Der Abschnitt {@code health} wird in der
 * Transaktion des Widerrufs geschwärzt, die Debug-Spur dieser Läufe gelöscht. Die Antworttexte des Trainers bleiben;
 * sie nennen Gesundheitsangaben nur vergröbert.
 */
@Component
class CoachHealthRedaction {

    private final ToolInvocationRepository invocations;
    private final AgentRunRepository runs;
    private final JsonMapper json;

    CoachHealthRedaction(ToolInvocationRepository invocations, AgentRunRepository runs, JsonMapper json) {
        this.invocations = invocations;
        this.runs = runs;
        this.json = json;
    }

    @EventListener
    void onRevoked(HealthDataConsentRevoked event) {
        UUID ownerId = event.ownerId();
        Set<UUID> messages = new HashSet<>();
        for (ToolInvocation invocation : invocations.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)) {
            if (!ToolRegistry.FITNESS_PROFILE_TOOL.equals(invocation.getToolName())) {
                continue;
            }
            messages.add(invocation.getMessageId());
            String redacted = redact(invocation.getResult());
            if (redacted != null && !redacted.equals(invocation.getResult())) {
                invocation.redactResult(redacted);
                invocations.save(invocation);
            }
        }
        for (UUID messageId : messages) {
            runs.findFirstByOwnerIdAndMessageId(ownerId, messageId).filter(run -> run.getDebug() != null).ifPresent(run -> {
                run.redactDebug();
                runs.save(run);
            });
        }
    }

    private String redact(String result) {
        if (result == null) {
            return null;
        }
        try {
            JsonNode node = json.readTree(result);
            if (node instanceof ObjectNode object && object.has("health")) {
                object.remove("health");
                object.put("healthRedacted", true);
                return json.writeValueAsString(object);
            }
            return result;
        } catch (JacksonException e) {
            // Abgeschnittenes oder fremdes Ergebnis: ganz schwärzen
            return "{\"healthRedacted\":true}";
        }
    }
}
