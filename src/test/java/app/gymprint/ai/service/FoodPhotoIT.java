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
 * Essen per Foto (ADR 0128) gegen {@code ReplayChatModel} ({@code ai/replay/0128-food-photo.json}, Zuordnung über die
 * Abmessungen des gesendeten Bildes) und falsche Quellen für Referenzwerte aus {@code WireMockTestcontainer}: Treffer
 * vor Schätzung, Nährwerttabelle vor allem, Ausfall einer Quelle, Zwischenspeicher, nur der Suchbegriff geht hinaus,
 * Bild ohne Metadaten, kein Aufruf ohne KI, eigene Ratenbegrenzung, keine Inhalte in Logs.
 */
@ExtendWith(OutputCaptureExtension.class)
public class FoodPhotoIT extends AbstractRepositoryIT {

    private static final String COMPLETIONS = "/v1/chat/completions";
    private static final String USDA = "/usda/fdc/v1/foods/search";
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
    void referenceValuesFromTheInternetComeBeforeTheEstimate() throws Exception {
        String usda = WireMockTestcontainer.addMapping(
            """
            {"request": {"method": "POST", "urlPath": "/usda/fdc/v1/foods/search", "headers": {"X-Api-Key": {"equalTo": "test-key"}}, "bodyPatterns": [{"contains": "rice, white, cooked"}]},
             "response": {"status": 200, "jsonBody": {"foods": [
               {"fdcId": 11, "description": "Rice, white, raw", "foodNutrients": [{"nutrientId": 1008, "value": 365}]},
               {"fdcId": 12, "description": "Rice, white, cooked", "foodNutrients": [{"nutrientId": 1008, "value": 129}, {"nutrientId": 1003, "value": 2.67}, {"nutrientId": 1005, "value": 27.9}, {"nutrientId": 1079, "value": 0.4}, {"nutrientId": 1004, "value": 0.28}]}]}}}"""
        );
        try {
            JsonNode foods = body(read(newUser(), EquipmentPhotoIT.jpeg(640, 480, false))).path("foods");
            // Ohne Namen und ohne mögliche Werte fällt ein Lebensmittel weg, die Arbeitsnotiz geht nie hinaus
            assertThat(foods).hasSize(2);
            assertThat(foods.toString()).doesNotContain("observation").doesNotContain("fork for scale");

            JsonNode rice = foods.get(0);
            assertThat(rice.path("name").asString()).isEqualTo("Reis");
            assertThat(rice.path("grams").asInt()).isEqualTo(180);
            assertThat(rice.path("per100")).hasSize(2);
            JsonNode reference = rice.path("per100").get(0);
            assertThat(reference.path("source").asString()).isEqualTo("usda");
            assertThat(reference.path("name").asString()).isEqualTo("Rice, white, cooked");
            assertThat(reference.path("url").asString()).isEqualTo("https://fdc.nal.usda.gov/food-details/12/nutrients");
            assertThat(reference.path("kcal").asInt()).isEqualTo(129);
            assertThat(reference.path("carbsG").asDouble()).isEqualTo(27.5);
            assertThat(rice.path("per100").get(1).path("source").asString()).isEqualTo("estimate");

            // Unbekannt bei der Quelle (WireMock antwortet 404): es bleibt die Schätzung; unmögliche Menge wird 100 g
            JsonNode sauce = foods.get(1);
            assertThat(sauce.path("grams").asInt()).isEqualTo(100);
            assertThat(sauce.path("per100")).hasSize(1);
            assertThat(sauce.path("per100").get(0).path("source").asString()).isEqualTo("estimate");

            // Derselbe Begriff fragt die Quelle nicht noch einmal
            long before = riceSearches();
            assertThat(body(read(newUser(), EquipmentPhotoIT.jpeg(640, 480, false))).path("foods").get(0).path("per100")).hasSize(2);
            assertThat(riceSearches()).isEqualTo(before);
            // Hinaus geht nur der Suchbegriff
            assertThat(WireMockTestcontainer.requestBodies(USDA)).isNotEmpty().allSatisfy(sent -> assertThat(json.readTree(sent).propertyNames()).containsExactlyInAnyOrder("query", "dataType", "pageSize"));
        } finally {
            WireMockTestcontainer.removeMapping(usda);
        }
    }

