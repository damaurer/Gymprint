package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.retry.NonTransientAiException;
import tools.jackson.databind.json.JsonMapper;

/**
 * {@link ReplayChatModel} (#96): deterministische Antworten aus den Aufzeichnungen, auch für Werkzeugaufrufe und
 * strukturierte Ausgabe, und der Verbindungstest gegen die mitgelieferten Aufzeichnungen.
 */
class ReplayChatModelTest {

    private final JsonMapper json = JsonMapper.builder().build();
    private final ReplayFixtures fixtures = ReplayFixtures.load("classpath*:ai/replay/*.json", json);

    @Test
    void answersFromTheRecording() {
        ChatClient client = ChatClient.create(new ReplayChatModel(fixtures, "fixtures"));
        assertThat(client.prompt().user(AiConnectionTest.REACH_PROMPT).call().content()).isEqualTo("OK");
        assertThat(client.prompt().user(AiConnectionTest.REACH_PROMPT).call().chatResponse().getMetadata().getUsage().getPromptTokens()).isPositive();
    }

    @Test
    void failsWithoutARecordingAndWithoutContentInTheMessage() {
        ChatClient client = ChatClient.create(new ReplayChatModel(fixtures, "fixtures"));
        assertThatThrownBy(() -> client.prompt().user("Knieschmerz seit Dienstag").call().content())
            .isInstanceOf(NonTransientAiException.class)
            .hasMessageNotContaining("Knieschmerz");
    }

    @Test
    void theConnectionTestPassesAgainstTheShippedRecordings() {
        AiProperties properties = new AiProperties(List.of("replay"), null, null, null, 0, null, null, 5, java.time.Duration.ofSeconds(30), "classpath*:ai/replay/*.json", null);
        ReplayProviderFactory replay = new ReplayProviderFactory(properties, json);
        ChatModelRegistry registry = new ChatModelRegistry(
            List.of(replay),
            properties,
            new AiSecrets(new org.springframework.mock.env.MockEnvironment()),
            new AiUsage(new org.springframework.beans.factory.support.StaticListableBeanFactory().getBeanProvider(io.micrometer.core.instrument.MeterRegistry.class), java.time.Clock.systemUTC(), AiCostProperties.none()),
            null,
            java.time.Clock.systemUTC(),
            json,
            new org.springframework.beans.factory.support.StaticListableBeanFactory().getBeanProvider(io.micrometer.observation.ObservationRegistry.class),
            List.of(new app.gymprint.ai.anonymization.AnonymizationAdvisor(new org.springframework.beans.factory.support.StaticListableBeanFactory().getBeanProvider(io.micrometer.core.instrument.MeterRegistry.class)))
        );
        AiModelConfig config = new AiModelConfig(
            UUID.randomUUID(),
            AiPurpose.CHAT,
            new AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, BigDecimal.ZERO, 8, 10, 1, false)
        );
        List<AiConnectionTest.CheckResult> results = new AiConnectionTest(registry, new app.gymprint.ai.anonymization.AiAnonymizer(List.of(), java.time.Clock.systemUTC(), json), new org.springframework.beans.factory.support.StaticListableBeanFactory().getBeanProvider(io.micrometer.core.instrument.MeterRegistry.class)).run(config);
        assertThat(results).extracting(AiConnectionTest.CheckResult::status).containsExactly(
            AiConnectionTest.Status.PASSED,
            AiConnectionTest.Status.PASSED,
            AiConnectionTest.Status.PASSED,
            AiConnectionTest.Status.PASSED
        );
        assertThat(AiConnectionTest.passed(results)).isTrue();
    }

    @Test
    void secretReferencesNeedThePrefix() {
        assertThat(AiSecrets.validReference("GYMPRINT_AI_KEY_MISTRAL")).isTrue();
        assertThat(AiSecrets.validReference("GYMPRINT_OIDC_CLIENT_SECRET")).isFalse();
        assertThat(AiSecrets.validReference("GYMPRINT_AI_ALLOWED_PROVIDERS")).isFalse();
        assertThat(AiSecrets.validReference("gymprint_ai_key_x")).isFalse();
        assertThat(AiSecrets.validReference(null)).isFalse();
    }

    @Test
    void streamsWordByWordWithTheTokensInTheLastPart() {
        ReplayChatModel model = new ReplayChatModel(new ReplayFixtures(List.of(new ReplayFixtures.Fixture("user", "Strom", "Eins zwei drei.", List.of(), 1))), "fixtures");
        List<org.springframework.ai.chat.model.ChatResponse> parts = model.stream(new org.springframework.ai.chat.prompt.Prompt("Strom bitte")).collectList().block();
        assertThat(parts).extracting(part -> part.getResult().getOutput().getText()).containsExactly("Eins ", "zwei ", "drei.");
        assertThat(parts.getLast().getMetadata().getUsage().getCompletionTokens()).isPositive();
        assertThat(ReplayChatModel.words("")).isEmpty();
    }
}
