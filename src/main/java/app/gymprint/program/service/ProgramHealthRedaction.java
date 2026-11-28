package app.gymprint.program.service;

import app.gymprint.profile.service.HealthDataConsentRevoked;
import app.gymprint.program.domain.PlanProposal;
import app.gymprint.program.domain.ProgramVersion;
import app.gymprint.program.repository.PlanProposalRepository;
import app.gymprint.program.repository.ProgramVersionRepository;
import java.util.UUID;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Widerruf der Einwilligung in Gesundheitsangaben (#105, #107, FA-FIT-10): Momentaufnahmen an Vorschlägen und Versionen
 * enthalten Gesundheitsangaben nur unter {@code health} und als Fakten mit {@code "section": "health"}. Beides wird in
 * der Transaktion des Widerrufs entfernt ({@code healthRedacted}). Erklärungen bleiben; sie nennen Gesundheitsangaben
 * nur vergröbert und nur, wenn die Einwilligung beim Erstellen bestand.
 */
@Component
class ProgramHealthRedaction {

    private final PlanProposalRepository proposals;
    private final ProgramVersionRepository versions;
    private final JsonMapper json;

    ProgramHealthRedaction(PlanProposalRepository proposals, ProgramVersionRepository versions, JsonMapper json) {
        this.proposals = proposals;
        this.versions = versions;
        this.json = json;
    }

    @EventListener
    void onRevoked(HealthDataConsentRevoked event) {
        UUID ownerId = event.ownerId();
        for (PlanProposal proposal : proposals.findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId)) {
            String redacted = redact(proposal.getBasis(), json);
            if (!redacted.equals(proposal.getBasis())) {
                proposal.changeBasis(redacted);
                proposals.save(proposal);
            }
        }
        for (ProgramVersion version : versions.findAllByOwnerIdOrderByValidFromAscNumberAsc(ownerId)) {
            String redacted = redact(version.getBasis(), json);
            if (!redacted.equals(version.getBasis())) {
                version.changeBasis(redacted);
                versions.save(version);
            }
        }
    }

    static String redact(String basis, JsonMapper json) {
        if (basis == null || basis.isBlank()) {
            return "{}";
        }
        try {
            JsonNode node = json.readTree(basis);
            if (!(node instanceof ObjectNode object)) {
                return basis;
            }
            boolean changed = object.remove("health") != null;
            if (object.get("facts") instanceof ArrayNode facts) {
                for (int i = facts.size() - 1; i >= 0; i--) {
                    if ("health".equals(facts.get(i).path("section").asString(""))) {
                        facts.remove(i);
                        changed = true;
                    }
                }
            }
            if (!changed) {
                return basis;
            }
            object.put("healthRedacted", true);
            return json.writeValueAsString(object);
        } catch (JacksonException e) {
            return "{\"healthRedacted\":true}";
        }
    }
}
