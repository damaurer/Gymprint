package app.gymprint.ai.tool;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.anonymization.AiAnonymizer;
import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Werkzeuge des KI-Trainers (#99) direkt, so wie die Agentenschleife sie aufruft (über die Anonymisierung): Eigentum
 * aus dem Lauf, Prüfung und Begrenzung der Argumente, Platzhalter statt IDs, fremde und unbekannte IDs als
 * Werkzeugfehler, leere Daten ohne Erfindung (FA-AI-05).
 */
class CoachToolsIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID SQUAT = Exercise.libraryId("ex-squat");

    @Autowired
    private ToolRegistry registry;

    @Autowired
    private AiAnonymizer anonymizer;

    @Autowired
    private CoachPlanService plans;

    @Autowired
    private JsonMapper json;

    @Test
    void registryHoldsExactlyTheEightToolsWithoutDeletingOrExternalOnes() {
        assertThat(registry.tools().stream().map(CoachTool::name)).containsExactly(
            "get_exercise_library",
            "create_exercise",
            "get_workout_history",
            "get_existing_plans",
            "add_exercise_to_plan",
            "get_nutrition_summary",
            "get_gym_equipment",
            "get_statistics"
        );
        assertThat(registry.tools()).allSatisfy(tool -> {
            assertThat(tool.name()).doesNotContain("delete", "remove", "web", "http");
            JsonNode schema = json.readTree(tool.inputSchema());
            assertThat(schema.get("type").asString()).isEqualTo("object");
            assertThat(tool.description()).isNotBlank();
        });
        assertThat(registry.find("get_statistics")).isPresent();
        assertThat(registry.find("delete_plan")).isEmpty();
    }

    @Test
    void theLibraryIsSearchedAndTheLimitIsClamped() throws Exception {
        TestUser user = newUser();
        try (Session session = session(user)) {
            JsonNode found = session.call("get_exercise_library", "{\"query\":\"bench press\",\"limit\":5}");
            assertThat(found.get("exercises").size()).isBetween(1, 5);
            assertThat(texts(found.get("exercises"), "id")).contains("ex-bench-press");
            JsonNode first = found.get("exercises").get(0);
            assertThat(first.has("name")).isTrue();
            assertThat(first.has("trackingType")).isTrue();

            JsonNode all = session.call("get_exercise_library", "{\"limit\":5000,\"muscleGroup\":\"Chest\"}");
            assertThat(all.get("exercises").size()).isLessThanOrEqualTo(50);

            JsonNode wrong = session.call("get_exercise_library", "{\"muscleGroup\":\"wings\"}");
            assertThat(wrong.get("error").asString()).isEqualTo("invalid_arguments");
        }
    }

    @Test
    void anEmptyHistoryTellsTheModelNotToInventAnything() throws Exception {
        TestUser user = newUser();
        try (Session session = session(user)) {
            JsonNode history = session.call("get_workout_history", "{}");
            assertThat(history.get("workouts").size()).isZero();
            assertThat(history.get("hint").asString()).contains("Do not invent");
            JsonNode statistics = session.call("get_statistics", "{}");
            assertThat(statistics.get("hint").asString()).contains("Do not invent");
            JsonNode nutrition = session.call("get_nutrition_summary", "{\"days\":500}");
            assertThat(nutrition.get("days").asInt()).isEqualTo(30);
            assertThat(nutrition.get("hint").asString()).contains("Do not invent");
            JsonNode plans = session.call("get_existing_plans", "{}");
            assertThat(plans.get("plans").size()).isZero();
        }
    }

    @Test
    void historyAndStatisticsShowTheWorkoutsOfThePersonOnly() throws Exception {
        TestUser user = newUser();
        Instant end = Instant.now().minus(2, ChronoUnit.DAYS).truncatedTo(ChronoUnit.SECONDS);
        pushSession(user, end.minus(14, ChronoUnit.DAYS), exercise(BENCH, set(80, 8), set(80, 8)));
        pushSession(user, end, exercise(BENCH, set(85, 6), set(85, 6), warmup(40, 10)));
        pushSession(newUser(), end, exercise(SQUAT, set(200, 1)));
        try (Session session = session(user)) {
            JsonNode history = session.call("get_workout_history", "{\"limit\":99}");
            assertThat(history.get("workouts").size()).isEqualTo(2);
            JsonNode latest = history.get("workouts").get(0);
            assertThat(latest.get("when").asString()).isNotBlank().doesNotContain(String.valueOf(end.atZone(java.time.ZoneOffset.UTC).getYear()));
            assertThat(latest.get("sets").asInt()).isEqualTo(3);
            JsonNode bench = latest.get("exercises").get(0);
            assertThat(bench.get("id").asString()).isEqualTo("ex-bench-press");
            assertThat(bench.get("workSets").asInt()).isEqualTo(2);
            assertThat(bench.get("bestSet").asString()).isEqualTo("85 kg x 6");
            assertThat(history.toString()).doesNotContain(user.ownerId().toString()).doesNotContain("ex-squat");

            JsonNode summary = session.call("get_statistics", "{\"period\":\"3M\"}");
            assertThat(summary.get("period").asString()).isEqualTo("3m");
            assertThat(summary.get("totals").toString()).contains("sessions");
            assertThat(summary.get("weeklySeries").size()).isPositive();

            JsonNode progress = session.call("get_statistics", "{\"period\":\"3m\",\"exercise\":\"Bankdrücken\"}");
            assertThat(progress.get("id").asString()).isEqualTo("ex-bench-press");
            assertThat(progress.get("workouts").asInt()).isEqualTo(2);
            assertThat(progress.toString()).contains("85");

            JsonNode byId = session.call("get_statistics", "{\"exercise\":\"ex-bench-press\",\"period\":\"all\"}");
            assertThat(byId.get("workouts").asInt()).isEqualTo(2);

            JsonNode unknown = session.call("get_statistics", "{\"exercise\":\"Flugrolle rückwärts\"}");
            assertThat(unknown.get("error").asString()).isEqualTo("unknown_reference");
            JsonNode badPeriod = session.call("get_statistics", "{\"period\":\"century\"}");
            assertThat(badPeriod.get("error").asString()).isEqualTo("invalid_arguments");
        }
    }

    @Test
    void anExerciseIsAddedToAnOwnPlanByPlaceholder() throws Exception {
        TestUser user = newUser();
        UUID planId = pushPlan(user, "Oberkörper Kraft", BENCH);
        try (Session session = session(user)) {
            JsonNode listed = session.call("get_existing_plans", "{}");
            JsonNode plan = listed.get("plans").get(0);
            assertThat(plan.get("planId").asString()).isEqualTo("P1");
            assertThat(plan.get("name").asString()).isEqualTo("Oberkörper Kraft");
            assertThat(plan.get("exerciseCount").asInt()).isEqualTo(1);
            assertThat(listed.toString()).doesNotContain(planId.toString());

            JsonNode added = session.call(
                "add_exercise_to_plan",
                "{\"planId\":\"P1\",\"exerciseId\":\"ex-squat\",\"sets\":[{\"reps\":5,\"weightKg\":100,\"restSeconds\":5000},{\"reps\":5}]}"
            );
            assertThat(added.get("success").asBoolean()).as(added.toString()).isTrue();
            assertThat(added.get("planId").asString()).isEqualTo("P1");
            assertThat(added.get("createdExercise").asBoolean()).isFalse();
            assertThat(added.get("sets").asInt()).isEqualTo(2);
            assertThat(added.get("exerciseCount").asInt()).isEqualTo(2);
        }
        CoachPlanService.PlanOverview stored = tx.execute(status -> plans.overview(user.ownerId()).getFirst());
        assertThat(stored.exerciseIds()).containsExactly(BENCH, SQUAT);
        assertThat(syncChanges(user.ownerId(), "plan")).isGreaterThanOrEqualTo(2);
    }

    @Test
    void aMissingExerciseIsCreatedOnceAndThenReused() throws Exception {
        TestUser user = newUser();
        pushPlan(user, "Rücken", BENCH);
        try (Session session = session(user)) {
            session.call("get_existing_plans", "{}");
            JsonNode added = session.call("add_exercise_to_plan", "{\"planId\":\"P1\",\"name\":\"Zugturm Rudern eng\",\"muscleGroups\":[\"upper back\"],\"equipment\":\"cable\"}");
            assertThat(added.get("success").asBoolean()).as(added.toString()).isTrue();
            assertThat(added.get("createdExercise").asBoolean()).isTrue();
            assertThat(added.get("added").asString()).isEqualTo("Zugturm Rudern eng");

            JsonNode again = session.call("create_exercise", "{\"name\":\"zugturm rudern eng\",\"muscleGroups\":[\"upper_back\"]}");
            assertThat(again.get("created").asBoolean()).isFalse();
            assertThat(again.get("exerciseId").asString()).startsWith("U");

            JsonNode library = session.call("get_exercise_library", "{\"query\":\"Zugturm Rudern\"}");
            assertThat(texts(library.get("exercises"), "id")).contains(again.get("exerciseId").asString());
            assertThat(library.toString()).doesNotContain(user.ownerId().toString());
        }
        try (Session session = session(user)) {
            JsonNode created = session.call("create_exercise", "{\"name\":\"Klimmzug am Ring\",\"equipment\":\"Body-Weight\",\"tags\":[\"Ring Pull-up\"],\"description\":\"Ringe schulterbreit.\"}");
            assertThat(created.get("created").asBoolean()).as(created.toString()).isTrue();
            JsonNode found = session.call("get_exercise_library", "{\"query\":\"Ring Pull-up\"}");
            assertThat(found.get("exercises").get(0).get("trackingType").asString()).as(found.toString()).isEqualTo("reps_bodyweight");
            assertThat(session.call("create_exercise", "{}").get("error").asString()).isEqualTo("invalid_arguments");
        }
    }

    @Test
    void foreignOrUnknownIdsAreToolErrors() throws Exception {
        TestUser owner = newUser();
        UUID foreignPlan = pushPlan(owner, "Fremd", BENCH);
        TestUser user = newUser();
        pushPlan(user, "Eigen", BENCH);
        try (Session session = session(user)) {
            // Rohe UUID (fremd oder erfunden) und unbekannte Platzhalter erreichen das Werkzeug nie
            assertThat(session.call("add_exercise_to_plan", "{\"planId\":\"" + foreignPlan + "\",\"exerciseId\":\"ex-squat\"}").get("error").asString()).isEqualTo("unknown_reference");
            assertThat(session.call("add_exercise_to_plan", "{\"planId\":\"P7\",\"exerciseId\":\"ex-squat\"}").get("error").asString()).isEqualTo("unknown_reference");
            session.call("get_existing_plans", "{}");
            assertThat(session.call("add_exercise_to_plan", "{\"planId\":\"P1\",\"exerciseId\":\"ex-does-not-exist\"}").get("error").asString()).isEqualTo("unknown_reference");
            assertThat(session.call("add_exercise_to_plan", "{\"planId\":\"P1\"}").get("error").asString()).isEqualTo("invalid_arguments");
            assertThat(session.call("add_exercise_to_plan", "{\"exerciseId\":\"ex-squat\"}").get("error").asString()).isEqualTo("invalid_arguments");
            assertThat(session.call("get_gym_equipment", "{\"gym\":\"G4\"}").get("error").asString()).isEqualTo("unknown_reference");
            assertThat(session.call("get_workout_history", "[1,2]").get("error").asString()).isEqualTo("invalid_arguments");
        }
        CoachPlanService.PlanOverview untouched = tx.execute(status -> plans.overview(owner.ownerId()).getFirst());
        assertThat(untouched.exerciseIds()).containsExactly(BENCH);
    }

    @Test
    void theFixedGymListsEquipmentAndExecutableExercises() throws Exception {
        TestUser user = newUser();
        try (Session session = session(user)) {
            assertThat(session.call("get_gym_equipment", "{}").get("error").asString()).isEqualTo("no_gym");
        }
        UUID gymId = gym(user, "Eisenwerk Halle");
        Map<String, Object> preference = new LinkedHashMap<>();
        preference.put("homeGymId", gymId.toString());
        JsonNode applied = pushOperation(user, "gym-preference", user.ownerId(), "CREATE", preference);
        assertThat(applied.get("status").asString()).as(applied.toString()).isEqualTo("APPLIED");
        try (Session session = session(user)) {
            JsonNode equipment = session.call("get_gym_equipment", "{\"muscleGroup\":\"chest\"}");
            assertThat(equipment.get("gym").asString()).isEqualTo("G1");
            assertThat(equipment.get("fixedGym").asBoolean()).isTrue();
            assertThat(equipment.has("equipment")).isTrue();
            assertThat(equipment.toString()).doesNotContain(gymId.toString());
            JsonNode again = session.call("get_gym_equipment", "{\"gym\":\"G1\"}");
            assertThat(again.get("fixedGym").asBoolean()).isFalse();
        }
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    /** Ein Lauf mit den Werkzeugen, wie die Agentenschleife sie bekommt (Platzhalter hin und zurück). */
    private final class Session implements AutoCloseable {

        private final AiRun run;
        private final Map<String, ToolCallback> callbacks = new LinkedHashMap<>();

        Session(TestUser user) {
            this.run = anonymizer.begin(user.ownerId(), AiTask.CHAT);
            anonymizer.tools(run, registry.callbacks(user.ownerId(), run)).forEach(callback -> callbacks.put(callback.getToolDefinition().name(), callback));
        }

        JsonNode call(String tool, String arguments) {
            return json.readTree(callbacks.get(tool).call(arguments));
        }

        @Override
        public void close() {
            run.close();
        }
    }

    private Session session(TestUser user) {
        return new Session(user);
    }

    private static List<String> texts(JsonNode array, String field) {
        List<String> values = new ArrayList<>();
        array.forEach(item -> values.add(item.get(field).asString()));
        return values;
    }

    @Autowired
    private org.springframework.jdbc.core.JdbcTemplate jdbc;

    private int syncChanges(UUID ownerId, String entity) {
        return jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = ?", Integer.class, ownerId, entity);
    }

    private UUID pushPlan(TestUser user, String name, UUID exerciseId) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("name", name);
        patch.put("exercises", List.of(Map.of("id", UUID.randomUUID(), "exerciseId", exerciseId, "sets", List.of(Map.of("weightKg", 60, "reps", 8, "restSeconds", 90)))));
        JsonNode result = pushOperation(user, "plan", id, "CREATE", patch);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", "Halle");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        String response = mockMvc
            .perform(post("/api/gyms").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)))
            .andExpect(status().isCreated())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return UUID.fromString(json.readTree(response).get("id").asString());
    }

    private static Map<String, Object> set(double weightKg, int reps) {
        return Map.of("weightKg", weightKg, "reps", reps);
    }

    private static Map<String, Object> warmup(double weightKg, int reps) {
        return Map.of("weightKg", weightKg, "reps", reps, "setType", "warmup");
    }

    @Test
    void historyCountsOneSidedPairsAsOneSetLikeTheMetrics() throws Exception {
        TestUser user = newUser();
        Instant end = Instant.now().minus(1, ChronoUnit.DAYS).truncatedTo(ChronoUnit.SECONDS);
        pushSession(user, end, exercise(BENCH, side(20, 10, "left"), side(20, 10, "right"), side(22, 8, "left"), side(22, 8, "right")));
        try (Session session = session(user)) {
            JsonNode bench = session.call("get_workout_history", "{}").get("workouts").get(0).get("exercises").get(0);
            assertThat(bench.get("workSets").asInt()).isEqualTo(2);
            assertThat(bench.get("volumeKg").asString()).isEqualTo("752");
            assertThat(bench.get("bestSet").asString()).isEqualTo("22 kg x 8");
        }
    }

    private static Map<String, Object> side(double weightKg, int reps, String side) {
        return Map.of("weightKg", weightKg, "reps", reps, "side", side);
    }

    @SafeVarargs
    private static Map<String, Object> exercise(UUID exerciseId, Map<String, Object>... sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", exerciseId.toString());
        exercise.put("exerciseName", "Übung");
        exercise.put("trackingType", "reps_weight");
        exercise.put(
            "sets",
            List.of(sets)
                .stream()
                .map(fields -> {
                    Map<String, Object> set = new LinkedHashMap<>(fields);
                    set.put("id", UUID.randomUUID().toString());
                    return set;
                })
                .toList()
        );
        return exercise;
    }

    private void pushSession(TestUser user, Instant end, Map<String, Object> exercise) throws Exception {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planName", "Tag A");
        patch.put("startedAt", end.minusSeconds(2700).toString());
        patch.put("endedAt", end.toString());
        patch.put("exercises", List.of(exercise));
        JsonNode result = pushOperation(user, "workout-session", UUID.randomUUID(), "CREATE", patch);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
    }

    private JsonNode pushOperation(TestUser user, String entity, UUID id, String op, Map<String, Object> patch) throws Exception {
        Map<String, Object> operation = new LinkedHashMap<>();
        operation.put("idempotencyKey", UUID.randomUUID());
        operation.put("entity", entity);
        operation.put("id", id);
        operation.put("op", op);
        operation.put("patch", patch);
        operation.put("clientTs", Instant.now());
        String body = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(operation)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }
}
