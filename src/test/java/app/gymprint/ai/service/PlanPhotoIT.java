package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.config.WireMockTestcontainer;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.awt.image.BufferedImage;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.imageio.ImageIO;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Trainingsplan vom Foto (ADR 0122) gegen {@code ReplayChatModel} ({@code ai/replay/0116-plan-photo.json}, Zuordnung
 * über die Abmessungen des gesendeten Bildes) und den falschen Anbieter aus {@code WireMockTestcontainer}: Pläne und
 * Sätze geprüft, Übungen über die Namen zugeordnet, Pfund in kg, Bild ohne Metadaten, nichts gespeichert, kein Aufruf
 * ohne KI, eigene Ratenbegrenzung, keine Inhalte in Logs.
 */
@ExtendWith(OutputCaptureExtension.class)
public class PlanPhotoIT extends AbstractRepositoryIT {

    private static final String COMPLETIONS = "/v1/chat/completions";
    private static final String GPS_MARKER = "GPS-48.1371-11.5754-Seriennummer";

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

    @Autowired
    private app.gymprint.web.ratelimit.RateLimitProperties rateLimits;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayForPhotos() {
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.replay());
    }

    @Test
    void plansComeBackWithMatchedExercisesAndCheckedValues() throws Exception {
        JsonNode plans = body(read(newUser(), EquipmentPhotoIT.jpeg(640, 480, false))).path("plans");
        // Der leere Plan fällt weg, die Arbeitsnotiz geht nie hinaus
        assertThat(plans).hasSize(2);
        assertThat(plans.toString()).doesNotContain("observation").doesNotContain("Printed table");

        JsonNode dayA = plans.get(0);
        assertThat(dayA.path("name").asString()).isEqualTo("Tag A");
        JsonNode bench = dayA.path("exercises").get(0);
        assertThat(bench.path("text").asString()).isEqualTo("Bankdrücken LH");
        assertThat(bench.path("match").asString()).isEqualTo("same");
        assertThat(bench.path("exercise").path("nameEn").asString()).isEqualTo("Bench Press");
        assertThat(bench.path("restSeconds").asInt()).isEqualTo(120);
        assertThat(bench.path("sets")).hasSize(3);
        assertThat(bench.path("sets").get(0).path("reps").asInt()).isEqualTo(10);
        assertThat(bench.path("sets").get(1).path("weightKg").asDouble()).isEqualTo(62.5);

        JsonNode plank = dayA.path("exercises").get(1);
        assertThat(plank.path("match").asString()).isEqualTo("same");
        assertThat(plank.path("exercise").path("nameDe").asString()).isEqualTo("Unterarmstütz");
        assertThat(plank.path("sets").get(0).path("durationSeconds").asInt()).isEqualTo(45);
        assertThat(plank.path("sets").get(0).path("reps").isNull()).isTrue();

        JsonNode unknown = dayA.path("exercises").get(2);
        assertThat(unknown.path("match").asString()).isEqualTo("none");
        assertThat(unknown.path("exercise").isNull()).isTrue();
        assertThat(unknown.path("sets")).isEmpty();

        // Tag B: Übung ohne jeden Namen fällt weg, Werte außerhalb der Grenzen werden leer
        JsonNode dayB = plans.get(1);
        assertThat(dayB.path("exercises")).hasSize(1);
        JsonNode goblet = dayB.path("exercises").get(0);
        assertThat(goblet.path("match").asString()).isEqualTo("similar");
        assertThat(goblet.path("exercise").path("nameDe").asString()).isEqualTo("Goblet-Kniebeuge");
        assertThat(goblet.path("restSeconds").isNull()).isTrue();
        assertThat(goblet.path("sets").get(0).path("reps").asInt()).isEqualTo(12);
        assertThat(goblet.path("sets").get(0).path("weightKg").isNull()).isTrue();
        assertThat(goblet.path("sets").get(1).path("reps").isNull()).isTrue();
        assertThat(goblet.path("sets").get(1).path("weightKg").asDouble()).isEqualTo(20.0);
    }

    @Test
    void ownExercisesAreMatchedByName() throws Exception {
        TestUser user = newUser();
        java.util.Map<String, Object> fields = new java.util.LinkedHashMap<>();
        fields.put("nameDe", "Zzyzx-Wackelübung");
        fields.put("nameEn", "Zzyzx wobble");
        fields.put("category", "core");
        fields.put("movementPattern", "core_flexion");
        fields.put("equipment", "bodyweight");
        fields.put("muscleGroups", List.of("core"));
        fields.put("defaultTrackingType", "reps_bodyweight");
        fields.put("trackingTypes", List.of("reps_bodyweight"));
        fields.put("unilateral", false);
        java.util.Map<String, Object> op = new java.util.LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", app.gymprint.exercise.service.ExerciseSyncHandler.ENTITY);
        op.put("id", UUID.randomUUID());
        op.put("op", "CREATE");
        op.put("patch", fields);
        op.put("clientTs", java.time.Instant.now().minusSeconds(60));
        String pushed = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(java.util.Map.of("operations", List.of(op)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(json.readTree(pushed).get("results").get(0).get("status").asString()).as(pushed).isEqualTo("APPLIED");
        JsonNode own = body(read(user, EquipmentPhotoIT.jpeg(640, 480, false))).path("plans").get(0).path("exercises").get(2);
        assertThat(own.path("match").asString()).isEqualTo("same");
        assertThat(own.path("exercise").path("nameDe").asString()).isEqualTo("Zzyzx-Wackelübung");
        // Für alle anderen bleibt die eigene Übung unsichtbar
        JsonNode other = body(read(newUser(), EquipmentPhotoIT.jpeg(640, 480, false))).path("plans").get(0).path("exercises").get(2);
        assertThat(other.path("match").asString()).isEqualTo("none");
    }

    @Test
    void poundsBecomeKilogramsAndLargePhotosKeepReadableText() throws Exception {
        // Große Datei: der Server verkleinert auf 1.568 px lange Kante (die Aufzeichnung passt nur auf 1568x1176)
        JsonNode plan = body(read(newUser(), EquipmentPhotoIT.png(2000, 1500))).path("plans").get(0);
        assertThat(plan.path("name").isNull()).isTrue();
        JsonNode bench = plan.path("exercises").get(0);
        assertThat(bench.path("match").asString()).isEqualTo("same");
        assertThat(bench.path("sets").get(0).path("weightKg").asDouble()).isEqualTo(61.2);
    }

    @Test
    void unreadableAnswersGiveNoPlansAndInvalidPhotosAreRejected() throws Exception {
        read(newUser(), EquipmentPhotoIT.jpeg(300, 300, false)).andExpect(status().isOk()).andExpect(jsonPath("$.plans").isEmpty());
        read(newUser(), "kein bild".getBytes(StandardCharsets.UTF_8)).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.ai.photoInvalid"));
        read(newUser(), new byte[3 * 1024 * 1024 + 1]).andExpect(status().isBadRequest());
        mockMvc
            .perform(post("/api/ai/plan-photo").with(newUser().login()).with(csrf()).contentType(MediaType.TEXT_PLAIN).content("x"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void theSentImageHasNoMetadataAndNothingIsStored() throws Exception {
        String model = "plan-photo-strip-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral(model));
        TestUser user = newUser();
        byte[] withExif = EquipmentPhotoIT.jpeg(640, 480, true);
        assertThat(new String(withExif, StandardCharsets.ISO_8859_1)).contains(GPS_MARKER);

        // Der falsche Anbieter antwortet nicht passend: 503, aber die Anfrage kam an
        read(user, withExif).andExpect(status().isServiceUnavailable());

        List<String> sent = WireMockTestcontainer.requestBodies(COMPLETIONS).stream().filter(body -> body.contains("\"" + model + "\"")).toList();
        assertThat(sent).hasSize(1);
        assertThat(sent.getFirst()).doesNotContain(GPS_MARKER).doesNotContain("Test Person").contains("Read the workout plan");
        Matcher image = Pattern.compile("data:image/jpeg;base64,([A-Za-z0-9+/=]+)").matcher(sent.getFirst());
        assertThat(image.find()).isTrue();
        byte[] bytes = Base64.getDecoder().decode(image.group(1));
        assertThat(new String(bytes, StandardCharsets.ISO_8859_1)).doesNotContain("Exif").doesNotContain(GPS_MARKER);
        BufferedImage decoded = ImageIO.read(new java.io.ByteArrayInputStream(bytes));
        assertThat(decoded.getWidth()).isEqualTo(640);

        // Kein Agentenlauf, keine Konversation, kein Plan: der Dienst schreibt nichts
        List<app.gymprint.ai.domain.AgentRun> ownRuns = tx.execute(status -> runs.findAllByOwnerIdOrderByQueuedAtAscIdAsc(user.ownerId()));
        assertThat(ownRuns).isEmpty();
    }

    @Test
    void nothingLeavesTheServerWithoutAi() throws Exception {
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral("plan-photo-off-" + UUID.randomUUID()));
        TestUser user = newUser();
        tx.executeWithoutResult(status -> {
            UserSettings settings = new UserSettings(user.ownerId());
            settings.changeAiEnabled(false);
            userSettings.save(settings);
        });
        int before = WireMockTestcontainer.countRequests(COMPLETIONS);
        read(user, EquipmentPhotoIT.jpeg(640, 480, true)).andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.reason").value("user_disabled"));
        // Auch ein ungültiges Bild prüft der Server erst, wenn die KI erlaubt ist
        read(user, "kein bild".getBytes(StandardCharsets.UTF_8)).andExpect(status().isServiceUnavailable());
        assertThat(WireMockTestcontainer.countRequests(COMPLETIONS)).isEqualTo(before);

        // Ohne Konfiguration des Chats hilft die der Geräteerkennung nicht
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.EQUIPMENT_PHOTO, AiTestSupport.replay());
        read(newUser(), EquipmentPhotoIT.jpeg(640, 480, false)).andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.reason").value("not_configured"));
    }

    @Test
    void ownRateLimitPerPersonAndNoContentInLogs(CapturedOutput output) throws Exception {
        TestUser user = newUser();
        byte[] photo = EquipmentPhotoIT.jpeg(640, 480, true);
        long capacity = rateLimits.rateLimits().get("plan-photo").capacity();
        assertThat(capacity).isEqualTo(20);
        for (int i = 0; i < capacity; i++) {
            read(user, photo).andExpect(status().isOk());
        }
        read(user, photo).andExpect(status().isTooManyRequests());
        read(newUser(), photo).andExpect(status().isOk());
        assertThat(output.getAll()).doesNotContain(GPS_MARKER).doesNotContain("Bankdrücken LH").doesNotContain("Zzyzx").doesNotContain("base64");
    }

    private ResultActions read(TestUser user, byte[] photo) throws Exception {
        return mockMvc.perform(post("/api/ai/plan-photo").with(user.login()).with(csrf()).contentType(MediaType.IMAGE_JPEG).content(photo));
    }

    private JsonNode body(ResultActions result) throws Exception {
        return json.readTree(result.andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}
