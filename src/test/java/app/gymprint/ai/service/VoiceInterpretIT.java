package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.config.PhotonStubTestcontainer;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Befehlsauswertung durch das Sprachmodell (#113) gegen {@code ReplayChatModel} ({@code ai/replay/0113-voice.json}):
 * Befehlskatalog in Deutsch und Englisch mit freien Formulierungen, niedrige Sicherheit, kaputte Antworten, kein
 * Aufruf bei ausgeschaltetem Trainer, eigene Ratenbegrenzung, kein Agentenlauf und kein Kontingent, keine Inhalte in
 * Logs. Die Testperson heißt „Test Person“; diese Wörter kommen in keinem Befehl vor.
 */
@ExtendWith(OutputCaptureExtension.class)
class VoiceInterpretIT extends AbstractRepositoryIT {

    private static final String COMPLETIONS = "/v1/chat/completions";

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private AgentRunRepository runs;

    @Autowired
    private UserSettingsRepository userSettings;

    @Autowired
    private JsonMapper json;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayForVoice() {
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.VOICE, AiTestSupport.replay());
    }

    static Stream<Arguments> catalog() {
        return Stream.of(
            Arguments.of("das waren nur sieben, nicht acht", "correct"),
            Arguments.of("that was only seven not eight", "correct"),
            Arguments.of("schreib achtzig kilo und acht stück auf", "complete"),
            Arguments.of("log eighty kilos for eight please", "complete"),
            Arguments.of("gleich wie geplant fertig", "complete"),
            Arguments.of("mach mal zweieinhalb kilo drauf", "delta"),
            Arguments.of("put two and a half more on", "delta"),
            Arguments.of("gib mir noch eine halbe minute pause", "extendRest"),
            Arguments.of("give me another thirty seconds", "extendRest"),
            Arguments.of("die bank ist besetzt, ich mach was anderes", "skip"),
            Arguments.of("the machine is broken skip it", "skip"),
            Arguments.of("wie viele sätze hab ich noch vor mir", "ask"),
            Arguments.of("what did i do last time on this", "ask"),
            Arguments.of("weiter zur nächsten übung bitte", "next"),
            Arguments.of("nimm das letzte wieder raus", "undo"),
            Arguments.of("stell den sitz auf stufe fünf", "equipment"),
            Arguments.of("links waren es zwölf", "side"),
            Arguments.of("ich bin fertig für heute", "end"),
            Arguments.of("wie tief soll ich bei der kniebeuge gehen", "coach"),
            Arguments.of("how should i breathe during the press", "coach"),
            Arguments.of("hast du gestern das spiel gesehen", "none")
        );
    }

    @ParameterizedTest
    @MethodSource("catalog")
    void freePhrasingsBecomeOneIntent(String text, String intent) throws Exception {
        interpret(newUser(), request(text)).andExpect(status().isOk()).andExpect(jsonPath("$.intent").value(intent));
    }

    @Test
    void valuesAndDetailsComeBackInTheClientShape() throws Exception {
        TestUser user = newUser();
        JsonNode correct = body(interpret(user, request("das waren nur sieben, nicht acht")));
        assertThat(correct.path("values").get(0).path("value").asDouble()).isEqualTo(7);
        assertThat(correct.path("values").get(0).path("kind").asString()).isEqualTo("reps");
        assertThat(correct.path("confidence").asDouble()).isGreaterThan(0.6);

        JsonNode complete = body(interpret(newUser(), request("schreib achtzig kilo und acht stück auf")));
        assertThat(complete.path("values")).hasSize(2);
        assertThat(complete.path("values").get(0).path("unit").asString()).isEqualTo("kg");

        JsonNode rest = body(interpret(newUser(), request("gib mir noch eine halbe minute pause")));
        assertThat(rest.path("seconds").asInt()).isEqualTo(30);

        JsonNode skip = body(interpret(newUser(), request("die bank ist besetzt, ich mach was anderes")));
        assertThat(skip.path("reason").asString()).isEqualTo("equipment_busy");

        JsonNode equipment = body(interpret(newUser(), request("stell den sitz auf stufe fünf")));
        assertThat(equipment.path("name").asString()).isEqualTo("Sitz");
        assertThat(equipment.path("setting").asString()).isEqualTo("5");

        JsonNode side = body(interpret(newUser(), request("links waren es zwölf")));
        assertThat(side.path("side").asString()).isEqualTo("left");

        JsonNode planned = body(interpret(newUser(), request("gleich wie geplant fertig")));
        assertThat(planned.path("planned").asBoolean()).isTrue();
    }

    @Test
    void lowConfidenceIsPassedOnSoTheClientAsks() throws Exception {
        JsonNode unsure = body(interpret(newUser(), request("achtzig oder achtzehn kilo")));
        assertThat(unsure.path("intent").asString()).isEqualTo("set");
        assertThat(unsure.path("confidence").asDouble()).isLessThan(0.6);
    }

    @Test
    void unreadableOrUnknownAnswersBecomeNone() throws Exception {
        interpret(newUser(), request("bitte kaputte antwort")).andExpect(status().isOk()).andExpect(jsonPath("$.intent").value("none")).andExpect(jsonPath("$.confidence").value(0.0));
        interpret(newUser(), request("bitte unbekannte absicht")).andExpect(status().isOk()).andExpect(jsonPath("$.intent").value("none"));
    }

    @Test
    void contextIsAcceptedAndNoRunOrQuotaIsUsed() throws Exception {
        TestUser user = newUser();
        Map<String, Object> request = request("das waren nur sieben, nicht acht");
        request.put("trackingType", "reps_weight");
        request.put("setNumber", 3);
        request.put("setCount", 4);
        request.put("target", Map.of("weightKg", 80, "reps", 8));
        request.put("shown", Map.of("weightKg", 80, "reps", 8));
        request.put("last", Map.of("weightKg", 80, "reps", 8, "unknownField", 3));
        request.put("unit", "kg");
        // So viele Geräteeinstellungen, wie eine Übung haben darf (SETTING_LIMITS.entries = 20)
        request.put("equipmentNames", Stream.concat(Stream.of("Sitz"), java.util.stream.IntStream.rangeClosed(2, 20).mapToObj(i -> "Einstellung " + i)).toList());
        request.put("resting", true);
        request.put("restSeconds", 45);
        request.put("exerciseId", java.util.UUID.randomUUID().toString());
        interpret(user, request).andExpect(status().isOk()).andExpect(jsonPath("$.intent").value("correct"));
        List<app.gymprint.ai.domain.AgentRun> ownRuns = tx.execute(status -> runs.findAllByOwnerIdOrderByQueuedAtAscIdAsc(user.ownerId()));
        assertThat(ownRuns).isEmpty();
    }

    @Test
    void invalidRequestsAreRejected() throws Exception {
        Map<String, Object> request = request("x".repeat(301));
        interpret(newUser(), request).andExpect(status().isBadRequest());
        Map<String, Object> language = request("weiter");
        language.put("language", "fr");
        interpret(newUser(), language).andExpect(status().isBadRequest());
    }

    @Test
    void nothingLeavesTheServerWhenTheCoachIsOff() throws Exception {
        // Echter Anbieter (falscher Mistral): jeder Aufruf würde gezählt
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.VOICE, AiTestSupport.mistral("mistral-small-latest"));
        TestUser user = newUser();
        tx.executeWithoutResult(status -> {
            UserSettings settings = new UserSettings(user.ownerId());
            settings.changeAiEnabled(false);
            userSettings.save(settings);
        });
        int before = PhotonStubTestcontainer.countRequests(COMPLETIONS);
        interpret(user, request("das waren nur sieben, nicht acht")).andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.reason").value("user_disabled"));
        assertThat(PhotonStubTestcontainer.countRequests(COMPLETIONS)).isEqualTo(before);

        // Ohne Konfiguration für Sprachbefehle: auch der Chat-Zweck hilft nicht
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.replay());
        interpret(newUser(), request("weiter zur nächsten übung bitte")).andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.reason").value("not_configured"));
    }

    @Test
    void ownRateLimitPerPerson(CapturedOutput output) throws Exception {
        TestUser user = newUser();
        for (int i = 0; i < 3; i++) {
            interpret(user, request("weiter zur nächsten übung bitte")).andExpect(status().isOk());
        }
        interpret(user, request("weiter zur nächsten übung bitte")).andExpect(status().isTooManyRequests());
        // Eine andere Person ist nicht betroffen
        interpret(newUser(), request("weiter zur nächsten übung bitte")).andExpect(status().isOk());
        assertThat(output.getAll()).doesNotContain("nächsten übung").doesNotContain("Said:");
    }

    private Map<String, Object> request(String text) {
        Map<String, Object> request = new LinkedHashMap<>();
        request.put("text", text);
        request.put("language", "de");
        return request;
    }

    private ResultActions interpret(TestUser user, Map<String, Object> request) throws Exception {
        return mockMvc.perform(post("/api/voice/interpret").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(request)));
    }

    private JsonNode body(ResultActions result) throws Exception {
        return json.readTree(result.andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}
