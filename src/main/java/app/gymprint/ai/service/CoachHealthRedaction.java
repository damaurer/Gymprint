package app.gymprint.ai.service;

import app.gymprint.ai.domain.OnboardingConversation;
import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.OnboardingConversationRepository;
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
 * sie nennen Gesundheitsangaben nur vergröbert. Im Feldstand der Erstgespräche (#111) entfallen Einschränkungen mit
 * Zitat, die Einwilligung im Gespräch gilt nicht mehr.
 */
@Component
class CoachHealthRedaction {

    private final ToolInvocationRepository invocations;
    private final AgentRunRepository runs;
    private final JsonMapper json;
    private final OnboardingConversationRepository onboardings;
    private final OnboardingStore store;

    CoachHealthRedaction(
        ToolInvocationRepository invocations,
        AgentRunRepository runs,
        JsonMapper json,
        OnboardingConversationRepository onboardings,
        OnboardingStore store
    ) {
        this.invocations = invocations;
        this.runs = runs;
        this.json = json;
        this.onboardings = onboardings;
        this.store = store;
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
        for (OnboardingConversation onboarding : onboardings.findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId)) {
            OnboardingState state = store.state(onboarding);
            OnboardingState.Field limitations = state.fields.get(OnboardingField.LIMITATIONS.wire());
            boolean health = limitations != null && (limitations.value != null || limitations.quote != null);
            if (!health && !OnboardingState.CONSENT_GRANTED.equals(state.consent)) {
                continue;
            }
            if (limitations != null) {
                limitations.clear();
                limitations.changed = false;
            }
            if (OnboardingState.CONSENT_GRANTED.equals(state.consent)) {
                state.consent = null;
            }
            store.save(onboarding, state);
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
