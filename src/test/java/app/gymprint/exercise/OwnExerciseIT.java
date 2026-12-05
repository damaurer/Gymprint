package app.gymprint.exercise;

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
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseVisibility;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseSyncHandler;
import app.gymprint.exercise.service.ExerciseUsage.ExerciseUse;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #56 auf dem Server: eigene Übungen, Löschschutz, Dublettenprüfung und Vorschlag für alle. */
class OwnExerciseIT extends AbstractRepositoryIT {

    private static final String EXERCISE = ExerciseSyncHandler.ENTITY;

    @Autowired
    private JsonMapper json;

    @Autowired
    private ExerciseRepository repository;

    @Autowired
    private ExerciseLibraryService library;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private FakeExerciseUsage usage;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void ownExercisesAreCreatedChangedAndDeletedThroughSyncWithoutChangingTheLibraryVersion() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        String versionBefore = library.version().version();
        Instant t0 = Instant.now().minusSeconds(600);

        JsonNode created = pushOne(user, op(id, "CREATE", fields("Meadows-Rudern Spezial", "Meadows Row Special"), t0));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        JsonNode server = created.get("server");
        assertThat(server.get("slug").asString()).isEqualTo("ex-" + id);
        assertThat(server.get("origin").asString()).isEqualTo("member");
        assertThat(server.get("visibility").asString()).isEqualTo("private");
        assertThat(server.get("reviewStatus").asString()).isEqualTo("unreviewed");
        assertThat(server.get("muscleGroups").get(0).asString()).isEqualTo("upper_back");

        // Zweites Gerät ändert offline ein anderes Feld, das erste den Namen: beide Änderungen bleiben
        pushOne(user, op(id, "UPDATE", Map.of("difficulty", "advanced"), t0.plusSeconds(20)));
        pushOne(user, op(id, "UPDATE", Map.of("nameDe", "Meadows-Rudern breit"), t0.plusSeconds(10)));
        Exercise stored = repository.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(stored.getNameDe()).isEqualTo("Meadows-Rudern breit");
        assertThat(stored.getDifficulty().wire()).isEqualTo("advanced");
        assertThat(stored.getSearchText()).contains("meadows rudern breit");

