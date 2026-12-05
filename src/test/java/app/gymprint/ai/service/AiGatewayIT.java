package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.config.PhotonStubTestcontainer;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import app.gymprint.test.AbstractRepositoryIT;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.logging.LogLevel;
import org.springframework.boot.logging.LoggingSystem;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

/**
 * Zugang zum Sprachmodell (#96): Ist der KI-Trainer für die Person oder global aus, verlässt keine Anfrage den Server
 * (WireMock zählt null Aufrufe); Umschalten ohne Neuauslieferung, Wiederholung bei 429, keine Inhalte in Logs und
 * Beobachtungen. Der KI-Anbieter ist der WireMock aus {@link PhotonStubTestcontainer} (Region {@code test}).
 */
@ExtendWith(OutputCaptureExtension.class)
class AiGatewayIT extends AbstractRepositoryIT {

    private static final String COMPLETIONS = "/v1/chat/completions";
    private static final List<String> MAPPINGS = new ArrayList<>();

    @Autowired
    private AiGateway gateway;

    @Autowired
    private app.gymprint.account.service.UserProfileService profiles;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private UserSettingsRepository userSettings;

    @Autowired
    private ObservationRegistry observations;

    @Autowired
    private LoggingSystem logging;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    /** Erst im ersten Test: der Stub startet mit dem Spring-Kontext. */
    void stubProvider() throws Exception {
        if (!MAPPINGS.isEmpty()) {
            return;
        }
        // Der Container wird wiederverwendet: Szenarien früherer Läufe zurücksetzen
        PhotonStubTestcontainer.resetScenarios();
        MAPPINGS.add(PhotonStubTestcontainer.addMapping(completion(5, null, "OK", null, null)));
        // 429 beim ersten Aufruf mit retry-model, danach Erfolg
        MAPPINGS.add(
            PhotonStubTestcontainer.addMapping(
                """
                {"priority": 1, "scenarioName": "ai-retry", "requiredScenarioState": "Started", "newScenarioState": "second",
                 "request": {"method": "POST", "urlPath": "%s", "bodyPatterns": [{"contains": "\\"retry-model\\""}]},
                 "response": {"status": 429, "headers": {"Content-Type": "application/json"}, "body": "{\\"message\\":\\"slow down\\"}"}}
                """.formatted(COMPLETIONS)
            )
        );
        MAPPINGS.add(PhotonStubTestcontainer.addMapping(completion(1, "retry-model", "nach Wiederholung", "ai-retry", "second")));
    }

    @AfterAll
    static void removeStubs() throws Exception {
        for (String id : MAPPINGS) {
            PhotonStubTestcontainer.removeMapping(id);
        }
        MAPPINGS.clear();
    }

    @BeforeEach
    void allOff() throws Exception {
        stubProvider();
        AiTestSupport.reset(tx, configs, platform);
    }

    @Test
    void nothingLeavesTheServerWhenThePersonSwitchedTheCoachOff() throws Exception {
        UUID owner = newOwner();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral("mistral-test"));
        tx.executeWithoutResult(status -> {
            UserSettings settings = new UserSettings(owner);
            settings.changeAiEnabled(false);
            userSettings.save(settings);
        });
        int before = requests();

