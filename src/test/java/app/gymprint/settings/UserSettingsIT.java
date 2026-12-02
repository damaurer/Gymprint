package app.gymprint.settings;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.settings.service.UserSettingsSyncHandler;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #51 auf dem Server: Einstellungen als erste synchronisierte Entität. */
class UserSettingsIT extends AbstractRepositoryIT {

    private static final String SETTINGS = UserSettingsSyncHandler.ENTITY;

    @Autowired
    private JsonMapper json;

    @Autowired
    private UserSettingsRepository repository;

    @Autowired
    private UserSettingsService service;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private ExampleNoteService notes;

    @Test
    void twoDevicesChangingDifferentSettingsOfflineKeepBothChanges() throws Exception {
        TestUser user = newUser();
        Instant t0 = Instant.now().minus(1, ChronoUnit.HOURS);

        // Beide Geräte kennen noch keinen Serverstand und legen die Einstellungen an
        JsonNode deviceA = pushOne(user, op(user.ownerId(), "CREATE", Map.of("weightUnit", "lb"), t0.plusSeconds(10)));
        JsonNode deviceB = pushOne(user, op(user.ownerId(), "CREATE", Map.of("theme", "dark", "aiEnabled", false), t0));

        assertThat(deviceA.get("status").asString()).isEqualTo("APPLIED");
        assertThat(deviceB.get("status").asString()).isEqualTo("APPLIED");
        assertThat(deviceB.has("discardedFields")).isFalse();
        UserSettings stored = repository.findByIdAndOwnerId(user.ownerId(), user.ownerId()).orElseThrow();
        assertThat(stored.getWeightUnit()).isEqualTo("lb");
        assertThat(stored.getTheme()).isEqualTo("dark");
        assertThat(stored.getAiEnabled()).isFalse();
        assertThat(stored.getLanguage()).as("nicht gewählt").isNull();

        // Dasselbe Feld: Die jüngere Änderung gewinnt, auch wenn sie zuerst ankam
        pushOne(user, op(user.ownerId(), "UPDATE", Map.of("theme", "light"), t0.plusSeconds(60)));
        JsonNode older = pushOne(user, op(user.ownerId(), "UPDATE", Map.of("theme", "system"), t0.plusSeconds(30)));
        assertThat(older.get("discardedFields").get(0).asString()).isEqualTo("theme");
        assertThat(older.get("server").get("theme").asString()).isEqualTo("light");
    }

    @Test
    void settingsOfOtherPeopleAndOtherIdsDoNotExist() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        pushOne(owner, op(owner.ownerId(), "CREATE", Map.of("theme", "dark"), Instant.now()));

        JsonNode foreign = pushOne(other, op(owner.ownerId(), "UPDATE", Map.of("theme", "light"), Instant.now()));
        assertThat(foreign.get("status").asString()).isEqualTo("REJECTED");
        assertThat(foreign.get("errorKey").asString()).isEqualTo("error.notFound");
        JsonNode foreignCreate = pushOne(other, op(owner.ownerId(), "CREATE", Map.of("theme", "light"), Instant.now()));
        assertThat(foreignCreate.get("errorKey").asString()).isEqualTo("error.notFound");
        JsonNode randomId = pushOne(other, op(UUID.randomUUID(), "CREATE", Map.of("theme", "light"), Instant.now()));
        assertThat(randomId.get("errorKey").asString()).isEqualTo("error.notFound");