        // Suche und Detail: nur für die Person selbst
        mockMvc
            .perform(get("/api/exercises").param("q", "meadows rudern breit").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items[0].id").value(id.toString()))
            .andExpect(jsonPath("$.items[0].visibility").value("private"));
        mockMvc.perform(get("/api/exercises/{id}", id).with(user.login())).andExpect(status().isOk()).andExpect(jsonPath("$.nameDe").value("Meadows-Rudern breit"));
        expectNotFoundForOtherUser(get("/api/exercises/{id}", id));
        TestUser other = newUser();
        String otherSearch = mockMvc
            .perform(get("/api/exercises").param("q", "meadows rudern breit").with(other.login()))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(otherSearch).doesNotContain(id.toString());

        // Erstbefüllung eines neuen Geräts
        JsonNode snapshot = json.readTree(
            mockMvc.perform(get("/api/sync/snapshot").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
        assertThat(snapshot.get("entities").get(EXERCISE)).singleElement().satisfies(node -> assertThat(node.get("id").asString()).isEqualTo(id.toString()));
        assertThat(library.version().version()).as("eigene Übungen ändern die Bibliothek für alle nicht").isEqualTo(versionBefore);

        JsonNode deleted = pushOne(user, op(id, "DELETE", null, t0.plusSeconds(30)));
        assertThat(deleted.get("status").asString()).isEqualTo("APPLIED");
        assertThat(repository.findByIdAndOwnerId(id, user.ownerId())).isEmpty();
        assertThat(library.version().version()).isEqualTo(versionBefore);
    }

    @Test
    void foreignLibraryAndInvalidExercisesAreRejected() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        UUID id = UUID.randomUUID();
        pushOne(owner, op(id, "CREATE", fields("Eigene Übung", "Own exercise"), Instant.now()));

        assertThat(pushOne(other, op(id, "UPDATE", Map.of("nameDe", "Fremd"), Instant.now())).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(pushOne(other, op(id, "DELETE", null, Instant.now())).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(pushOne(other, op(id, "CREATE", fields("Fremd", "Foreign"), Instant.now())).get("errorKey").asString()).isEqualTo("error.notFound");
        UUID bench = Exercise.libraryId("ex-bench-press");
        assertThat(pushOne(owner, op(bench, "UPDATE", Map.of("nameDe", "Mein Bankdrücken"), Instant.now())).get("errorKey").asString())
            .as("Übungen für alle sind nicht änderbar")
            .isEqualTo("error.notFound");
        assertThat(pushOne(owner, op(bench, "CREATE", fields("Kopie", "Copy"), Instant.now())).get("errorKey").asString()).isEqualTo("error.notFound");

        List<Map<String, Object>> invalid = new ArrayList<>();
        invalid.add(Map.of("nameDe", "Nur ein Name"));
        invalid.add(with(fields("A", "B"), "category", "dance"));
        invalid.add(with(fields("A", "B"), "muscleGroups", List.of()));
        invalid.add(with(fields("A", "B"), "muscleGroups", List.of("chest", "chest")));
        invalid.add(with(fields("A", "B"), "trackingTypes", List.of("hold_time")));
        invalid.add(with(fields("A", "B"), "nameDe", " "));
        invalid.add(with(fields("A", "B"), "nameEn", "x".repeat(121)));
        invalid.add(with(fields("A", "B"), "unilateral", "ja"));
        invalid.add(with(fields("A", "B"), "aliases", List.of("")));
        for (Map<String, Object> patch : invalid) {
            JsonNode result = pushOne(owner, op(UUID.randomUUID(), "CREATE", patch, Instant.now()));
            assertThat(result.get("errorKey").asString()).as(patch.toString()).isEqualTo("error.validation");
        }
        JsonNode unknown = pushOne(owner, op(UUID.randomUUID(), "CREATE", with(fields("A", "B"), "visibility", "public"), Instant.now()));
        assertThat(unknown.get("errorKey").asString()).as("Sichtbarkeit setzt nur der Server").isEqualTo("error.sync.unknownField");
        assertThat(repository.countByOwnerId(owner.ownerId())).isOne();
    }

    @Test
    void anExerciseInUseCannotBeDeleted() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        pushOne(user, op(id, "CREATE", fields("Verwendete Übung", "Used exercise"), Instant.now().minusSeconds(60)));
        usage.markUsed(id, user.ownerId(), new ExerciseUse("plans", List.of("Push A")));
        try {
            JsonNode rejected = pushOne(user, op(id, "DELETE", null, Instant.now()));
            assertThat(rejected.get("status").asString()).isEqualTo("REJECTED");
            assertThat(rejected.get("errorKey").asString()).isEqualTo("error.exercise.inUse");
            assertThat(repository.findByIdAndOwnerId(id, user.ownerId())).isPresent();
        } finally {
            usage.clear(id, user.ownerId());
        }
        assertThat(pushOne(user, op(id, "DELETE", null, Instant.now())).get("status").asString()).isEqualTo("APPLIED");
    }

    @Test
    void proposingChecksForSimilarExercisesAndMakesTheExerciseVisibleToEveryoneAsUnreviewed() throws Exception {
        TestUser owner = newUser();
        TestUser sportler2 = newUser();
        UUID id = UUID.randomUUID();
        pushOne(owner, op(id, "CREATE", fields("Bankdruecken", "My bench"), Instant.now().minusSeconds(60)));

        // Dublettenprüfung: „Bankdruecken“ ist „Bankdrücken LH“ (ex-bench-press)
        String similar = mockMvc
            .perform(get("/api/exercises/{id}/similar", id).with(owner.login()))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(json.readTree(similar).valueStream().map(node -> node.get("slug").asString())).contains("ex-bench-press").doesNotContain("ex-" + id);
        expectNotFoundForOtherUser(get("/api/exercises/{id}/similar", id));

        String versionBefore = library.version().version();
        mockMvc
            .perform(post("/api/exercises/{id}/proposal", id).with(owner.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{}"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.exercise.similarExists"));
        expectNotFoundForOtherUser(post("/api/exercises/{id}/proposal", id).contentType(MediaType.APPLICATION_JSON).content("{\"ignoreSimilar\":true}"));
        assertThat(library.version().version()).isEqualTo(versionBefore);

        mockMvc
            .perform(
                post("/api/exercises/{id}/proposal", id).with(owner.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"ignoreSimilar\":true}")
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.visibility").value("public"))
            .andExpect(jsonPath("$.reviewStatus").value("unreviewed"))
            .andExpect(jsonPath("$.origin").value("member"));
        assertThat(library.version().version()).as("Vorschlag ändert die Bibliothek für alle").isNotEqualTo(versionBefore);

        // sportler2 findet sie sofort, mit Kennzeichen „Mitglieder, ungeprüft“
        mockMvc
            .perform(get("/api/exercises/{id}", id).with(sportler2.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.origin").value("member"))
            .andExpect(jsonPath("$.reviewStatus").value("unreviewed"));
        assertThat(
            mockMvc
                .perform(get("/api/exercises").param("q", "my bench").with(sportler2.login()))
                .andExpect(status().isOk())
                .andReturn()
                .getResponse()
                .getContentAsString()
        ).contains(id.toString());
        assertThat(library.snapshot().version()).isEqualTo(library.version().version());
        assertThat(new String(library.snapshot().json(), java.nio.charset.StandardCharsets.UTF_8)).contains(id.toString()).doesNotContain(owner.ownerId().toString());

        // Für die Person nicht mehr änderbar oder löschbar; ein zweiter Vorschlag ändert nichts
        assertThat(pushOne(owner, op(id, "UPDATE", Map.of("nameDe", "Anders"), Instant.now())).get("errorKey").asString()).isEqualTo("error.exercise.proposed");
        assertThat(pushOne(owner, op(id, "DELETE", null, Instant.now())).get("errorKey").asString()).isEqualTo("error.exercise.proposed");
        mockMvc
            .perform(post("/api/exercises/{id}/proposal", id).with(owner.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{}"))
            .andExpect(status().isOk());

        // Die Geräte der Person erfahren den Vorschlag über die Änderungsfolge
        JsonNode changes = json.readTree(
            mockMvc.perform(get("/api/sync/changes").param("since", "0").with(owner.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
        assertThat(changes.get("changes").valueStream().filter(change -> change.get("id").asString().equals(id.toString())).toList())
            .last()
            .satisfies(change -> assertThat(change.get("data").get("visibility").asString()).isEqualTo("public"));

        // Aufräumen: Der Vorschlag ist für alle sichtbar und hieße bei der Namenssuche anderer Tests (Trainer fragt nach
        // „Bankdrücken“) sonst je nach Reihenfolge vor ex-bench-press
        jdbc.update("update exercise set active = false where id = ?", id);
    }

    @Test
    void anExerciseWithoutSimilarOnesIsProposedDirectly() throws Exception {
        TestUser owner = newUser();
        UUID id = UUID.randomUUID();
        pushOne(owner, op(id, "CREATE", fields("Quokka-Schwinger " + id, "Quokka swing " + id), Instant.now()));
        assertThat(mockMvc.perform(get("/api/exercises/{id}/similar", id).with(owner.login())).andReturn().getResponse().getContentAsString()).isEqualTo("[]");
        mockMvc
            .perform(post("/api/exercises/{id}/proposal", id).with(owner.login()).with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.visibility").value("public"));
    }

    @Test
    void exportImportAndDeletionCoverOwnExercisesAndAnonymizeProposals() throws Exception {
        TestUser source = newUser();
        UUID privateId = UUID.randomUUID();
        UUID proposedId = UUID.randomUUID();
        pushOne(source, op(privateId, "CREATE", fields("Privat " + privateId, "Private " + privateId), Instant.now()));
        pushOne(source, op(proposedId, "CREATE", fields("Vorschlag " + proposedId, "Proposal " + proposedId), Instant.now()));
        mockMvc
            .perform(
                post("/api/exercises/{id}/proposal", proposedId).with(source.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"ignoreSimilar\":true}")
            )
            .andExpect(status().isOk());

        UserDataDocument export = registry.export(source.ownerId());
        assertThat(export.records("exercises", "exercise")).hasSize(2).allSatisfy(node -> {
            assertThat(node.has("ownerId")).isFalse();
            assertThat(node.has("fieldClock")).isFalse();
        });
        assertThat(registry.count(source.ownerId())).containsEntry("exercises", 2L);

        // Einfuhr bei einer anderen Person: neue IDs, nur als eigene Übung, kein zweiter Vorschlag
        TestUser target = newUser();
        assertThat(bySection(registry.importData(target.ownerId(), export, ImportMode.PREVIEW)).get("exercises")).isEqualTo(new ImportResult("exercises", 2, 0, 0));
        registry.importData(target.ownerId(), export, ImportMode.APPLY);
        List<Exercise> imported = repository.findAllByOwnerIdOrderByIdAsc(target.ownerId());
        assertThat(imported).hasSize(2).allSatisfy(exercise -> {
            assertThat(exercise.getVisibility()).isEqualTo(ExerciseVisibility.PRIVATE);
            assertThat(exercise.getId()).isNotIn(privateId, proposedId);
        });

        // Eigene Sicherung zurückspielen: alles schon da
        assertThat(bySection(registry.importData(source.ownerId(), export, ImportMode.APPLY)).get("exercises")).isEqualTo(new ImportResult("exercises", 0, 2, 0));

        registry.deleteAll(source.ownerId());
        assertThat(repository.countByOwnerId(source.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select count(*) from exercise where id = ?", Long.class, privateId)).isZero();
        assertThat(jdbc.queryForObject("select owner_id from exercise where id = ? and visibility = 'public'", UUID.class, proposedId))
            .as("Vorschlag bleibt für alle, ohne Eigentümer")
            .isNull();
        assertThat(repository.countByOwnerId(target.ownerId())).isEqualTo(2);
    }

    // --- Hilfen ---

    /** Vollständige eigene Übung (Rücken, Kabel, Wiederholungen mit Gewicht). */
    private static Map<String, Object> fields(String nameDe, String nameEn) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("nameDe", nameDe);
        fields.put("nameEn", nameEn);
        fields.put("descriptionDe", "Kontrolliert ziehen.");
        fields.put("category", "pull");
        fields.put("movementPattern", "horizontal_pull");
        fields.put("equipment", "cable");
        fields.put("muscleGroups", List.of("upper_back", "rear_delts"));
        fields.put("difficulty", "intermediate");
        fields.put("defaultTrackingType", "reps_weight");
        fields.put("trackingTypes", List.of("reps_weight"));
        fields.put("unilateral", false);
        return fields;
    }

    private static Map<String, Object> with(Map<String, Object> fields, String field, Object value) {
        Map<String, Object> copy = new LinkedHashMap<>(fields);
        copy.put(field, value);
        return copy;
    }

    private static Map<String, ImportResult> bySection(List<ImportResult> results) {
        Map<String, ImportResult> map = new HashMap<>();
        results.forEach(result -> map.put(result.section(), result));
        return map;
    }

    private static Map<String, Object> op(UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", EXERCISE);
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
