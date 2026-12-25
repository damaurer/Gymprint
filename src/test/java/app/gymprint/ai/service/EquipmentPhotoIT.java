package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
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
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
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
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #253 (Geräteerkennung per Foto, ADR 0109) gegen {@code ReplayChatModel}
 * ({@code ai/replay/0114-equipment-photo.json}, Zuordnung über die Abmessungen des gesendeten Bildes) und den falschen
 * Anbieter aus {@code WireMockTestcontainer}: nur gültige Typ-IDs, Abgleich mit Herstellermodellen, Bild ohne
 * Metadaten und verkleinert, nichts gespeichert, kein Aufruf ohne KI, eigene Ratenbegrenzung, keine Inhalte in Logs.
 */
@ExtendWith(OutputCaptureExtension.class)
public class EquipmentPhotoIT extends AbstractRepositoryIT {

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
    private JdbcTemplate jdbc;

    @Autowired
    private JsonMapper json;

    @Autowired
    private app.gymprint.web.ratelimit.RateLimitProperties rateLimits;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayForPhotos() {
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.EQUIPMENT_PHOTO, AiTestSupport.replay());
    }

    @Test
    void devicesComeBackWithSortedCandidatesAndValidTypeIdsOnly() throws Exception {
        JsonNode result = body(recognize(newUser(), jpeg(640, 480, false)));
        // Drei Geräte in der Antwort, das dritte nur mit erfundener ID fällt weg; die Beobachtung geht nie hinaus
        JsonNode devices = result.path("devices");
        assertThat(devices).hasSize(2);
        assertThat(result.toString()).doesNotContain("observation").doesNotContain("Seated machine");
        assertThat(devices.get(0).path("position").asString()).isEqualTo("vorne");
        assertThat(devices.get(0).path("explanation").asString()).startsWith("Beinpresse im 45°-Winkel");
        assertThat(devices.get(1).path("explanation").isNull()).isTrue();
        assertThat(devices.get(1).path("position").asString()).isEqualTo("hinten links");
        assertThat(devices.get(1).path("candidates").get(0).path("deviceTypeId").asString()).isEqualTo("eq-dumbbells");
        JsonNode candidates = devices.get(0).path("candidates");
        assertThat(candidates).hasSize(2);
        assertThat(candidates.get(0).path("deviceTypeId").asString()).isEqualTo("eq-leg-press-45");
        assertThat(candidates.get(0).path("confidence").asDouble()).isEqualTo(0.82);
        assertThat(candidates.get(0).path("features").get(0).asString()).isEqualTo("Schlitten im 45°-Winkel");
        assertThat(candidates.get(0).path("catalogModel").isNull()).isTrue();
        assertThat(candidates.get(0).path("typeModelId").asString()).isEqualTo(app.gymprint.gym.service.catalog.TypeModels.modelId("eq-leg-press-45").toString());
        assertThat(candidates.get(1).path("deviceTypeId").asString()).isEqualTo("eq-hack-squat");
    }

    @Test
    void unknownAndDuplicateIdsAreDroppedAndCatalogModelsMatched() throws Exception {
        UUID model = fotomarkeModel();
        // Große Datei: der Server verkleinert auf 1.568 px lange Kante (die Aufzeichnung passt nur auf 1568x1176)
        JsonNode candidates = body(recognize(newUser(), png(2048, 1536))).path("devices").get(0).path("candidates");
        assertThat(candidates).hasSize(2);
        // Sicherheit über 1 wird auf 1 begrenzt und steht damit vorn; die erfundene ID fehlt, die doppelte auch
        assertThat(candidates.get(0).path("deviceTypeId").asString()).isEqualTo("eq-seated-row");
        assertThat(candidates.get(0).path("confidence").asDouble()).isEqualTo(1.0);
        JsonNode lat = candidates.get(1);
        assertThat(lat.path("deviceTypeId").asString()).isEqualTo("eq-lat-pulldown");
        assertThat(lat.path("manufacturer").asString()).isEqualTo("Fotomarke");
        assertThat(lat.path("catalogModel").path("id").asString()).isEqualTo(model.toString());
        assertThat(lat.path("catalogModel").path("manufacturer").asString()).isEqualTo("Fotomarke");
        assertThat(candidates.toString()).doesNotContain("eq-unknown-machine");
    }

    @Test
    void unreadableAnswersGiveNoCandidates() throws Exception {
        recognize(newUser(), jpeg(300, 300, false)).andExpect(status().isOk()).andExpect(jsonPath("$.devices").isEmpty());
    }

    @Test
    void invalidPhotosAreRejectedBeforeAnythingIsSent() throws Exception {
        recognize(newUser(), "kein bild".getBytes(StandardCharsets.UTF_8))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.ai.photoInvalid"));
        recognize(newUser(), new byte[3 * 1024 * 1024 + 1]).andExpect(status().isBadRequest());
        mockMvc
            .perform(post("/api/ai/equipment-photo").with(newUser().login()).with(csrf()).contentType(MediaType.TEXT_PLAIN).content("x"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void theSentImageHasNoMetadataAndNothingIsStored() throws Exception {
        String model = "photo-strip-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.EQUIPMENT_PHOTO, AiTestSupport.mistral(model));
        TestUser user = newUser();
        byte[] withExif = jpeg(640, 480, true);
        assertThat(new String(withExif, StandardCharsets.ISO_8859_1)).contains(GPS_MARKER);

        // Der falsche Anbieter antwortet nicht passend: 503, aber die Anfrage kam an
        recognize(user, withExif).andExpect(status().isServiceUnavailable());

        List<String> sent = WireMockTestcontainer.requestBodies(COMPLETIONS).stream().filter(body -> body.contains("\"" + model + "\"")).toList();
        assertThat(sent).hasSize(1);
        assertThat(sent.getFirst()).doesNotContain(GPS_MARKER).doesNotContain("Test Person");
        Matcher image = Pattern.compile("data:image/jpeg;base64,([A-Za-z0-9+/=]+)").matcher(sent.getFirst());
        assertThat(image.find()).isTrue();
        byte[] bytes = Base64.getDecoder().decode(image.group(1));
        String raw = new String(bytes, StandardCharsets.ISO_8859_1);
        assertThat(raw).doesNotContain("Exif").doesNotContain(GPS_MARKER);
        BufferedImage decoded = ImageIO.read(new java.io.ByteArrayInputStream(bytes));
        assertThat(decoded.getWidth()).isEqualTo(640);
        // Die Typliste geht mit, Angaben zu Gym oder Ort nicht
        assertThat(sent.getFirst()).contains("eq-leg-press-45");

        // Kein Agentenlauf, keine Konversation: der Dienst schreibt nichts (Bild nur im Speicher der Anfrage)
        List<app.gymprint.ai.domain.AgentRun> ownRuns = tx.execute(status -> runs.findAllByOwnerIdOrderByQueuedAtAscIdAsc(user.ownerId()));
        assertThat(ownRuns).isEmpty();
    }

    @Test
    void nothingLeavesTheServerWithoutAi() throws Exception {
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.EQUIPMENT_PHOTO, AiTestSupport.mistral("photo-off-" + UUID.randomUUID()));
        TestUser user = newUser();
        tx.executeWithoutResult(status -> {
            UserSettings settings = new UserSettings(user.ownerId());
            settings.changeAiEnabled(false);
            userSettings.save(settings);
        });
        int before = WireMockTestcontainer.countRequests(COMPLETIONS);
        recognize(user, jpeg(640, 480, true)).andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.reason").value("user_disabled"));
        // Auch ein ungültiges Bild prüft der Server erst, wenn die KI erlaubt ist
        recognize(user, "kein bild".getBytes(StandardCharsets.UTF_8)).andExpect(status().isServiceUnavailable());

        // Trainer für alle aus
        tx.executeWithoutResult(status -> platform.findById(app.gymprint.ai.domain.AiPlatformSetting.ID).ifPresentOrElse(setting -> {
            setting.changeCoachEnabled(false);
            platform.save(setting);
        }, () -> {
            throw new IllegalStateException("Plattform-Einstellung fehlt");
        }));
        recognize(newUser(), jpeg(640, 480, false)).andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.reason").value("globally_disabled"));
        assertThat(WireMockTestcontainer.countRequests(COMPLETIONS)).isEqualTo(before);

        // Ohne eigene Konfiguration hilft die des Chats nicht
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.replay());
        recognize(newUser(), jpeg(640, 480, false)).andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.reason").value("not_configured"));
    }

    @Test
    void ownRateLimitPerPersonAndNoContentInLogs(CapturedOutput output) throws Exception {
        TestUser user = newUser();
        byte[] photo = jpeg(640, 480, true);
        long capacity = rateLimits.rateLimits().get("equipment-photo").capacity();
        assertThat(capacity).isEqualTo(100);
        for (int i = 0; i < capacity; i++) {
            recognize(user, photo).andExpect(status().isOk());
        }
        recognize(user, photo).andExpect(status().isTooManyRequests());
        recognize(newUser(), photo).andExpect(status().isOk());
        assertThat(output.getAll()).doesNotContain(GPS_MARKER).doesNotContain("Schlitten im 45").doesNotContain("base64");
    }

    // --- Studio erfassen (ADR 0125) ---

    @Test
    void surveyListsEachDeviceOnceWithItsPhotosCountAndReadWeights() throws Exception {
        // Erstes Foto 800x600 (die Aufzeichnung passt über die Abmessungen des ersten gesendeten Bildes)
        JsonNode devices = body(survey(newUser(), jpeg(800, 600, true), png(640, 480))).path("devices");

        // Das dritte Gerät behält nur den gültigen Kandidaten, die Fotonummer 7 gibt es nicht
        assertThat(devices).hasSize(3);
        JsonNode lat = devices.get(0);
        assertThat(lat.path("candidates").get(0).path("deviceTypeId").asString()).isEqualTo("eq-lat-pulldown");
        assertThat(lat.path("photos").valueStream().map(JsonNode::asInt).toList()).containsExactly(2, 1);
        assertThat(lat.path("explanation").isNull()).isTrue();
        // Pfund in kg umgerechnet
        assertThat(lat.path("weights").path("min").asDouble()).isEqualTo(4.54);
        assertThat(lat.path("weights").path("max").asDouble()).isEqualTo(90.72);
        assertThat(lat.path("weights").path("step").asDouble()).isEqualTo(4.54);
        assertThat(devices.get(1).path("weights").path("max").asDouble()).isEqualTo(40.0);
        JsonNode treadmills = devices.get(2);
        assertThat(treadmills.path("count").asInt()).isEqualTo(3);
        assertThat(treadmills.path("photos").valueStream().map(JsonNode::asInt).toList()).containsExactly(2);
        assertThat(treadmills.path("weights").isNull()).isTrue();
        assertThat(treadmills.path("candidates")).hasSize(1);
        assertThat(devices.toString()).doesNotContain("observation").doesNotContain("eq-invented");
    }

    @Test
    void surveySendsAllPhotosInOneCallWithoutMetadata() throws Exception {
        String model = "photo-survey-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.EQUIPMENT_PHOTO, AiTestSupport.mistral(model));

        survey(newUser(), jpeg(640, 480, true), jpeg(320, 240, true), png(2048, 1536)).andExpect(status().isServiceUnavailable());

        List<String> sent = WireMockTestcontainer.requestBodies(COMPLETIONS).stream().filter(body -> body.contains("\"" + model + "\"")).toList();
        assertThat(sent).hasSize(1);
        assertThat(sent.getFirst()).contains("Here are 3 photos of one gym").doesNotContain(GPS_MARKER).doesNotContain("Test Person");
        Matcher image = Pattern.compile("data:image/jpeg;base64,([A-Za-z0-9+/=]+)").matcher(sent.getFirst());
        List<Integer> widths = new java.util.ArrayList<>();
        while (image.find()) {
            byte[] bytes = Base64.getDecoder().decode(image.group(1));
            assertThat(new String(bytes, StandardCharsets.ISO_8859_1)).doesNotContain("Exif").doesNotContain(GPS_MARKER);
            widths.add(ImageIO.read(new java.io.ByteArrayInputStream(bytes)).getWidth());
        }
        // In der Reihenfolge der Teile, das große Foto auf 1.568 px verkleinert
        assertThat(widths).containsExactly(640, 320, 1568);
    }

    @Test
    void surveyRejectsMissingTooManyAndInvalidPhotosBeforeAnythingIsSent() throws Exception {
        String model = "photo-survey-invalid-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.EQUIPMENT_PHOTO, AiTestSupport.mistral(model));
        byte[] photo = jpeg(64, 48, false);

        survey(newUser()).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.ai.photoInvalid"));
        byte[][] many = new byte[EquipmentPhotoService.MAX_SURVEY_PHOTOS + 1][];
        java.util.Arrays.fill(many, photo);
        survey(newUser(), many).andExpect(status().isBadRequest());
        survey(newUser(), photo, "kein bild".getBytes(StandardCharsets.UTF_8)).andExpect(status().isBadRequest());
        mockMvc
            .perform(
                multipart("/api/ai/equipment-photos")
                    .file(new MockMultipartFile("photo", "foto-1.txt", MediaType.TEXT_PLAIN_VALUE, photo))
                    .with(newUser().login())
                    .with(csrf())
            )
            .andExpect(status().isBadRequest());
        assertThat(WireMockTestcontainer.requestBodies(COMPLETIONS).stream().filter(body -> body.contains("\"" + model + "\""))).isEmpty();
    }

    @Test
    void surveyHasItsOwnRateLimit() throws Exception {
        TestUser user = newUser();
        long capacity = rateLimits.rateLimits().get("equipment-survey").capacity();
        assertThat(capacity).isEqualTo(10);
        byte[] first = jpeg(800, 600, false);
        byte[] second = jpeg(640, 480, false);
        for (int i = 0; i < capacity; i++) {
            survey(user, first, second).andExpect(status().isOk());
        }
        survey(user, first, second).andExpect(status().isTooManyRequests());
        // Die Einzelerkennung zählt getrennt
        recognize(user, jpeg(640, 480, false)).andExpect(status().isOk());
    }

    // --- Hilfen ---

    private ResultActions survey(TestUser user, byte[]... photos) throws Exception {
        var request = multipart("/api/ai/equipment-photos");
        for (int i = 0; i < photos.length; i++) {
            boolean png = photos[i].length > 4 && photos[i][1] == 'P' && photos[i][2] == 'N' && photos[i][3] == 'G';
            request.file(new MockMultipartFile("photo", "foto-" + (i + 1) + (png ? ".png" : ".jpg"), png ? MediaType.IMAGE_PNG_VALUE : MediaType.IMAGE_JPEG_VALUE, photos[i]));
        }
        return mockMvc.perform(request.with(user.login()).with(csrf()));
    }

    private ResultActions recognize(TestUser user, byte[] photo) throws Exception {
        return mockMvc.perform(post("/api/ai/equipment-photo").with(user.login()).with(csrf()).contentType(MediaType.IMAGE_JPEG).content(photo));
    }

    private JsonNode body(ResultActions result) throws Exception {
        return json.readTree(result.andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    /** Hersteller „Fotomarke“ mit Modell „LP 200“ (Latzug), einmal je Datenbank. */
    private UUID fotomarkeModel() throws Exception {
        UUID maker = jdbc.query("select id from manufacturer where search_name = 'fotomarke'", (rs, i) -> rs.getObject(1, UUID.class)).stream().findFirst().orElseGet(() -> {
            UUID id = UUID.randomUUID();
            jdbc.update(
                "insert into manufacturer (id, version, created_at, updated_at, name, search_name, country, source, aliases, active) values (?, 0, now(), now(), 'Fotomarke', 'fotomarke', 'DE', 'admin', '[]', true)",
                id
            );
            return id;
        });
        List<UUID> existing = jdbc.query("select id from equipment_model where manufacturer_id = ? and name = 'LP 200'", (rs, i) -> rs.getObject(1, UUID.class), maker);
        if (!existing.isEmpty()) {
            return existing.getFirst();
        }
        // Als Datensatz eines Mitglieds anlegen, dann wie ein Herstellermodell dem Hersteller und Typ zuordnen
        String created = mockMvc
            .perform(
                post("/api/equipment-models")
                    .with(newUser().login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\":\"LP 200\",\"typeId\":\"eq-cable\",\"exerciseIds\":[]}")
            )
            .andExpect(status().isCreated())
            .andReturn()
            .getResponse()
            .getContentAsString();
        UUID id = UUID.fromString(json.readTree(created).path("model").path("id").asString());
        jdbc.update("update equipment_model set manufacturer_id = ?, device_type_id = 'eq-lat-pulldown', origin = 'manufacturer' where id = ?", maker, id);
        return id;
    }

    /** JPEG mit Inhalt; {@code exif}: mit APP1-Segment (Exif) samt GPS-Markierung wie aus einer Handykamera. */
    public static byte[] jpeg(int width, int height, boolean exif) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ImageIO.write(picture(width, height), "jpeg", out);
        byte[] plain = out.toByteArray();
        if (!exif) {
            return plain;
        }
        byte[] payload = ("Exif\0\0" + GPS_MARKER).getBytes(StandardCharsets.ISO_8859_1);
        int length = payload.length + 2;
        ByteArrayOutputStream with = new ByteArrayOutputStream();
        with.write(plain, 0, 2);
        with.write(new byte[] { (byte) 0xFF, (byte) 0xE1, (byte) (length >> 8), (byte) length });
        with.write(payload);
        with.write(plain, 2, plain.length - 2);
        return with.toByteArray();
    }

    static byte[] png(int width, int height) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ImageIO.write(picture(width, height), "png", out);
        return out.toByteArray();
    }

    private static BufferedImage picture(int width, int height) {
        BufferedImage image = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
        Graphics2D graphics = image.createGraphics();
        graphics.setColor(Color.DARK_GRAY);
        graphics.fillRect(0, 0, width, height);
        graphics.setColor(Color.ORANGE);
        graphics.fillRect(width / 4, height / 4, width / 2, height / 3);
        graphics.dispose();
        return image;
    }
}
