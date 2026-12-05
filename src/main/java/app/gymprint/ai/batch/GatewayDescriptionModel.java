package app.gymprint.ai.batch;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.service.AiGateway;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;

/**
 * Modell des Stapellaufs über {@link AiGateway#withoutPerson}: aktive Konfiguration des Zwecks {@code chat}, dieselbe
 * Kette wie im Betrieb (Ausfallschutz, Parallelität, Metriken, Anonymisierung), ohne Werkzeuge (#104).
 */
public final class GatewayDescriptionModel implements LibraryDescriptionBatch.Model {

    private final AiGateway gateway;

    public GatewayDescriptionModel(AiGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    public LibraryDescriptionBatch.Answer call(String system, String user) {
        try (AiGateway.Client client = gateway.withoutPerson(AiTask.LIBRARY_DESCRIPTION)) {
            ChatResponse response = client
                .prompt()
                .system(system)
                .user(user)
                .options(ChatOptions.builder().maxTokens(400).temperature(0.3))
                .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                .call()
                .chatResponse();
            String text = response == null || response.getResult() == null ? null : response.getResult().getOutput().getText();
            Usage usage = response == null || response.getMetadata() == null ? null : response.getMetadata().getUsage();
            long prompt = usage == null || usage.getPromptTokens() == null ? 0 : usage.getPromptTokens();
            long completion = usage == null || usage.getCompletionTokens() == null ? 0 : usage.getCompletionTokens();
            return new LibraryDescriptionBatch.Answer(text, prompt, completion);
        }
    }
}
