package app.gymprint.importexport;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataExport;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Import einer Gymprint-Sicherung (#94, FA-SET-07, ADR 0067): Vorschau ohne Schreiben, Rundreise, keine Duplikate,
 * fremde UUIDs werden ersetzt (Verweise folgen), keine Ereignisse, Statistik aktuell, Einstellungen nur auf Wunsch,
 * ungültige Dateien mit verständlichem Fehler.
 */
class ImportIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID ROW = Exercise.libraryId("ex-row");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private UserDataRegistry registry;

    /** Daten einer Person über die Warteschlange, wie von einem Gerät. */
    private record Fixture(TestUser user, UUID exercise, UUID plan, UUID session, UUID homegym) {}

    @Test
    void previewWritesNothingAndNamesWhatIsNotTransferred() throws Exception {
        Fixture source = fixture();
        byte[] file = export(source.user());
        TestUser target = newUser();
        Map<String, Long> before = registry.count(target.ownerId());

        JsonNode preview = read(importFile(target, file, "/api/account/import/preview", false).andExpect(status().isOk()));

        assertThat(preview.get("format").asString()).isEqualTo("gymprint");
        assertThat(preview.get("applied").asBoolean()).isFalse();
        assertThat(count(preview, "plans", "created")).isEqualTo(1);
        assertThat(count(preview, "workouts", "created")).isEqualTo(1);
        assertThat(count(preview, "exercises", "created")).isEqualTo(1);
        assertThat(count(preview, "nutritionDays", "created")).isEqualTo(2);
        // Ziele, Einträge, Homegym mit Gerät, Vorlieben
        assertThat(count(preview, "other", "created")).isGreaterThanOrEqualTo(4);
        assertThat(count(preview, "workouts", "conflicts")).as("Einheit verweist auf die eigene Übung und den Plan aus derselben Datei").isZero();
        assertThat(preview.get("consents").asLong()).isEqualTo(1);
        assertThat(preview.get("settingsInFile").asBoolean()).isTrue();
        assertThat(preview.get("settingsIncluded").asBoolean()).isFalse();
        assertThat(preview.get("settingsApplicable").asBoolean()).as("target hat noch keine Einstellungen").isTrue();
        assertThat(preview.get("sections").findValuesAsString("section")).as("ohne Wunsch nicht gezählt").doesNotContain("settings");
        assertThat(registry.count(target.ownerId())).as("Probelauf schreibt nichts").isEqualTo(before);
    }

    @Test
    void exportImportIntoAnEmptyAccountAndExportAgainYieldTheSameData() throws Exception {
        Fixture source = fixture();
        byte[] first = export(source.user());
        // Kontowechsel: das alte Konto gibt es nicht mehr, die IDs sind frei
        registry.deleteAll(source.user().ownerId());
        TestUser target = newUser();

        JsonNode result = read(importFile(target, first, "/api/account/import", true).andExpect(status().isOk()));
        assertThat(result.get("applied").asBoolean()).isTrue();
        for (JsonNode section : result.get("sections")) {
            assertThat(section.get("conflicts").asLong()).as(section.toString()).isZero();
        }
        byte[] second = export(target);

        JsonNode a = comparable(json.readTree(first));
        JsonNode b = comparable(json.readTree(second));
        assertThat(b).isEqualTo(a);
        // Homegym mit Gerät neu angelegt (die alte ID bleibt am gelöschten Homegym)
        JsonNode gyms = json.readTree(second).get("sections").get("gyms");
        assertThat(gyms.get("homegym")).singleElement().satisfies(gym -> assertThat(gym.get("name").asString()).startsWith("Keller"));
        assertThat(gyms.get("homegymEquipment")).hasSize(1);
        assertThat(gyms.get("gymPreference").get(0).get("favorites").get(0).asString()).isEqualTo(gyms.get("homegym").get(0).get("id").asString());
    }

    @Test
    void aSecondImportOfTheSameFileCreatesNoDuplicates() throws Exception {
        Fixture source = fixture();
        byte[] file = export(source.user());
        TestUser target = newUser();
        importFile(target, file, "/api/account/import", true).andExpect(status().isOk());
        Map<String, Long> afterFirst = registry.count(target.ownerId());
        long changes = changes(target);

        JsonNode again = read(importFile(target, file, "/api/account/import", true).andExpect(status().isOk()));

        for (JsonNode section : again.get("sections")) {
            assertThat(section.get("created").asLong()).as(section.toString()).isZero();
        }
        assertThat(count(again, "plans", "existing")).isEqualTo(1);
        assertThat(count(again, "workouts", "existing")).isEqualTo(1);
        assertThat(count(again, "exercises", "existing")).isEqualTo(1);
        assertThat(count(again, "nutritionDays", "existing")).isEqualTo(2);
        assertThat(registry.count(target.ownerId())).isEqualTo(afterFirst);
        assertThat(changes(target)).as("nichts Neues für andere Geräte").isEqualTo(changes);

        // Auch die eigene Sicherung zurück ins eigene Konto: alles schon vorhanden
        JsonNode own = read(importFile(source.user(), file, "/api/account/import", true).andExpect(status().isOk()));
        for (JsonNode section : own.get("sections")) {
            assertThat(section.get("created").asLong()).as(section.toString()).isZero();
            assertThat(section.get("conflicts").asLong()).as(section.toString()).isZero();
        }
    }

    @Test
    void sessionsWhosePlanOrGymCannotBeReferencedAreNotReportedAsDifferentOnTheSecondImport() throws Exception {
        Fixture source = fixture();
        // Gelöschter Plan bzw. ein Gym, das die Person nicht lesen kann (z. B. Homegym nach Ende der Mitnutzung)
        ObjectNode export = (ObjectNode) json.readTree(export(source.user()));
        ObjectNode session = (ObjectNode) export.get("sections").get("workouts").get("session").get(0);
        session.put("planId", UUID.randomUUID().toString());
        session.put("gymId", UUID.randomUUID().toString());
        byte[] file = json.writeValueAsBytes(export);
        TestUser target = newUser();
        importFile(target, file, "/api/account/import", false).andExpect(status().isOk());

        JsonNode again = read(importFile(target, file, "/api/account/import/preview", false).andExpect(status().isOk()));

        assertThat(count(again, "workouts", "existing")).isEqualTo(1);
        assertThat(count(again, "workouts", "conflicts")).isZero();
    }

    @Test
    void foreignIdsAreReplacedAndReferencesFollowTheReplacement() throws Exception {
        Fixture source = fixture();
        byte[] file = export(source.user());
        TestUser target = newUser();

        importFile(target, file, "/api/account/import", false).andExpect(status().isOk());

        JsonNode sections = json.readTree(export(target)).get("sections");
        UUID exercise = UUID.fromString(sections.get("exercises").get("exercise").get(0).get("id").asString());
        UUID plan = UUID.fromString(sections.get("plans").get("plan").get(0).get("id").asString());
        JsonNode session = sections.get("workouts").get("session").get(0);
        assertThat(exercise).isNotEqualTo(source.exercise());
        assertThat(plan).isNotEqualTo(source.plan());
        assertThat(UUID.fromString(session.get("id").asString())).isNotEqualTo(source.session());
        assertThat(session.get("origin").asString()).isEqualTo("imported");
        // Plan und Einheit zeigen auf die Kopien der Person, nie auf die Daten von source
        assertThat(sections.get("plans").get("plan").get(0).get("exercises").get(1).get("exerciseId").asString()).isEqualTo(exercise.toString());
        assertThat(session.get("planId").asString()).isEqualTo(plan.toString());
        assertThat(session.get("exercises").get(1).get("exerciseId").asString()).isEqualTo(exercise.toString());
        UUID homegym = UUID.fromString(sections.get("gyms").get("homegym").get(0).get("id").asString());
        assertThat(homegym).isNotEqualTo(source.homegym());
        assertThat(session.get("gymId").asString()).isEqualTo(homegym.toString());
        assertThat(jdbc.queryForObject("select home_owner_id from gym where id = ?", UUID.class, homegym)).isEqualTo(target.ownerId());
        // Der Eigentümer kommt aus der Anmeldung; source bleibt unverändert
        assertThat(jdbc.queryForObject("select owner_id from workout_plan where id = ?", UUID.class, source.plan())).isEqualTo(source.user().ownerId());
        assertThat(jdbc.queryForObject("select count(*) from workout_session where owner_id = ?", Long.class, source.user().ownerId())).isOne();
        // Genau eine eigene Übung: die Kopie
        assertThat(jdbc.queryForObject("select count(*) from exercise where owner_id = ?", Long.class, target.ownerId())).isOne();
    }

    @Test
    void importedSessionsRaiseNoEventsAndStatisticsAreRecalculated() throws Exception {
        Fixture source = fixture();
        byte[] file = export(source.user());
        TestUser target = newUser();

        importFile(target, file, "/api/account/import", false).andExpect(status().isOk());

        assertThat(jdbc.queryForObject("select count(*) from domain_event where owner_id = ?", Long.class, target.ownerId())).as("keine Mitteilungen").isZero();
        assertThat(jdbc.queryForObject("select origin from workout_session where owner_id = ?", String.class, target.ownerId())).isEqualTo("imported");
        assertThat(jdbc.queryForObject("select count(*) from personal_record where owner_id = ?", Long.class, target.ownerId())).isPositive();
        assertThat(jdbc.queryForObject("select count(*) from weekly_stat where owner_id = ?", Long.class, target.ownerId())).isPositive();
        assertThat(jdbc.queryForObject("select count(*) from consent_record where owner_id = ?", Long.class, target.ownerId())).as("nur die eigene").isOne();
    }

    @Test
    void settingsAreOnlyTakenOverOnRequest() throws Exception {
        Fixture source = fixture();
        byte[] file = export(source.user());
        TestUser without = newUser();
        TestUser with = newUser();

        JsonNode skipped = read(importFile(without, file, "/api/account/import", false).andExpect(status().isOk()));
        importFile(with, file, "/api/account/import", true).andExpect(status().isOk());

        assertThat(skipped.get("sections").findValuesAsString("section")).doesNotContain("settings");
        assertThat(jdbc.queryForObject("select count(*) from user_settings where owner_id = ?", Long.class, without.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select theme from user_settings where owner_id = ?", String.class, with.ownerId())).isEqualTo("dark");
        // Wer schon Einstellungen hat, bekommt keine aus der Datei; die Vorschau sagt das vorher
        JsonNode again = read(importFile(with, file, "/api/account/import/preview", false).andExpect(status().isOk()));
        assertThat(again.get("settingsInFile").asBoolean()).isTrue();
        assertThat(again.get("settingsApplicable").asBoolean()).isFalse();
    }

    @Test
    void invalidFilesAreRejectedWithAnUnderstandableError() throws Exception {
        TestUser user = newUser();
        expectError(user, "kein json".getBytes(StandardCharsets.UTF_8), 400, "error.import.invalid");
        expectError(user, new byte[0], 400, "error.import.invalid");
        expectError(user, "{\"foo\": 1}".getBytes(StandardCharsets.UTF_8), 400, "error.import.unknownFormat");
        expectError(user, file(UserDataExport.SCHEMA_VERSION + 1, "{}"), 400, "error.import.unsupportedVersion");
        expectError(user, file(0, "{}"), 400, "error.import.invalid");
        expectError(user, file(1, "{\"plans\": {\"plan\": [\"kein Objekt\"]}}"), 400, "error.import.invalid");
        expectError(user, file(1, "{\"plans\": {\"plan\": [{\"id\": \"keine-uuid\"}]}}"), 400, "error.import.invalid");
        // Größer als gymprint.import.max-size (Tests: 5 MB)
        byte[] large = new byte[5 * 1024 * 1024 + 1];
        java.util.Arrays.fill(large, (byte) ' ');
        expectError(user, large, 413, "error.import.tooLarge");
        assertThat(registry.count(user.ownerId()).get("plans")).isZero();
    }

    @Test
    void importRequiresConsentAndSignIn() throws Exception {
        TestUser withoutConsent = newUserWithoutConsent();
        mockMvc
            .perform(post("/api/account/import/preview").with(withoutConsent.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(file(1, "{}")))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.privacy.consentRequired"));
        mockMvc.perform(post("/api/account/import/preview").with(csrf()).contentType(MediaType.APPLICATION_JSON).content(file(1, "{}"))).andExpect(status().isUnauthorized());
    }

    @Test
    void fiveYearsOfTrainingImportInReasonableTime() throws Exception {
        TestUser target = newUser();
        // Drei Einheiten je Woche über fünf Jahre, je vier Übungen mit vier Sätzen
        ArrayNode sessions = json.createArrayNode();
        Instant start = Instant.parse("2021-01-04T17:00:00Z");
        for (int i = 0; i < 5 * 52 * 3; i++) {
            Instant begin = start.plus(i * 56L, ChronoUnit.HOURS);
            ObjectNode session = json.createObjectNode();
            session.put("id", UUID.randomUUID().toString());
            session.put("startedAt", begin.toString());
            session.put("endedAt", begin.plusSeconds(3600).toString());
            ArrayNode exercises = session.putArray("exercises");
            for (UUID exercise : List.of(BENCH, ROW, Exercise.libraryId("ex-squat"), Exercise.libraryId("ex-deadlift"))) {
                ObjectNode item = exercises.addObject();
                item.put("id", UUID.randomUUID().toString());
                item.put("exerciseId", exercise.toString());
                item.put("exerciseName", "Übung");
                item.put("trackingType", "reps_weight");
                ArrayNode sets = item.putArray("sets");
                for (int s = 0; s < 4; s++) {
                    ObjectNode set = sets.addObject();
                    set.put("id", UUID.randomUUID().toString());
                    set.put("weightKg", 40 + (i % 40));
                    set.put("reps", 8);
                }
            }
            sessions.add(session);
        }
        byte[] file = file(1, "{\"workouts\": {\"session\": " + json.writeValueAsString(sessions) + "}}");

        long begin = System.nanoTime();
        JsonNode result = read(importFile(target, file, "/api/account/import", false).andExpect(status().isOk()));
        long seconds = (System.nanoTime() - begin) / 1_000_000_000;

        assertThat(count(result, "workouts", "created")).isEqualTo(sessions.size());
        assertThat(seconds).as("Import von %d Einheiten", sessions.size()).isLessThan(120);
    }

    private Fixture fixture() throws Exception {
        TestUser user = newUser();
        UUID exercise = UUID.randomUUID();
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("nameDe", "Eigene Übung " + exercise);
        fields.put("nameEn", "Own exercise " + exercise);
        fields.put("category", "pull");
        fields.put("movementPattern", "horizontal_pull");
        fields.put("equipment", "cable");
        fields.put("muscleGroups", List.of("upper_back"));
        fields.put("defaultTrackingType", "reps_weight");
        fields.put("trackingTypes", List.of("reps_weight"));
        fields.put("unilateral", false);
        applied(push(user, op("exercise", exercise, "CREATE", fields)));

        UUID homegym = UUID.randomUUID();
        applied(push(user, op("gym", homegym, "COMMUNITY", Map.of("kind", "home", "name", "Keller " + word(), "timeZone", "Europe/Berlin"))));
        Map<String, Object> model = new LinkedHashMap<>();
        model.put("name", "Rudergerät " + word());
        model.put("typeId", "eq-machine");
        model.put("exerciseIds", List.of(ROW));
        UUID modelId = UUID.fromString(read(perform(user, post("/api/equipment-models"), model).andExpect(status().isCreated())).get("model").get("id").asString());
        perform(user, post("/api/gyms/" + homegym + "/equipment"), Map.of("modelId", modelId)).andExpect(status().isCreated());
        applied(push(user, op("gym-preference", user.ownerId(), "CREATE", Map.of("favorites", List.of(homegym.toString())))));

        UUID plan = UUID.randomUUID();
        List<Map<String, Object>> planExercises = List.of(
            Map.of("id", UUID.randomUUID(), "exerciseId", BENCH, "sets", List.of(Map.of("weightKg", 60, "reps", 8))),
            Map.of("id", UUID.randomUUID(), "exerciseId", exercise, "sets", List.of(Map.of("weightKg", 30, "reps", 12)))
        );
        applied(push(user, op("plan", plan, "CREATE", Map.of("name", "Oberkörper", "exercises", planExercises))));

        UUID session = UUID.randomUUID();
        Instant begin = Instant.now().truncatedTo(ChronoUnit.SECONDS).minus(2, ChronoUnit.DAYS);
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planId", plan.toString());
        patch.put("planName", "Oberkörper");
        patch.put("startedAt", begin.toString());
        patch.put("endedAt", begin.plusSeconds(2700).toString());
        patch.put("gymId", homegym.toString());
        patch.put("gymSource", "chosen");
        patch.put("exercises", List.of(sessionExercise(BENCH, 80, 8), sessionExercise(exercise, 35, 10)));
        applied(push(user, op("workout-session", session, "CREATE", patch)));

        applied(push(user, op("nutrition-goals", user.ownerId(), "CREATE", Map.of("kcal", 2500, "proteinG", 160, "carbsG", 280, "fatG", 80, "waterMl", 3000))));
        String today = java.time.LocalDate.now(java.time.ZoneOffset.UTC).toString();
        String yesterday = java.time.LocalDate.now(java.time.ZoneOffset.UTC).minusDays(1).toString();
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("date", yesterday);
        entry.put("name", "Haferflocken");
        entry.put("kcal", 520);
        entry.put("proteinG", 32);
        entry.put("carbsG", 60);
        entry.put("fatG", 9);
        entry.put("meal", "breakfast");
        entry.put("eatenAt", Instant.now().minus(1, ChronoUnit.DAYS).toString());
        entry.put("favorite", false);
        applied(push(user, op("food-entry", UUID.randomUUID(), "CREATE", entry)));
        applied(push(user, op("nutrition-day", app.gymprint.nutrition.service.NutritionIds.day(user.ownerId(), java.time.LocalDate.parse(today)), "CREATE", Map.of("date", today, "waterDeltaMl", 500))));
        applied(push(user, op("settings", user.ownerId(), "CREATE", Map.of("theme", "dark"))));
        return new Fixture(user, exercise, plan, session, homegym);
    }

    private static Map<String, Object> sessionExercise(UUID exerciseId, int weight, int reps) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", exerciseId.toString());
        exercise.put("exerciseName", "Übung");
        exercise.put("trackingType", "reps_weight");
        exercise.put("sets", List.of(Map.of("id", UUID.randomUUID().toString(), "weightKg", weight, "reps", reps)));
        return exercise;
    }

    /**
     * Für den Vergleich zweier Exporte: ohne Zeitpunkt des Exports, Profil, Einwilligungen und Einladungen (gehören zum
     * Konto, nicht zur Sicherung), Gyms (Homegym bekommt eine neue ID, siehe Test), Herkunft der Einheit und IDs der
     * neu berechneten Bestwerte und Wochenwerte.
     */
    private JsonNode comparable(JsonNode export) {
        ObjectNode copy = (ObjectNode) export.deepCopy();
        copy.remove("exportedAt");
        ObjectNode sections = (ObjectNode) copy.get("sections");
        sections.remove(List.of("profile", "consent", "invitations", "gyms"));
        if (sections.get("workouts") instanceof ObjectNode workouts) {
            for (String type : List.of("session", "personalRecord", "weeklyStat")) {
                if (workouts.get(type) != null) {
                    for (JsonNode record : workouts.get(type)) {
                        ObjectNode object = (ObjectNode) record;
                        object.remove("origin");
                        object.remove("gymId");
                        if (!type.equals("session")) {
                            object.remove("id");
                        }
                    }
                }
            }
        }
        return copy;
    }

    private long count(JsonNode summary, String category, String kind) {
        return summary.get(category).get(kind).asLong();
    }

    private long changes(TestUser user) {
        return jdbc.queryForObject("select count(*) from sync_change where owner_id = ?", Long.class, user.ownerId());
    }

    private byte[] file(int version, String sections) {
        return ("{\"format\": \"gymprint-export\", \"schemaVersion\": " + version + ", \"exportedAt\": \"2026-11-27T10:00:00Z\", \"sections\": " + sections + "}").getBytes(
            StandardCharsets.UTF_8
        );
    }

    private void expectError(TestUser user, byte[] body, int status, String errorKey) throws Exception {
        mockMvc
            .perform(post("/api/account/import/preview").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(body))
            .andExpect(status().is(status))
            .andExpect(jsonPath("$.errorKey").value(errorKey));
    }

    private ResultActions importFile(TestUser user, byte[] file, String path, boolean includeSettings) throws Exception {
        return mockMvc.perform(
            post(path).param("includeSettings", String.valueOf(includeSettings)).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(file)
        );
    }

    private byte[] export(TestUser user) throws Exception {
        return mockMvc.perform(get("/api/account/export").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsByteArray();
    }

    private static void applied(JsonNode result) {
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        return read(perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation))).andExpect(status().isOk())).get("results").get(0);
    }

    private ResultActions perform(TestUser user, org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(user.login()).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        return op;
    }

    private static String word() {
        StringBuilder word = new StringBuilder();
        for (int i = 0; i < 8; i++) {
            word.append((char) ('a' + ThreadLocalRandom.current().nextInt(26)));
        }
        return word.toString();
    }
}
