package app.gymprint.plan;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.plan.service.PlanSyncHandler;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.util.ArrayList;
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

/** Akzeptanzkriterien aus #58 auf dem Server: Pläne über die Synchronisation, Zusammenführung, Konflikte, Verweise. */
class PlanSyncIT extends AbstractRepositoryIT {

    private static final String PLAN = PlanSyncHandler.ENTITY;
    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID SQUAT = Exercise.libraryId("ex-squat");
    private static final UUID ROW = Exercise.libraryId("ex-row");

    @Autowired
    private JsonMapper json;

    @Autowired
    private WorkoutPlanRepository plans;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private List<ExerciseUsage> usages;

    @Autowired
    private List<ExerciseMergeParticipant> participants;

    @Autowired
    private UserDataRegistry registry;

    private final UUID one = UUID.randomUUID();
    private final UUID two = UUID.randomUUID();

    @Test
    void separateOfflineChangesOfTwoDevicesAreMerged() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        JsonNode created = push(user, op(id, "CREATE", null, plan("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 120))));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        long v0 = created.get("version").asLong();
        assertThat(created.get("server").get("estimatedDurationSeconds").asInt()).isEqualTo(3 * (45 + 90) + 3 * (45 + 120));
        assertThat(created.get("server").get("origin").asString()).isEqualTo("own");

        // Gerät B: Name und Übung 2; Gerät A danach auf derselben Basis: Sätze von Übung 1
        JsonNode b = push(user, op(id, "UPDATE", v0, Map.of("name", "Push A", "exercises", List.of(ex(one, BENCH, 3, 90), ex(two, SQUAT, 5, 120)))));
        assertThat(b.get("status").asString()).isEqualTo("APPLIED");
        JsonNode a = push(user, op(id, "UPDATE", v0, Map.of("exercises", List.of(ex(one, BENCH, 4, 60), ex(two, SQUAT, 3, 120)))));
        assertThat(a.get("status").asString()).as(a.toString()).isEqualTo("APPLIED");

        JsonNode server = a.get("server");
        assertThat(server.get("name").asString()).isEqualTo("Push A");
        assertThat(server.get("exercises").get(0).get("sets")).hasSize(4);
        assertThat(server.get("exercises").get(0).get("sets").get(0).get("restSeconds").asInt()).isEqualTo(60);
        assertThat(server.get("exercises").get(1).get("sets")).hasSize(5);
        assertThat(server.get("version").asLong()).isGreaterThan(b.get("version").asLong());
        assertThat(server.get("estimatedDurationSeconds").asInt()).isEqualTo(4 * (45 + 60) + 5 * (45 + 120));

        // Beide Geräte bekommen denselben Stand über die Änderungsfolge
        JsonNode changes = json.readTree(
            mockMvc.perform(get("/api/sync/changes").param("since", "0").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
        JsonNode last = null;
        for (JsonNode change : changes.get("changes")) {
            if (change.get("entity").asString().equals(PLAN)) {
                last = change;
            }
        }
        assertThat(last).isNotNull();
        assertThat(last.get("data").get("version").asLong()).isEqualTo(server.get("version").asLong());
    }

    @Test
    void conflictingChangesToTheSameExerciseShowBothVersionsAndTheChoiceWins() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        long v0 = push(user, op(id, "CREATE", null, plan("Pull", ex(one, ROW, 3, 90)))).get("version").asLong();
        push(user, op(id, "UPDATE", v0, Map.of("exercises", List.of(ex(one, ROW, 5, 90)))));

        JsonNode conflict = push(user, op(id, "UPDATE", v0, Map.of("exercises", List.of(ex(one, ROW, 2, 30)))));
        assertThat(conflict.get("status").asString()).isEqualTo("CONFLICT");
        assertThat(conflict.get("server").get("exercises").get(0).get("sets")).as("Serverfassung für das Konflikt-Sheet").hasSize(5);
        Integer stored = tx.execute(status -> plans.findByIdAndOwnerId(id, user.ownerId()).orElseThrow().getExercises().getFirst().getSets().size());
        assertThat(stored).isEqualTo(5);

        // Wahl „meine Fassung“: der Client schreibt sie auf Basis des Serverstands erneut
        long serverVersion = conflict.get("version").asLong();
        JsonNode chosen = push(user, op(id, "UPDATE", serverVersion, Map.of("exercises", List.of(ex(one, ROW, 2, 30)))));
        assertThat(chosen.get("status").asString()).isEqualTo("APPLIED");
        assertThat(chosen.get("server").get("exercises").get(0).get("sets")).hasSize(2);

        // Gleiches Feld verschieden geändert ist ebenso ein Konflikt
        long v2 = chosen.get("version").asLong();
        push(user, op(id, "UPDATE", v2, Map.of("name", "Pull A")));
        assertThat(push(user, op(id, "UPDATE", v2, Map.of("name", "Pull B"))).get("status").asString()).isEqualTo("CONFLICT");
    }

    @Test
    void deletingWinsForExercisesAndPlans() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        long v0 = push(user, op(id, "CREATE", null, plan("Beine", ex(one, SQUAT, 3, 90), ex(two, ROW, 3, 90)))).get("version").asLong();
        push(user, op(id, "UPDATE", v0, Map.of("exercises", List.of(ex(two, ROW, 3, 90)))));
        JsonNode merged = push(user, op(id, "UPDATE", v0, Map.of("exercises", List.of(ex(one, SQUAT, 6, 90), ex(two, ROW, 3, 90)))));
        assertThat(merged.get("status").asString()).isEqualTo("APPLIED");
        assertThat(merged.get("server").get("exercises")).hasSize(1);

        assertThat(jdbc.queryForObject("select count(*) from workout_plan_revision where plan_id = ?", Long.class, id)).isPositive();
        assertThat(push(user, op(id, "DELETE", null, null)).get("status").asString()).isEqualTo("APPLIED");
        assertThat(push(user, op(id, "UPDATE", v0, Map.of("name", "Beine B"))).get("status").asString()).isEqualTo("DISCARDED");
        assertThat(jdbc.queryForObject("select count(*) from workout_plan_revision where plan_id = ?", Long.class, id)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from plan_exercise where plan_id = ?", Long.class, id)).isZero();
    }

    @Test
    void foreignPlansAndExercisesAndInvalidValuesAreRejected() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        UUID id = UUID.randomUUID();
        push(owner, op(id, "CREATE", null, plan("Eigen", ex(one, BENCH, 1, 60))));
        assertThat(push(other, op(id, "UPDATE", 0L, Map.of("name", "Fremd"))).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(push(other, op(id, "CREATE", null, plan("Fremd"))).get("errorKey").asString()).isEqualTo("error.notFound");

        // Eigene Übung einer anderen Person ist nicht verwendbar
        UUID foreignExercise = ownExercise(other);
        JsonNode unavailable = push(owner, op(UUID.randomUUID(), "CREATE", null, plan("X", ex(UUID.randomUUID(), foreignExercise, 1, 60))));
        assertThat(unavailable.get("errorKey").asString()).isEqualTo("error.plan.exerciseUnavailable");
        // Planübung mit einer UUID, die schon ein anderer Plan nutzt
        assertThat(push(other, op(UUID.randomUUID(), "CREATE", null, plan("Y", ex(one, BENCH, 1, 60)))).get("errorKey").asString()).isEqualTo("error.validation");

        List<Map<String, Object>> invalid = new ArrayList<>();
        invalid.add(Map.of("description", "ohne Namen"));
        invalid.add(plan(" "));
        invalid.add(with(plan("A"), "tags", List.of("dance")));
        invalid.add(with(plan("A"), "tags", List.of("push", "push")));
        invalid.add(with(plan("A"), "origin", "ai_plan"));
        invalid.add(with(plan("A"), "estimatedDurationSeconds", 10));
        invalid.add(plan("A", Map.of("id", UUID.randomUUID(), "exerciseId", BENCH, "sets", List.of(Map.of("reps", -1)))));
        invalid.add(plan("A", Map.of("id", UUID.randomUUID(), "exerciseId", BENCH, "sets", List.of(Map.of("intensityValue", 5)))));
        invalid.add(plan("A", Map.of("id", UUID.randomUUID(), "exerciseId", BENCH, "groupType", "superset")));
        invalid.add(plan("A", Map.of("id", UUID.randomUUID(), "exerciseId", BENCH, "params", Map.of("nested", Map.of()))));
        invalid.add(plan("A", Map.of("id", UUID.randomUUID(), "exerciseId", BENCH, "colour", "blau")));
        // Gruppen (#61): Parameter je Art, einheitlich und zusammenhängend
        UUID g = UUID.randomUUID();
        invalid.add(plan("A", group(ex(UUID.randomUUID(), BENCH, 1, 60), g, "superset", Map.of())));
        invalid.add(plan("A", group(ex(UUID.randomUUID(), BENCH, 1, 60), g, "superset", Map.of("rounds", 0))));
        invalid.add(plan("A", group(ex(UUID.randomUUID(), BENCH, 1, 60), g, "superset", Map.of("rounds", 3, "minutes", 10))));
        invalid.add(plan("A", group(ex(UUID.randomUUID(), BENCH, 1, 60), g, "amrap", Map.of("timeCapSeconds", 30))));
        invalid.add(plan("A", group(ex(UUID.randomUUID(), BENCH, 1, 60), g, "emom", Map.of("minutes", 10, "restAfterSeconds", 4000))));
        invalid.add(
            plan(
                "A",
                group(ex(UUID.randomUUID(), BENCH, 1, 60), g, "superset", Map.of("rounds", 3)),
                group(ex(UUID.randomUUID(), SQUAT, 1, 60), g, "superset", Map.of("rounds", 4))
            )
        );
        invalid.add(
            plan(
                "A",
                group(ex(UUID.randomUUID(), BENCH, 1, 60), g, "superset", Map.of("rounds", 3)),
                ex(UUID.randomUUID(), ROW, 1, 60),
                group(ex(UUID.randomUUID(), SQUAT, 1, 60), g, "superset", Map.of("rounds", 3))
            )
        );
        UUID dup = UUID.randomUUID();
        invalid.add(plan("A", Map.of("id", dup, "exerciseId", BENCH), Map.of("id", dup, "exerciseId", SQUAT)));
        for (Map<String, Object> patch : invalid) {
            JsonNode result = push(owner, op(UUID.randomUUID(), "CREATE", null, patch));
            assertThat(result.get("status").asString()).as(patch.toString()).isEqualTo("REJECTED");
        }

        // Herkunft „importiert“ darf das Gerät setzen, danach nicht mehr ändern
        UUID imported = UUID.randomUUID();
        JsonNode importedPlan = push(owner, op(imported, "CREATE", null, with(plan("Import"), "origin", "imported")));
        assertThat(importedPlan.get("server").get("origin").asString()).isEqualTo("imported");
        assertThat(push(owner, op(imported, "UPDATE", importedPlan.get("version").asLong(), Map.of("origin", "own"))).get("status").asString()).isEqualTo(
            "REJECTED"
        );
    }

    @Test
    void groupsAndRoundFormatsSyncWithTheirDurationAndConflictOnOverlap() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        UUID superset = UUID.randomUUID();
        UUID amrap = UUID.randomUUID();
        UUID emom = UUID.randomUUID();
        UUID three = UUID.randomUUID();
        UUID four = UUID.randomUUID();
        UUID five = UUID.randomUUID();
        UUID six = UUID.randomUUID();
        Map<String, Object> rounds3 = Map.of("rounds", 3, "restAfterSeconds", 90);
        Map<String, Object> amrap12 = Map.of("timeCapSeconds", 720);
        List<Map<String, Object>> exercises = List.of(
            group(ex(one, BENCH, 3, 60), superset, "superset", rounds3),
            group(ex(two, ROW, 3, 60), superset, "superset", rounds3),
            group(ex(three, SQUAT, 1, 0), amrap, "amrap", amrap12),
            group(ex(four, BENCH, 1, 0), amrap, "amrap", amrap12),
            group(ex(five, ROW, 1, 0), amrap, "amrap", amrap12),
            group(ex(six, SQUAT, 1, 90), emom, "emom", Map.of("minutes", 10))
        );
        JsonNode created = push(user, op(id, "CREATE", null, with(plan("Zirkel"), "exercises", exercises)));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        JsonNode server = created.get("server");
        // Supersatz 3 × (45 + 45 + 90), AMRAP 720, EMOM 600 (FR-04, wie duration-cases.json)
        assertThat(server.get("estimatedDurationSeconds").asInt()).isEqualTo(3 * (45 + 45 + 90) + 720 + 600);
        assertThat(server.get("exercises").get(1).get("groupId").asString()).isEqualTo(superset.toString());
        assertThat(server.get("exercises").get(1).get("groupParams").get("rounds").asInt()).isEqualTo(3);
        assertThat(server.get("exercises").get(5).get("groupType").asString()).isEqualTo("emom");
        long v0 = created.get("version").asLong();

        // Gerät B ändert die Runden (alle Mitglieder), Gerät A auf derselben Basis die Sätze eines Mitglieds: Konflikt
        Map<String, Object> rounds4 = Map.of("rounds", 4, "restAfterSeconds", 90);
        List<Map<String, Object>> moreRounds = new ArrayList<>(exercises);
        moreRounds.set(0, group(ex(one, BENCH, 3, 60), superset, "superset", rounds4));
        moreRounds.set(1, group(ex(two, ROW, 3, 60), superset, "superset", rounds4));
        JsonNode b = push(user, op(id, "UPDATE", v0, Map.of("exercises", moreRounds)));
        assertThat(b.get("status").asString()).as(b.toString()).isEqualTo("APPLIED");
        List<Map<String, Object>> memberSets = new ArrayList<>(exercises);
        memberSets.set(1, group(ex(two, ROW, 5, 60), superset, "superset", rounds3));
        assertThat(push(user, op(id, "UPDATE", v0, Map.of("exercises", memberSets))).get("status").asString()).isEqualTo("CONFLICT");

        // Eine Änderung außerhalb der Gruppe auf derselben Basis wird zusammengeführt
        List<Map<String, Object>> emomChanged = new ArrayList<>(exercises);
        emomChanged.set(5, group(ex(six, SQUAT, 1, 90), emom, "emom", Map.of("minutes", 8)));
        JsonNode merged = push(user, op(id, "UPDATE", v0, Map.of("exercises", emomChanged)));
        assertThat(merged.get("status").asString()).as(merged.toString()).isEqualTo("APPLIED");
        assertThat(merged.get("server").get("exercises").get(0).get("groupParams").get("rounds").asInt()).isEqualTo(4);
        assertThat(merged.get("server").get("estimatedDurationSeconds").asInt()).isEqualTo(4 * (45 + 45 + 90) + 720 + 480);

        // Gruppe auflösen behält alle Sätze
        List<Map<String, Object>> dissolved = new ArrayList<>();
        dissolved.add(ex(one, BENCH, 3, 60));
        dissolved.add(ex(two, ROW, 3, 60));
        dissolved.addAll(emomChanged.subList(2, 6));
        JsonNode plain = push(user, op(id, "UPDATE", merged.get("version").asLong(), Map.of("exercises", dissolved)));
        assertThat(plain.get("status").asString()).as(plain.toString()).isEqualTo("APPLIED");
        assertThat(plain.get("server").get("exercises").get(0).has("groupId")).isFalse();
        assertThat(plain.get("server").get("exercises").get(1).get("sets")).hasSize(3);
    }

    @Test
    void exercisesUsedInPlansCannotBeDeletedAndFollowMerges() throws Exception {
        TestUser user = newUser();
        UUID own = ownExercise(user);
        UUID id = UUID.randomUUID();
        JsonNode created = push(user, op(id, "CREATE", null, plan("Mit eigener Übung", ex(one, own, 2, 60), ex(two, BENCH, 1, 60))));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");

        JsonNode deleteExercise = push(user, exerciseOp(own, "DELETE"));
        assertThat(deleteExercise.get("errorKey").asString()).isEqualTo("error.exercise.inUse");
        assertThat(usages.stream().flatMap(usage -> usage.uses(own, user.ownerId()).stream()).toList())
            .singleElement()
            .satisfies(use -> {
                assertThat(use.area()).isEqualTo("plans");
                assertThat(use.names()).containsExactly("Mit eigener Übung");
            });
        assertThat(usages.stream().mapToLong(usage -> usage.countUses(BENCH)).sum()).isPositive();

        // Zusammenführen (#57): Der Plan zeigt danach auf das Ziel, mit neuer Version und Meldung in der Folge
        long before = created.get("version").asLong();
        long reassigned = tx.execute(status -> participants.stream().mapToLong(participant -> participant.reassign(own, ROW)).sum());
        assertThat(reassigned).isGreaterThanOrEqualTo(1);
        WorkoutPlan plan = tx.execute(status -> {
            WorkoutPlan loaded = plans.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
            loaded.getExercises().forEach(exercise -> exercise.getSets().size());
            return loaded;
        });
        assertThat(plan.getExercises().getFirst().getExerciseId()).isEqualTo(ROW);
        assertThat(plan.getVersion()).isGreaterThan(before);
        assertThat(jdbc.queryForObject("select max(version) from sync_change where entity = 'plan' and entity_id = ?", Long.class, id)).isEqualTo(
            plan.getVersion()
        );

        // Danach ist die eigene Übung frei und löschbar; eine Änderung auf alter Basis wird zusammengeführt
        assertThat(push(user, exerciseOp(own, "DELETE")).get("status").asString()).isEqualTo("APPLIED");
        JsonNode rename = push(user, op(id, "UPDATE", before, Map.of("name", "Umbenannt")));
        assertThat(rename.get("status").asString()).isEqualTo("APPLIED");
        assertThat(rename.get("server").get("exercises").get(0).get("exerciseId").asString()).isEqualTo(ROW.toString());
    }

    @Test
    void plansArePartOfSnapshotExportAndAccountData() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        push(user, op(id, "CREATE", null, with(plan("Ganzkörper", ex(one, SQUAT, 3, 90)), "tags", List.of("full_body", "strength"))));

        JsonNode snapshot = json.readTree(
            mockMvc.perform(get("/api/sync/snapshot").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
        JsonNode node = snapshot.get("entities").get(PLAN).get(0);
        assertThat(node.get("id").asString()).isEqualTo(id.toString());
        assertThat(node.get("tags").get(0).asString()).as("Tags in der Reihenfolge der Liste").isEqualTo("strength");

        assertThat(registry.statistics(user.ownerId()).get(UserDataStatistic.PLANS)).isEqualTo(1L);
        UserDataDocument export = registry.export(user.ownerId());
        TestUser other = newUser();
        List<ImportResult> preview = registry.importData(other.ownerId(), export, ImportMode.PREVIEW);
        assertThat(preview).filteredOn(result -> result.section().equals("plans")).singleElement().satisfies(result -> assertThat(result.created()).isOne());
        registry.importData(other.ownerId(), export, ImportMode.APPLY);
        List<WorkoutPlan> copies = plans.findAllByOwnerIdOrderByIdAsc(other.ownerId());
        assertThat(copies).singleElement().satisfies(copy -> {
            assertThat(copy.getId()).as("fremde ID wird ersetzt").isNotEqualTo(id);
            assertThat(copy.getName()).isEqualTo("Ganzkörper");
        });
        List<ImportResult> again = registry.importData(user.ownerId(), export, ImportMode.PREVIEW);
        assertThat(again).filteredOn(result -> result.section().equals("plans")).singleElement().satisfies(result -> assertThat(result.existing()).isOne());
    }

    // --- Hilfen ---

    private UUID ownExercise(TestUser user) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("nameDe", "Eigene Übung " + id);
        fields.put("nameEn", "Own exercise " + id);
        fields.put("category", "pull");
        fields.put("movementPattern", "horizontal_pull");
        fields.put("equipment", "cable");
        fields.put("muscleGroups", List.of("upper_back"));
        fields.put("defaultTrackingType", "reps_weight");
        fields.put("trackingTypes", List.of("reps_weight"));
        fields.put("unilateral", false);
        Map<String, Object> op = exerciseOp(id, "CREATE");
        op.put("patch", fields);
        JsonNode result = push(user, op);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private static Map<String, Object> exerciseOp(UUID id, String type) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "exercise");
        op.put("id", id);
        op.put("op", type);
        op.put("clientTs", Instant.now());
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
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

    private static Map<String, Object> op(UUID id, String type, Long baseVersion, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", PLAN);
        op.put("id", id);
        op.put("baseVersion", baseVersion);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        return op;
    }

    @SafeVarargs
    private static Map<String, Object> plan(String name, Map<String, Object>... exercises) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("name", name);
        patch.put("tags", List.of("push"));
        patch.put("exercises", List.of(exercises));
        return patch;
    }

    private static Map<String, Object> with(Map<String, Object> fields, String field, Object value) {
        Map<String, Object> copy = new LinkedHashMap<>(fields);
        copy.put(field, value);
        return copy;
    }

    private static Map<String, Object> group(Map<String, Object> exercise, UUID groupId, String type, Map<String, Object> params) {
        Map<String, Object> copy = new LinkedHashMap<>(exercise);
        copy.put("groupId", groupId);
        copy.put("groupType", type);
        copy.put("groupParams", params);
        return copy;
    }

    private static Map<String, Object> ex(UUID id, UUID exerciseId, int sets, int rest) {
        List<Map<String, Object>> list = new ArrayList<>();
        for (int i = 0; i < sets; i++) {
            list.add(Map.of("weightKg", 60, "reps", 8, "restSeconds", rest));
        }
        return Map.of("id", id, "exerciseId", exerciseId, "sets", list);
    }
}
