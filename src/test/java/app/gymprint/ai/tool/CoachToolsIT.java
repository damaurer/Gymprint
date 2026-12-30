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
    void registryHoldsExactlyTheFourteenToolsWithoutDeletingOnesAndOnlyTheLimitedWebSearch() {
        assertThat(registry.tools().stream().map(CoachTool::name)).containsExactly(
            "get_exercise_library",
            "search_exercise_web",
            "create_exercise",
            "get_workout_history",
            "get_existing_plans",
            "generate_workout_plan",
            "add_exercise_to_plan",
            "get_nutrition_summary",
            "get_gym_equipment",
            "get_statistics",
            "get_fitness_profile",
            "get_active_program",
            "request_program_proposal",
            "adapt_today_workout"
        );
        assertThat(registry.tools()).allSatisfy(tool -> {
            assertThat(tool.name()).doesNotContain("delete", "remove", "http");
            // Nach außen geht nur die begrenzte Websuche (#102), kein allgemeiner Abruf von Adressen
            if (!tool.name().equals("search_exercise_web")) {
                assertThat(tool.name()).doesNotContain("web");
            }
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

    // --- Planerzeugung (#100) ---------------------------------------------------------------------------------------

    @Autowired
    private app.gymprint.exercise.service.ExerciseLibraryService library;

    @Autowired
    private app.gymprint.gym.service.GymExecutability executability;

    private static final String PUSH = "Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln";

    @Test
    void acceptanceCriterionThreeWithoutAModelBuildsAPlanDeterministically() throws Exception {
        TestUser user = newUser();
        JsonNode result;
        try (Session session = session(user)) {
            result = session.call("generate_workout_plan", "{\"goal\":\"" + PUSH + "\"}");
        }
        assertThat(result.get("success").asBoolean()).as(result.toString()).isTrue();
        assertThat(result.get("planId").asString()).isEqualTo("P1");
        assertThat(result.get("origin").asString()).isEqualTo("ai_plan");
        assertThat(result.get("gymChecked").asBoolean()).isFalse();
        assertThat(result.get("hint").asString()).contains("not checked against a gym");
        assertThat(result.get("exercises")).hasSize(5);
        assertThat(result.toString()).doesNotContainPattern("[0-9a-f]{8}-[0-9a-f]{4}-");
        assertAcceptance(user, result);
        assertThat(syncChanges(user.ownerId(), "plan")).isEqualTo(1);
    }

    @Autowired
    private app.gymprint.profile.service.HealthConsentService healthConsents;

    /**
     * #105: Ohne Einwilligung keine Körperdaten und Einschränkungen; mit Einwilligung nur vergröbert (Altersgruppe,
     * ganze Kilogramm, Kategorie ohne Seite und ohne Freitext). Snapshot der Daten, die an das Modell gehen.
     */
    @Test
    void theFitnessProfileSendsHealthDataOnlyWithConsentAndCoarsened() throws Exception {
        TestUser user = newUser();
        int birthYear = java.time.Year.now().getValue() - 40;
        Map<String, Object> profile = new LinkedHashMap<>();
        profile.put("mainGoal", "hypertrophy");
        profile.put("experience", "intermediate");
        profile.put("trainingYears", 2);
        profile.put("daysPerWeek", 3);
        profile.put("preferredWeekdays", 1 | 4 | 16);
        profile.put("knownMaxes", Map.of("ex-bench-press", 92.5));
        assertThat(pushOperation(user, "fitness-profile", user.ownerId(), "CREATE", profile).get("status").asString()).isEqualTo("APPLIED");
        // Ohne Einwilligung lehnt der Server Körperdaten ab
        JsonNode rejected = pushOperation(user, "fitness-profile", user.ownerId(), "UPDATE", Map.of("birthYear", birthYear));
        assertThat(rejected.get("errorKey").asString()).isEqualTo("error.profile.healthConsentRequired");
        pushOperation(user, "training-note", UUID.randomUUID(), "CREATE", Map.of("text", "Hindernislauf im Mai"));

        JsonNode without;
        try (Session session = session(user)) {
            without = session.call("get_fitness_profile", "{}");
        }
        assertThat(without.get("healthConsent").asBoolean()).isFalse();
        assertThat(without.has("health")).isFalse();
        assertThat(without.get("goal").get("main").asString()).isEqualTo("hypertrophy");
        assertThat(texts(without.get("availability").get("preferredWeekdays"), null)).containsExactly("monday", "wednesday", "friday");
        assertThat(without.get("bestLifts").get("ex-bench-press").get("knownMaxKg").asInt()).isEqualTo(93);
        assertThat(texts(without.get("notes"), null)).containsExactly("Hindernislauf im Mai");
        assertThat(texts(without.get("missing"), null)).contains("sessionMinutes").doesNotContain("goal");

        healthConsents.grant(user.ownerId(), app.gymprint.profile.domain.HealthDataConsent.CURRENT_VERSION);
        pushOperation(user, "fitness-profile", user.ownerId(), "UPDATE", Map.of("birthYear", birthYear, "heightCm", 181, "sex", "female"));
        // Das Testkonto hat keine Zeitzone, sein Tag läuft deshalb in UTC
        java.time.LocalDate today = java.time.LocalDate.now(java.time.ZoneOffset.UTC);
        UUID measurement = app.gymprint.profile.service.ProfileIds.bodyMeasurement(user.ownerId(), today.minusDays(2));
        assertThat(pushOperation(user, "body-measurement", measurement, "CREATE", Map.of("date", today.minusDays(2).toString(), "weightKg", 81.6, "bodyFatPct", 17.4)).get("status").asString()).isEqualTo("APPLIED");
        Map<String, Object> limitation = new LinkedHashMap<>();
        limitation.put("bodyAreas", List.of("knee_left", "knee_right", "lower_back"));
        limitation.put("avoidedMovements", List.of("jumping"));
        limitation.put("note", "Mein linkes Knie zwickt seit dem Unfall beim Skifahren");
        assertThat(pushOperation(user, "limitation", user.ownerId(), "CREATE", limitation).get("status").asString()).isEqualTo("APPLIED");

        JsonNode with;
        try (Session session = session(user)) {
            with = session.call("get_fitness_profile", "{}");
        }
        assertThat(with.get("healthConsent").asBoolean()).isTrue();
        JsonNode health = with.get("health");
        assertThat(json.writeValueAsString(health)).isEqualTo(
            "{\"ageGroup\":\"35–44\",\"heightCm\":181,\"bodyWeightKg\":82,\"weighed\":\"vor 2 Tagen\",\"bodyFatPercent\":17," +
                "\"restrictions\":[\"unterer Rücken eingeschränkt\",\"Knie eingeschränkt\"],\"avoidMovements\":[\"jumping\"]}"
        );
        assertThat(with.toString()).doesNotContain("Skifahren", "zwickt", String.valueOf(birthYear), "female", "81.6", "knee_left");
    }

    /** #105, FA-FIT-08: Ausgeschlossene Übungen tauchen in keinem erzeugten Plan auf. */
    @Test
    void excludedExercisesNeverAppearInAGeneratedPlan() throws Exception {
        TestUser user = newUser();
        JsonNode first;
        try (Session session = session(user)) {
            first = session.call("generate_workout_plan", "{\"goal\":\"" + PUSH + "\"}");
        }
        CoachPlanService.PlanOverview plan = tx.execute(status -> plans.overview(user.ownerId())).stream().filter(p -> p.name().equals(first.get("planName").asString())).findFirst().orElseThrow();
        List<UUID> excluded = plan.exerciseIds();
        for (UUID exerciseId : excluded) {
            JsonNode result = pushOperation(user, "exercise-preference", app.gymprint.profile.service.ProfileIds.exercisePreference(user.ownerId(), exerciseId), "CREATE", Map.of("exerciseId", exerciseId.toString(), "kind", "excluded"));
            assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        }
        JsonNode second;
        try (Session session = session(user)) {
            second = session.call("generate_workout_plan", "{\"goal\":\"" + PUSH + "\"}");
        }
        assertThat(second.get("success").asBoolean()).as(second.toString()).isTrue();
        CoachPlanService.PlanOverview again = tx.execute(status -> plans.overview(user.ownerId())).stream().filter(p -> p.name().equals(second.get("planName").asString()) && !p.id().equals(plan.id())).findFirst().orElseThrow();
        assertThat(again.exerciseIds()).isNotEmpty().doesNotContainAnyElementsOf(excluded);
    }

    /** Abnahmekriterium 3: gespeichert als „KI Plan“, 5 Übungen der Bibliothek, mit Kurzhanteln, Brust, Schultern und Trizeps. */
    private CoachPlanService.PlanOverview assertAcceptance(TestUser user, JsonNode result) {
        CoachPlanService.PlanOverview plan = tx.execute(status -> plans.overview(user.ownerId())).stream().filter(p -> p.name().equals(result.get("planName").asString())).findFirst().orElseThrow();
        assertThat(plan.origin()).isEqualTo("ai_plan");
        assertThat(plan.exerciseIds()).hasSize(5).doesNotHaveDuplicates();
        java.util.Map<UUID, app.gymprint.exercise.service.ExerciseSummaryDto> found = library.visible(plan.exerciseIds(), user.ownerId());
        assertThat(found).hasSize(5);
        assertThat(found.values()).allSatisfy(exercise -> assertThat(exercise.equipment()).isEqualTo("dumbbell"));
        List<String> primary = found.values().stream().map(exercise -> exercise.muscleGroups().getFirst()).toList();
        assertThat(primary).anyMatch(m -> m.equals("chest") || m.equals("upper_chest"));
        assertThat(primary).anyMatch(m -> m.endsWith("_delts"));
        assertThat(primary).contains("triceps");
        // Fokus Muskelaufbau: Grundübungen 6-9 Wdh. und 90-120 s, Isolation 10-12 Wdh. und 60-75 s
        for (JsonNode item : result.get("exercises")) {
            boolean compound = item.get("type").asString().equals("compound");
            assertThat(item.get("reps").asInt()).isBetween(compound ? 6 : 10, compound ? 9 : 12);
            assertThat(item.get("restSeconds").asInt()).isBetween(compound ? 90 : 60, compound ? 120 : 75);
            assertThat(item.get("sets").asInt()).isBetween(2, 5);
        }
        assertThat(result.get("exercises").get(0).get("type").asString()).as("Grundübungen zuerst").isEqualTo("compound");
        return plan;
    }

    /** Modell, das je Position die erste erlaubte Übung wählt (aus dem Schema) oder vorgegebene Antworten gibt. */
    private final class FakeModel implements ToolModel {

        final List<String> answers;
        final List<ToolModel.Structured> requests = new ArrayList<>();

        FakeModel(String... answers) {
            this.answers = new ArrayList<>(List.of(answers));
        }

        @Override
        public java.util.Optional<String> complete(ToolModel.Structured request) {
            requests.add(request);
            String next = answers.isEmpty() ? "SCHEMA" : answers.removeFirst();
            if ("FAIL".equals(next)) {
                throw new IllegalStateException("provider down");
            }
            return java.util.Optional.of("SCHEMA".equals(next) ? fromSchema(request.schema()) : next);
        }

        private String fromSchema(String schema) {
            JsonNode slots = json.readTree(schema).at("/properties/exercises/properties");
            Map<String, Object> exercises = new LinkedHashMap<>();
            for (Map.Entry<String, JsonNode> slot : slots.properties()) {
                JsonNode fields = slot.getValue().get("properties");
                exercises.put(
                    slot.getKey(),
                    Map.of(
                        "exerciseId",
                        fields.at("/exerciseId/enum").get(0).asString(),
                        "sets",
                        4,
                        "reps",
                        fields.at("/reps/minimum").asInt(),
                        "restSeconds",
                        fields.at("/restSeconds/maximum").asInt()
                    )
                );
            }
            return json.writeValueAsString(Map.of("name", "Push vom Modell", "description", "Brust, Schultern und Trizeps.", "exercises", exercises));
        }
    }

    @Test
    void theModelFillsThePlanAndASecondAttemptGetsTheProblems() throws Exception {
        TestUser user = newUser();
        FakeModel model = new FakeModel("Hier ist dein Plan ohne JSON", "SCHEMA");
        JsonNode result;
        try (Session session = new Session(user, new ToolSession(PUSH, model))) {
            result = session.call("generate_workout_plan", "{\"goal\":\"Push-Tag\"}");
        }
        assertThat(result.get("planName").asString()).as(result.toString()).isEqualTo("Push vom Modell");
        assertThat(model.requests).hasSize(2);
        ToolModel.Structured first = model.requests.getFirst();
        assertThat(first.prompt()).contains("Ziel des Nutzers: Push-Tag", "Genau 5 Übungen").doesNotContain("ungültig");
        assertThat(json.readTree(first.schema()).at("/properties/exercises/required")).hasSize(5);
        assertThat(first.format()).contains("Antworte NUR mit JSON");
        assertThat(model.requests.get(1).prompt()).contains("Deine vorige Antwort war ungültig: no JSON object");
        // „Kurzhanteln“ stand nur in der Originalnachricht
        assertAcceptance(user, result);
        assertThat(result.get("exercises").get(0).get("sets").asInt()).isEqualTo(4);
    }

    @Test
    void twoInvalidAnswersOrAFailingModelGiveADeterministicPlan() throws Exception {
        TestUser user = newUser();
        FakeModel invalid = new FakeModel("{\"name\":\"Nur Name\",\"exercises\":[{\"exerciseId\":\"ex-erfunden\"}]}", "{}");
        JsonNode result;
        try (Session session = new Session(user, new ToolSession(PUSH, invalid))) {
            result = session.call("generate_workout_plan", "{\"goal\":\"" + PUSH + "\"}");
        }
        assertThat(invalid.requests).hasSize(2);
        assertThat(result.get("planName").asString()).as("Name des Modells bleibt").isEqualTo("Nur Name");
        assertAcceptance(user, result);

        TestUser other = newUser();
        FakeModel failing = new FakeModel("FAIL");
        try (Session session = new Session(other, new ToolSession(PUSH, failing))) {
            result = session.call("generate_workout_plan", "{\"goal\":\"" + PUSH + "\"}");
        }
        assertThat(failing.requests).hasSize(1);
        assertThat(result.get("planName").asString()).isEqualTo("KI-Plan: Brust, Schultern, Trizeps");
        assertAcceptance(other, result);
    }

    @Test
    void withAFixedGymThePlanHoldsOnlyExercisesThatCanBeDoneThere() throws Exception {
        TestUser user = newUser();
        UUID gymId = gym(user, "Kellerstudio Halle");
        Map<String, Object> preference = new LinkedHashMap<>();
        preference.put("homeGymId", gymId.toString());
        assertThat(pushOperation(user, "gym-preference", user.ownerId(), "CREATE", preference).get("status").asString()).isEqualTo("APPLIED");
        executability.recalculate(gymId, true);
        java.util.Set<UUID> executable = new java.util.HashSet<>(
            executability.executable(user.ownerId(), gymId).exercises().stream().map(app.gymprint.gym.service.GymExecutability.ExecutableDto::exerciseId).toList()
        );
        JsonNode result;
        try (Session session = session(user)) {
            result = session.call("generate_workout_plan", "{\"goal\":\"Ganzkörper für Anfänger\",\"exerciseCount\":4}");
            assertThat(result.get("success").asBoolean()).as(result.toString()).isTrue();
            assertThat(session.call("generate_workout_plan", "{\"goal\":\"Push\",\"gym\":\"G9\"}").get("error").asString()).isEqualTo("unknown_reference");
        }
        assertThat(result.get("gymChecked").asBoolean()).isTrue();
        assertThat(result.has("hint")).isFalse();
        CoachPlanService.PlanOverview plan = tx.execute(status -> plans.overview(user.ownerId())).getFirst();
        assertThat(plan.exerciseIds()).hasSize(4).allSatisfy(id -> assertThat(executable).contains(id));
        assertThat(executable).isNotEmpty();
    }

    @Autowired
    private app.gymprint.ai.repository.AiModelConfigRepository aiConfigs;

    @Autowired
    private app.gymprint.ai.repository.AiPlatformSettingRepository aiPlatform;

    /** #107: Ohne Trainer kein Vorschlag; ein fremdes Gym ist ein unbekannter Verweis. Den Lauf prüft {@code ProgramProposalIT}. */
    @Test
    void aProgramProposalNeedsTheCoachAndKnownReferences() throws Exception {
        app.gymprint.ai.AiTestSupport.reset(tx, aiConfigs, aiPlatform);
        TestUser user = newUser();
        try (Session session = session(user)) {
            JsonNode result = session.call("request_program_proposal", "{\"wish\":\"Mehr Beine\"}");
            assertThat(result.get("error").asString()).as(result.toString()).isEqualTo("unavailable");
            assertThat(session.call("request_program_proposal", "{\"gym\":\"G9\"}").has("error")).isTrue();
        }
        assertThat(jdbc.queryForObject("select count(*) from plan_proposal where owner_id = ?", Integer.class, user.ownerId())).isZero();
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    /** Ein Lauf mit den Werkzeugen, wie die Agentenschleife sie bekommt (Platzhalter hin und zurück). */
    private final class Session implements AutoCloseable {

        private final AiRun run;
        private final Map<String, ToolCallback> callbacks = new LinkedHashMap<>();

        Session(TestUser user) {
            this(user, ToolSession.NONE);
        }

        Session(TestUser user, ToolSession toolSession) {
            this.run = anonymizer.begin(user.ownerId(), AiTask.CHAT);
            anonymizer.tools(run, registry.callbacks(user.ownerId(), run, toolSession)).forEach(callback -> callbacks.put(callback.getToolDefinition().name(), callback));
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
        array.forEach(item -> values.add(field == null ? item.asString() : item.get(field).asString()));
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