        assertThatThrownBy(() -> gateway.client(owner, AiTask.CHAT))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.USER_DISABLED));
        assertThatThrownBy(() -> gateway.client(owner, AiTask.VOICE_COMMAND)).isInstanceOf(AiUnavailableException.class);

        assertThat(requests()).isEqualTo(before);
    }

    @Test
    void nothingLeavesTheServerWhenTheCoachIsOffForEveryone() throws Exception {
        UUID owner = newOwner();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral("mistral-test"));
        tx.executeWithoutResult(status -> platform.findById(app.gymprint.ai.domain.AiPlatformSetting.ID).orElseThrow().changeCoachEnabled(false));
        int before = requests();

        assertThatThrownBy(() -> gateway.client(owner, AiTask.CHAT))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.GLOBALLY_DISABLED));

        assertThat(requests()).isEqualTo(before);
    }

    @Test
    void withoutAnActiveConfigurationNothingIsSent() throws Exception {
        int before = requests();
        assertThatThrownBy(() -> gateway.client(newOwner(), AiTask.VOICE_COMMAND))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.NOT_CONFIGURED));
        assertThat(requests()).isEqualTo(before);
    }

    @Test
    void switchingTheConfigurationTakesEffectWithTheNextCall() throws Exception {
        // Nicht „Test Person“: die Anonymisierung maskiert den eigenen Namen, auch „test“ im Prüftext der Aufzeichnung
        UUID owner = profiles.profileIdFor(
            new org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser(
                List.of(),
                org.springframework.security.oauth2.core.oidc.OidcIdToken.withTokenValue("t")
                    .subject(UUID.randomUUID().toString())
                    .claim("name", "Erika Mustermann")
                    .issuedAt(java.time.Instant.now())
                    .expiresAt(java.time.Instant.now().plusSeconds(60))
                    .build()
            )
        );
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.replay());
        int before = requests();
        assertThat(ask(owner, "Gymprint connection test: reply with the single word OK.")).isEqualTo("OK");
        assertThat(requests()).as("Aufzeichnung, kein Netz").isEqualTo(before);

        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral("mistral-test"));
        assertThat(ask(owner, "Hallo")).isEqualTo("OK");
        assertThat(requests()).isEqualTo(before + 1);

        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.replay());
        assertThat(ask(owner, "Gymprint connection test: reply with the single word OK.")).isEqualTo("OK");
        assertThat(requests()).isEqualTo(before + 1);
    }

    @Test
    void retriesAfterTooManyRequests() throws Exception {
        UUID owner = newOwner();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.VOICE, AiTestSupport.mistral("retry-model"));
        int before = requests();
        assertThat(ask(gateway.client(owner, AiTask.VOICE_COMMAND), "Satz fertig")).isEqualTo("nach Wiederholung");
        assertThat(requests()).isEqualTo(before + 2);
    }

    @Test
    void blockedProvidersAreNeverCalled() throws Exception {
        UUID owner = newOwner();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, new app.gymprint.ai.domain.AiModelConfig.Settings("unknown", "m", null, "local", 1_000, java.math.BigDecimal.ONE, 1, 1, 1, false));
        assertThatThrownBy(() -> gateway.client(owner, AiTask.CHAT))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.PROVIDER_BLOCKED));
    }

    /** Stapellauf ohne Person (#104): dieselben Sperren, nur für die eine Aufgabe, Tokens aus der Antwort. */
    @Test
    void theBatchWithoutAPersonHonoursTheSwitchesAndCountsTokens() throws Exception {
        int before = requests();
        assertThatThrownBy(() -> gateway.withoutPerson(AiTask.CHAT)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> gateway.withoutPerson(AiTask.LIBRARY_DESCRIPTION))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.NOT_CONFIGURED));

        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral("mistral-test"));
        tx.executeWithoutResult(status -> platform.findById(app.gymprint.ai.domain.AiPlatformSetting.ID).orElseThrow().changeCoachEnabled(false));
        assertThatThrownBy(() -> gateway.withoutPerson(AiTask.LIBRARY_DESCRIPTION))
            .isInstanceOfSatisfying(AiUnavailableException.class, e -> assertThat(e.reason()).isEqualTo(AiUnavailableException.Reason.GLOBALLY_DISABLED));
        assertThat(requests()).isEqualTo(before);

        tx.executeWithoutResult(status -> platform.findById(app.gymprint.ai.domain.AiPlatformSetting.ID).orElseThrow().changeCoachEnabled(true));
        app.gymprint.ai.batch.LibraryDescriptionBatch.Answer answer = new app.gymprint.ai.batch.GatewayDescriptionModel(gateway).call(
            "System",
            "Übung: \"Bankdrücken\""
        );
        assertThat(answer.text()).isEqualTo("OK");
        assertThat(answer.promptTokens()).isEqualTo(5);
        assertThat(answer.completionTokens()).isEqualTo(1);
        assertThat(requests()).isEqualTo(before + 1);
    }

    @Test
    void promptsAndAnswersAppearInNoLogAndNoObservation(CapturedOutput output) throws Exception {
        UUID owner = newOwner();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral("mistral-test"));
        List<String> observed = new ArrayList<>();
        ObservationHandler<Observation.Context> collector = new ObservationHandler<>() {
            @Override
            public boolean supportsContext(Observation.Context context) {
                return true;
            }

            @Override
            public void onStop(Observation.Context context) {
                context.getAllKeyValues().forEach(keyValue -> observed.add(keyValue.getKey() + "=" + keyValue.getValue()));
            }
        };
        observations.observationConfig().observationHandler(collector);
        logging.setLogLevel("org.springframework.ai", LogLevel.TRACE);
        logging.setLogLevel("app.gymprint", LogLevel.DEBUG);
        try {
            String secret = "Kniebeuge 142,5 kg Knieschmerz Erika";
            assertThat(ask(owner, secret)).isEqualTo("OK");
            assertThat(output.getAll()).doesNotContain(secret).doesNotContain("Knieschmerz").doesNotContain(AiTestSupport.KEY_VALUE);
            assertThat(observed).isNotEmpty();
            assertThat(String.join("\n", observed)).doesNotContain("Knieschmerz").doesNotContain("OK\"").doesNotContain(AiTestSupport.KEY_VALUE);
        } finally {
            logging.setLogLevel("org.springframework.ai", null);
            logging.setLogLevel("app.gymprint", null);
        }
    }

    private String ask(UUID owner, String text) {
        return ask(gateway.client(owner, AiTask.CHAT), text);
    }

    private static String ask(AiGateway.Client client, String text) {
        try (client) {
            return client.prompt().user(text).call().content();
        }
    }

    private static int requests() throws Exception {
        return PhotonStubTestcontainer.countRequests(COMPLETIONS);
    }

    /** Antwort im Format von Mistral; mit {@code model} nur für Anfragen mit diesem Modell. */
    private static String completion(int priority, String model, String content, String scenario, String state) {
        String body = "{\\\"id\\\":\\\"cmpl-1\\\",\\\"object\\\":\\\"chat.completion\\\",\\\"created\\\":1,\\\"model\\\":\\\"m\\\",\\\"choices\\\":[{\\\"index\\\":0,\\\"message\\\":{\\\"role\\\":\\\"assistant\\\",\\\"content\\\":\\\"%s\\\"},\\\"finish_reason\\\":\\\"stop\\\"}],\\\"usage\\\":{\\\"prompt_tokens\\\":5,\\\"completion_tokens\\\":1,\\\"total_tokens\\\":6}}".formatted(content);
        String match = model == null ? "" : ", \"bodyPatterns\": [{\"contains\": \"\\\"" + model + "\\\"\"}]";
        String scenarioPart = scenario == null ? "" : "\"scenarioName\": \"" + scenario + "\", \"requiredScenarioState\": \"" + state + "\", ";
        return """
            {"priority": %d, %s"request": {"method": "POST", "urlPath": "%s"%s},
             "response": {"status": 200, "headers": {"Content-Type": "application/json"}, "body": "%s"}}
            """.formatted(priority, scenarioPart, COMPLETIONS, match, body);
    }
}