    @Test
    void packagedProductsUseTheLabelThenOpenFoodFacts() throws Exception {
        String off = WireMockTestcontainer.addMapping(
            """
            {"request": {"method": "GET", "urlPath": "/off/cgi/search.pl", "queryParameters": {"search_terms": {"equalTo": "Musterhof Skyr Natur"}}, "headers": {"User-Agent": {"matches": "Gymprint.*"}}},
             "response": {"status": 200, "jsonBody": {"products": [{"code": "4001234567890", "product_name": "Skyr Natur", "brands": "Musterhof", "nutriments": {"energy-kcal_100g": 63, "proteins_100g": 11, "carbohydrates_100g": 4, "fat_100g": 0.2}}]}}}"""
        );
        try {
            // Große Datei: der Server verkleinert auf 1.568 px lange Kante (die Aufzeichnung passt nur auf 1568x1176)
            JsonNode skyr = body(read(newUser(), EquipmentPhotoIT.png(2000, 1500))).path("foods").get(0);
            assertThat(skyr.path("per100").get(0).path("source").asString()).isEqualTo("label");
            assertThat(skyr.path("per100").get(0).path("kcal").asInt()).isEqualTo(62);
            assertThat(skyr.path("per100").get(1).path("source").asString()).isEqualTo("open_food_facts");
            assertThat(skyr.path("per100").get(1).path("name").asString()).isEqualTo("Musterhof Skyr Natur");
            assertThat(skyr.path("per100").get(2).path("source").asString()).isEqualTo("estimate");
        } finally {
            WireMockTestcontainer.removeMapping(off);
        }
    }

    @Test
    void unreadableAnswersGiveNoFoodAndInvalidPhotosAreRejected() throws Exception {
        read(newUser(), EquipmentPhotoIT.jpeg(300, 300, false)).andExpect(status().isOk()).andExpect(jsonPath("$.foods").isEmpty());
        read(newUser(), "kein bild".getBytes(StandardCharsets.UTF_8)).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.ai.photoInvalid"));
        read(newUser(), new byte[3 * 1024 * 1024 + 1]).andExpect(status().isBadRequest());
    }

    /** Suchen nach Reis bei der falschen USDA seit Start des Containers. */
    private static long riceSearches() throws Exception {
        return WireMockTestcontainer.requestBodies(USDA).stream().filter(sent -> sent.contains("rice, white, cooked")).count();
    }

    @Test
    void theSentImageHasNoMetadataAndNothingIsStored() throws Exception {
        String model = "food-photo-strip-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral(model));
        TestUser user = newUser();
        byte[] withExif = EquipmentPhotoIT.jpeg(640, 480, true);
        assertThat(new String(withExif, StandardCharsets.ISO_8859_1)).contains(GPS_MARKER);

        // Der falsche Anbieter antwortet nicht passend: 503, aber die Anfrage kam an
        read(user, withExif).andExpect(status().isServiceUnavailable());

        List<String> sent = WireMockTestcontainer.requestBodies(COMPLETIONS).stream().filter(body -> body.contains("\"" + model + "\"")).toList();
        assertThat(sent).hasSize(1);
        assertThat(sent.getFirst()).doesNotContain(GPS_MARKER).doesNotContain("Test Person").contains("List the food on this photo");
        Matcher image = Pattern.compile("data:image/jpeg;base64,([A-Za-z0-9+/=]+)").matcher(sent.getFirst());
        assertThat(image.find()).isTrue();
        byte[] bytes = Base64.getDecoder().decode(image.group(1));
        assertThat(new String(bytes, StandardCharsets.ISO_8859_1)).doesNotContain("Exif").doesNotContain(GPS_MARKER);
        BufferedImage decoded = ImageIO.read(new java.io.ByteArrayInputStream(bytes));
        assertThat(decoded.getWidth()).isEqualTo(640);

        // Kein Agentenlauf, keine Konversation, kein Eintrag: der Dienst schreibt nichts
        List<app.gymprint.ai.domain.AgentRun> ownRuns = tx.execute(status -> runs.findAllByOwnerIdOrderByQueuedAtAscIdAsc(user.ownerId()));
        assertThat(ownRuns).isEmpty();
    }

    @Test
    void nothingLeavesTheServerWithoutAi() throws Exception {
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.mistral("food-photo-off-" + UUID.randomUUID()));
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
        long capacity = rateLimits.rateLimits().get("food-photo").capacity();
        assertThat(capacity).isEqualTo(40);
        for (int i = 0; i < capacity; i++) {
            read(user, photo).andExpect(status().isOk());
        }
        read(user, photo).andExpect(status().isTooManyRequests());
        read(newUser(), photo).andExpect(status().isOk());
        assertThat(output.getAll()).doesNotContain(GPS_MARKER).doesNotContain("rice, white").doesNotContain("zzyzx").doesNotContain("base64");
    }

    private ResultActions read(TestUser user, byte[] photo) throws Exception {
        return mockMvc.perform(post("/api/ai/food-photo").with(user.login()).with(csrf()).contentType(MediaType.IMAGE_JPEG).content(photo));
    }

    private JsonNode body(ResultActions result) throws Exception {
        return json.readTree(result.andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}
