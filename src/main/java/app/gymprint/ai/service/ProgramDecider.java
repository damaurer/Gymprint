package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.tool.ProgramSignals;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Einzelfallentscheidung der Nacht (#109, FR-31): ein kurzer Modellaufruf mit den Signalen als Fakten und
 * strukturierter Antwort. Läuft über {@link AiGateway} (Zugang, Anonymisierung, Ausfallschutz); Tokens zählen zum Tag
 * der Person. Leer, wenn der Trainer nicht verfügbar ist oder die Antwort nicht passt: dann gibt es in dieser Nacht
 * keine Entscheidung.
 */
public interface ProgramDecider {
    Optional<ProgramSignals.Decision> decide(UUID ownerId, List<ProgramSignals.Signal> signals, List<String> rejectionReasons);

    @Component
    class Model implements ProgramDecider {

        private static final Logger LOG = LoggerFactory.getLogger(ProgramDecider.class);

        private final AiGateway gateway;
        private final CoachQuota quota;
        private final JsonMapper json;

        Model(AiGateway gateway, CoachQuota quota, JsonMapper json) {
            this.gateway = gateway;
            this.quota = quota;
            this.json = json;
        }

        @Override
        public Optional<ProgramSignals.Decision> decide(UUID ownerId, List<ProgramSignals.Signal> signals, List<String> rejectionReasons) {
            long prompt = 0;
            long completion = 0;
            try (AiGateway.Client client = gateway.client(ownerId, AiTask.PLAN_GENERATION)) {
                String language = client.run().language();
                ChatResponse response = client
                    .prompt()
                    .user(ProgramSignals.prompt(signals, rejectionReasons, language))
                    .options(ChatOptions.builder().maxTokens(300).temperature(0.0))
                    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                    .advisors(advisor ->
                        advisor
                            .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), ProgramSignals.schema(json))
                            .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                    )
                    .call()
                    .chatResponse();
                if (response == null || response.getResult() == null || response.getResult().getOutput() == null) {
                    return Optional.empty();
                }
                Usage usage = response.getMetadata() == null ? null : response.getMetadata().getUsage();
                if (usage != null) {
                    prompt = usage.getPromptTokens() == null ? 0 : usage.getPromptTokens();
                    completion = usage.getCompletionTokens() == null ? 0 : usage.getCompletionTokens();
                }
                String text = response.getResult().getOutput().getText();
                return text == null ? Optional.empty() : ProgramSignals.parse(client.run().restoreText(text), json);
            } catch (AiUnavailableException e) {
                return Optional.empty();
            } catch (RuntimeException e) {
                // nur die Art des Fehlers (TNFA-05)
                LOG.warn("Nächtliche Programmentscheidung fehlgeschlagen ({})", e.getClass().getSimpleName());
                return Optional.empty();
            } finally {
                if (prompt > 0 || completion > 0) {
                    try {
                        quota.tokens(ownerId, prompt, completion);
                    } catch (RuntimeException e) {
                        LOG.warn("Tokens der Programmentscheidung nicht gezählt ({})", e.getClass().getSimpleName());
                    }
                }
            }
        }
    }
}