        assertThat(repository.findByIdAndOwnerId(owner.ownerId(), owner.ownerId()).orElseThrow().getTheme()).isEqualTo("dark");
        assertThat(repository.findByIdAndOwnerId(other.ownerId(), other.ownerId())).isEmpty();
    }

    @Test
    void invalidValuesAndDeletingAreRejected() throws Exception {
        TestUser user = newUser();
        Instant now = Instant.now();
        for (Map<String, Object> patch : List.<Map<String, Object>>of(
            Map.of("weightUnit", "stone"),
            Map.of("theme", 1),
            Map.of("language", "fr"),
            Map.of("weekStart", 8),
            Map.of("weekStart", 1.5),
            Map.of("undoSeconds", 7),
            Map.of("aiEnabled", "nein"),
            Map.of("singleKeyShortcuts", "aus")
        )) {
            JsonNode result = pushOne(user, op(user.ownerId(), "CREATE", patch, now));
            assertThat(result.get("errorKey").asString()).as(patch.toString()).isEqualTo("error.validation");
        }
        assertThat(repository.findByIdAndOwnerId(user.ownerId(), user.ownerId())).isEmpty();

        Map<String, Object> nulls = new HashMap<>();
        nulls.put("theme", null);
        nulls.put("weekStart", 6);
        nulls.put("undoSeconds", 20);
        assertThat(pushOne(user, op(user.ownerId(), "CREATE", nulls, now)).get("status").asString()).isEqualTo("APPLIED");

        JsonNode delete = pushOne(user, op(user.ownerId(), "DELETE", null, now));
        assertThat(delete.get("errorKey").asString()).isEqualTo("error.sync.operationNotAllowed");
        assertThat(repository.findByIdAndOwnerId(user.ownerId(), user.ownerId())).isPresent();
    }

    @Test
    void snapshotContainsTheSettingsOfThePerson() throws Exception {
        TestUser user = newUser();
        pushOne(user, op(user.ownerId(), "CREATE", Map.of("language", "en", "logEffort", true), Instant.now()));

        JsonNode snapshot = json.readTree(
            mockMvc.perform(get("/api/sync/snapshot").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
        JsonNode settings = snapshot.get("entities").get(SETTINGS);
        assertThat(settings).hasSize(1);
        assertThat(settings.get(0).get("id").asString()).isEqualTo(user.ownerId().toString());
        assertThat(settings.get(0).get("language").asString()).isEqualTo("en");
        assertThat(settings.get(0).get("logEffort").asBoolean()).isTrue();
        assertThat(settings.get(0).has("fieldClock")).as("Feld-Uhren bleiben auf dem Server").isFalse();
    }

    @Test
    void aiTrainerIsOnUntilThePersonSwitchesItOff() throws Exception {
        TestUser user = newUser();
        assertThat(service.aiEnabled(user.ownerId())).isTrue();
        pushOne(user, op(user.ownerId(), "CREATE", Map.of("theme", "dark"), Instant.now()));
        assertThat(service.aiEnabled(user.ownerId())).isTrue();
        pushOne(user, op(user.ownerId(), "UPDATE", Map.of("aiEnabled", false), Instant.now().plusSeconds(1)));
        assertThat(service.aiEnabled(user.ownerId())).isFalse();
    }

    @Test
    void statisticsCountTheContributionsOfAllModules() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        // Die Beispielnotizen zählen im Test als eigene Übungen (ExampleNoteDataContributor)
        notes.create(user.ownerId(), null, "Kniebeuge");
        notes.create(user.ownerId(), null, "Rudern");
        notes.create(other.ownerId(), null, "Fremd");

        mockMvc
            .perform(get("/api/settings/statistics").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.workouts").value(0))
            .andExpect(jsonPath("$.plans").value(0))
            .andExpect(jsonPath("$.exercises").value(2));
        mockMvc.perform(get("/api/settings/statistics")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/settings/statistics").with(newUserWithoutConsent().login())).andExpect(status().isForbidden());
    }

    @Test
    void exportImportAndDeletionCoverTheSettings() throws Exception {
        TestUser source = newUser();
        pushOne(source, op(source.ownerId(), "CREATE", Map.of("weightUnit", "lb", "weekStart", 7, "singleKeyShortcuts", false), Instant.now()));
        UserDataDocument export = registry.export(source.ownerId());
        assertThat(export.records("settings", "settings")).singleElement().satisfies(node -> {
            assertThat(node.get("weightUnit").asString()).isEqualTo("lb");
            assertThat(node.get("singleKeyShortcuts").asBoolean(true)).as("Schalter aus #127").isFalse();
            assertThat(node.has("fieldClock")).isFalse();
            assertThat(node.has("ownerId")).isFalse();
        });

        TestUser target = newUser();
        assertThat(bySection(registry.importData(target.ownerId(), export, ImportMode.PREVIEW)).get("settings")).isEqualTo(new ImportResult("settings", 1, 0, 0));
        registry.importData(target.ownerId(), export, ImportMode.APPLY);
        UserSettings imported = repository.findByIdAndOwnerId(target.ownerId(), target.ownerId()).orElseThrow();
        assertThat(imported.getWeightUnit()).isEqualTo("lb");
        assertThat(imported.getWeekStart()).isEqualTo(7);
        assertThat(imported.getSingleKeyShortcuts()).isFalse();
        // Eine zweite Einfuhr überschreibt nichts
        assertThat(bySection(registry.importData(target.ownerId(), export, ImportMode.APPLY)).get("settings")).isEqualTo(new ImportResult("settings", 0, 1, 0));

        assertThat(registry.count(source.ownerId())).containsEntry("settings", 1L);
        registry.deleteAll(source.ownerId());
        assertThat(repository.findByIdAndOwnerId(source.ownerId(), source.ownerId())).isEmpty();
        assertThat(repository.findByIdAndOwnerId(target.ownerId(), target.ownerId())).isPresent();
    }

    private static Map<String, ImportResult> bySection(List<ImportResult> results) {
        Map<String, ImportResult> map = new HashMap<>();
        results.forEach(result -> map.put(result.section(), result));
        return map;
    }

    private static Map<String, Object> op(UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", SETTINGS);
        op.put("id", id);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", clientTs);
        return op;
    }

    private JsonNode pushOne(TestUser user, Map<String, Object> operation) throws Exception {
        String body = mockMvc
            .perform(
                post("/api/sync/push")
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("operations", List.of(operation))))
            )
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }
}
