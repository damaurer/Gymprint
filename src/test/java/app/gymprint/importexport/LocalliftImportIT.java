package app.gymprint.importexport;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * LOCALlift-Umzug (#95, MIG-01 bis MIG-04, Abnahmekriterium 6, ADR 0068) mit Testdaten aus dem Export-Code von
 * LOCALlift ({@code src/test/resources/importexport/localift/generate.ts}): beide Fassungen, Bibliothek zugeordnet,
 * eigene und Platzhalter-Übungen, Pfund, eine unvollständige Einheit, Ernährung und Einstellungen.
 */
class LocalliftImportIT extends AbstractRepositoryIT {

    private static final String V1 = "/importexport/localift/localift-backup-v1.json";
    private static final String V2 = "/importexport/localift/localift-backup-v2.json";

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private UserDataRegistry registry;

    @Test
    void previewOfVersionTwoShowsAmountsAndWhatIsMissing() throws Exception {
        TestUser user = newUser();
        Map<String, Long> before = registry.count(user.ownerId());

        JsonNode preview = read(run(user, V2, "/api/account/import/preview", false, null).andExpect(status().isOk()));

        assertThat(preview.get("format").asString()).isEqualTo("localift");
        assertThat(count(preview, "plans", "created")).isEqualTo(2);
        assertThat(count(preview, "workouts", "created")).isEqualTo(4);
        // Eigene Übungen: Hüftstrecker, Brustpresse, Platzhalter (Hammer Curl und Barbell squat sind in der Bibliothek)
        assertThat(count(preview, "exercises", "created")).isEqualTo(3);
        assertThat(count(preview, "nutritionDays", "created")).isEqualTo(2);
        for (String category : List.of("plans", "workouts", "exercises", "nutritionDays", "other")) {
            assertThat(count(preview, category, "conflicts")).as(category).isZero();
        }
        JsonNode source = preview.get("source");
        assertThat(source.get("version").asInt()).isEqualTo(2);
        assertThat(source.get("missing")).isEmpty();
        assertThat(source.get("libraryExercises").asLong()).as("ex-bench, ex-row, ex-crunch, Hammer Curl, Barbell squat").isEqualTo(5);
        assertThat(source.get("weightUnit").asString()).as("aus den Einstellungen").isEqualTo("kg");
        assertThat(source.get("weightUnitQuestion").asBoolean()).as("Plan in Pfund").isTrue();
        assertThat(json.convertValue(source.get("notices"), List.class)).containsExactly("nutrition-utc-date");
        assertThat(preview.get("settingsInFile").asBoolean()).isTrue();
        assertThat(preview.get("settingsApplicable").asBoolean()).isTrue();
        assertThat(registry.count(user.ownerId())).as("Probelauf schreibt nichts").isEqualTo(before);
    }

    @Test
    void versionOneSaysThatNutritionAndSettingsAreMissing() throws Exception {
        TestUser user = newUser();

        JsonNode preview = read(run(user, V1, "/api/account/import/preview", true, null).andExpect(status().isOk()));

        assertThat(preview.get("source").get("version").asInt()).isEqualTo(1);
        assertThat(json.convertValue(preview.get("source").get("missing"), List.class)).containsExactly("settings", "nutrition");
        assertThat(preview.get("source").get("weightUnit").asString()).as("ohne Einstellungen: Pfund, weil ein Plan Pfund nennt").isEqualTo("lb");
        assertThat(preview.get("settingsInFile").asBoolean()).isFalse();
        assertThat(count(preview, "nutritionDays", "created")).isZero();
        assertThat(count(preview, "plans", "created")).isEqualTo(2);
        assertThat(count(preview, "workouts", "created")).isEqualTo(4);
    }

    @Test
    void importingTheSameBackupTwiceCreatesNoDuplicates() throws Exception {
        TestUser user = newUser();
        JsonNode first = read(run(user, V2, "/api/account/import", true, null).andExpect(status().isOk()));
        assertThat(first.get("applied").asBoolean()).isTrue();
        for (JsonNode section : first.get("sections")) {
            assertThat(section.get("conflicts").asLong()).as(section.toString()).isZero();
        }
        Map<String, Long> afterFirst = registry.count(user.ownerId());
        long changes = changes(user);

        JsonNode again = read(run(user, V2, "/api/account/import", true, null).andExpect(status().isOk()));

        for (JsonNode section : again.get("sections")) {
            assertThat(section.get("created").asLong()).as(section.toString()).isZero();
            assertThat(section.get("conflicts").asLong()).as(section.toString()).isZero();
        }
        assertThat(count(again, "plans", "existing")).isEqualTo(2);
        assertThat(count(again, "workouts", "existing")).isEqualTo(4);
        assertThat(count(again, "exercises", "existing")).isEqualTo(3);
        assertThat(count(again, "nutritionDays", "existing")).isEqualTo(2);
        assertThat(registry.count(user.ownerId())).isEqualTo(afterFirst);
        assertThat(changes(user)).as("nichts Neues für andere Geräte").isEqualTo(changes);

        // Fassung 1 derselben Daten danach: ebenfalls nichts doppelt (Pfund-Annahme nur für Sätze ohne Einheit, daher kg gewählt)
        JsonNode older = read(run(user, V1, "/api/account/import", false, "kg").andExpect(status().isOk()));
        for (JsonNode section : older.get("sections")) {
            assertThat(section.get("created").asLong()).as(section.toString()).isZero();
            assertThat(section.get("conflicts").asLong()).as(section.toString()).isZero();
        }
    }

    @Test
    void twoPeopleCanImportTheSameBackup() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        run(first, V2, "/api/account/import", false, null).andExpect(status().isOk());

        JsonNode result = read(run(second, V2, "/api/account/import", false, null).andExpect(status().isOk()));
        assertThat(count(result, "plans", "created")).isEqualTo(2);
        assertThat(count(result, "workouts", "created")).isEqualTo(4);
        assertThat(count(result, "workouts", "conflicts")).isZero();
        JsonNode again = read(run(second, V2, "/api/account/import", false, null).andExpect(status().isOk()));
        assertThat(count(again, "workouts", "existing")).isEqualTo(4);
        assertThat(count(again, "plans", "existing")).isEqualTo(2);
        // Pläne der zweiten Person zeigen auf ihre eigenen Übungen, nie auf die der ersten
        List<UUID> foreign = jdbc.queryForList(
            "select pe.exercise_id from plan_exercise pe join workout_plan p on p.id = pe.plan_id join exercise e on e.id = pe.exercise_id where p.owner_id = ? and e.owner_id is not null and e.owner_id <> ?",
            UUID.class,
            second.ownerId(),
            second.ownerId()
        );
        assertThat(foreign).isEmpty();
    }

    @Test
    void exercisesAreMatchedToTheLibraryOrBecomeOwnExercisesWithMappedMuscles() throws Exception {
        TestUser user = newUser();
        run(user, V2, "/api/account/import", false, null).andExpect(status().isOk());

        JsonNode export = exportOf(user);
        JsonNode own = export.get("sections").get("exercises").get("exercise");
        assertThat(own.findValuesAsString("nameDe")).containsExactlyInAnyOrder("Kabelzug Hüftstrecker Spezial", "Brustpresse Spezial", "Zottman-Curl Spezial");
        JsonNode hip = byName(own, "Kabelzug Hüftstrecker Spezial");
        assertThat(json.convertValue(hip.get("muscleGroups"), List.class)).as("unbekannte Werte fallen weg").containsExactly("glutes", "rear_delts");
        assertThat(hip.get("category").asString()).isEqualTo("hinge");
        assertThat(hip.get("equipment").asString()).isEqualTo("cable");
        assertThat(hip.get("descriptionDe").asString()).isEqualTo("Eigene Übung aus LOCALlift");
        JsonNode press = byName(own, "Brustpresse Spezial");
        assertThat(json.convertValue(press.get("muscleGroups"), List.class)).containsExactly("chest", "triceps");
        assertThat(press.get("category").asString()).as("aus der Muskelgruppe").isEqualTo("push");
        JsonNode placeholder = byName(own, "Zottman-Curl Spezial");
        assertThat(placeholder.get("equipment").asString()).isEqualTo("other");

        JsonNode plans = export.get("sections").get("plans").get("plan");
        JsonNode push = byName(plans, "Push Tag");
        assertThat(push.get("exercises").get(0).get("exerciseId").asString()).isEqualTo(Exercise.libraryId("ex-bench").toString());
        assertThat(push.get("exercises").get(1).get("exerciseId").asString()).isEqualTo(hip.get("id").asString());
        assertThat(json.convertValue(push.get("tags"), List.class)).as("deutsche Tags abgebildet, unbekannte fallen weg").containsExactly("strength", "upper_body", "push");
        assertThat(push.get("origin").asString()).isEqualTo("imported");
        JsonNode pull = byName(plans, "Pull Tag (lbs)");
        assertThat(pull.get("exercises").get(0).get("exerciseId").asString()).as("nach order sortiert").isEqualTo(Exercise.libraryId("ex-row").toString());
        assertThat(pull.get("exercises").get(1).get("exerciseId").asString()).isEqualTo(placeholder.get("id").asString());
        assertThat(pull.get("exercises").get(2).get("exerciseId").asString()).as("Name „Hammer Curl“ aus der Bibliothek").isNotEqualTo(placeholder.get("id").asString());
        assertThat(jdbc.queryForObject("select visibility from exercise where id = ?", String.class, UUID.fromString(pull.get("exercises").get(2).get("exerciseId").asString()))).isEqualTo("public");
        assertThat(pull.get("description").isNull()).isTrue();
        // 135 lbs → 61,2 kg
        assertThat(pull.get("exercises").get(0).get("sets").get(0).get("weightKg").decimalValue()).isEqualByComparingTo(new BigDecimal("61.2"));
        assertThat(pull.get("exercises").get(0).get("trackingType").asString()).isEqualTo("reps_weight");
    }

    @Test
    void sessionsAppearWithCorrectMetricsAndPoundsInKilograms() throws Exception {
        TestUser user = newUser();
        run(user, V2, "/api/account/import", false, null).andExpect(status().isOk());

        JsonNode sessions = exportOf(user).get("sections").get("workouts").get("session");
        assertThat(sessions).hasSize(4);
        JsonNode push = sessions.get(0);
        assertThat(push.get("planName").asString()).isEqualTo("Push Tag");
        assertThat(push.get("planId").isNull()).isFalse();
        assertThat(push.get("durationSeconds").asInt()).isEqualTo(3000);
        assertThat(push.get("setCount").asInt()).isEqualTo(4);
        // 80·8 + 80·7 + 75·10 + 20·12
        assertThat(push.get("volumeKg").decimalValue()).isEqualByComparingTo(new BigDecimal("2190"));
        assertThat(push.get("origin").asString()).isEqualTo("imported");
        assertThat(push.get("endCorrected").asBoolean()).isFalse();

        JsonNode pull = sessions.get(1);
        assertThat(pull.get("exercises").get(0).get("sets").get(0).get("weightKg").decimalValue()).as("Einheit aus der Vorlage (Pfund)").isEqualByComparingTo(new BigDecimal("61.2"));
        assertThat(pull.get("exercises").get(1).get("exerciseName").asString()).isEqualTo("Zottman-Curl Spezial");

        JsonNode incomplete = sessions.get(2);
        assertThat(incomplete.get("endedAt").asString()).as("letzter Satz").isEqualTo("2026-10-09T17:12:00Z");
        assertThat(incomplete.get("endCorrected").asBoolean()).isTrue();

        JsonNode old = sessions.get(3);
        assertThat(old.get("planId").isNull()).as("Plan in LOCALlift gelöscht").isTrue();
        assertThat(old.get("planName").asString()).isEqualTo("Alter Plan");
        JsonNode crunch = old.get("exercises").get(0);
        assertThat(crunch.get("trackingType").asString()).isEqualTo("reps_bodyweight");
        assertThat(crunch.get("sets").get(0).get("weightKg").isNull()).isTrue();
        assertThat(old.get("exercises").get(1).get("exerciseId").asString()).as("Alias „Barbell squat“").isEqualTo(Exercise.libraryId("ex-squat").toString());
        assertThat(old.get("exercises").get(1).get("sets").get(0).get("weightKg").decimalValue()).as("Einstellungen: kg").isEqualByComparingTo(new BigDecimal("100"));

        assertThat(jdbc.queryForObject("select count(*) from domain_event where owner_id = ?", Long.class, user.ownerId())).as("keine Mitteilungen").isZero();
        assertThat(jdbc.queryForObject("select count(*) from workout_session where owner_id = ? and origin <> 'imported'", Long.class, user.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select count(*) from personal_record where owner_id = ?", Long.class, user.ownerId())).isPositive();
        assertThat(jdbc.queryForObject("select count(*) from weekly_stat where owner_id = ?", Long.class, user.ownerId())).isPositive();
        mockMvc.perform(get("/api/statistics").with(user.login())).andExpect(status().isOk());
    }

    @Test
    void weightsWithoutUnitFollowTheAnswerFromThePreview() throws Exception {
        TestUser user = newUser();
        run(user, V1, "/api/account/import", false, "lb").andExpect(status().isOk());

        JsonNode old = exportOf(user).get("sections").get("workouts").get("session").get(3);
        // 100 lb → 45,4 kg (Einheit ohne Plan, Antwort „lb“)
        assertThat(old.get("exercises").get(1).get("sets").get(0).get("weightKg").decimalValue()).isEqualByComparingTo(new BigDecimal("45.4"));
        JsonNode push = exportOf(user).get("sections").get("workouts").get("session").get(0);
        assertThat(push.get("exercises").get(0).get("sets").get(0).get("weightKg").decimalValue()).as("Vorlage in kg bleibt kg").isEqualByComparingTo(new BigDecimal("80"));

        mockMvc
            .perform(request(user, V1, "/api/account/import/preview").param("weightUnit", "stone"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.import.invalidOption"));
    }

    @Test
    void settingsAndNutritionAreTakenOverFromVersionTwo() throws Exception {
        TestUser without = newUser();
        run(without, V2, "/api/account/import", false, null).andExpect(status().isOk());
        assertThat(jdbc.queryForObject("select count(*) from user_settings where owner_id = ?", Long.class, without.ownerId())).as("nur auf Wunsch").isZero();

        TestUser with = newUser();
        run(with, V2, "/api/account/import", true, null).andExpect(status().isOk());
        JsonNode sections = exportOf(with).get("sections");
        JsonNode settings = sections.get("settings").get("settings").get(0);
        assertThat(settings.get("weightUnit").asString()).isEqualTo("kg");
        assertThat(settings.get("language").asString()).isEqualTo("en");
        assertThat(settings.get("theme").asString()).isEqualTo("light");
        assertThat(settings.get("reminderEnabled").asBoolean()).isTrue();
        assertThat(settings.get("reminderTime").asString()).isEqualTo("18:30");
        // Montag, Mittwoch, Freitag
        assertThat(settings.get("reminderDays").asInt()).isEqualTo(0b10101);
        assertThat(settings.get("aiEnabled").isNull()).as("KI-Einstellungen aus LOCALlift gelten nicht").isTrue();

        JsonNode nutrition = sections.get("nutrition");
        assertThat(nutrition.get("goals").get(0).get("kcal").asInt()).isEqualTo(2600);
        assertThat(nutrition.get("day").findValuesAsString("date")).containsExactly("2026-10-05", "2026-10-06");
        assertThat(nutrition.get("day").get(0).get("waterMl").asInt()).isEqualTo(2250);
        JsonNode entries = nutrition.get("entry");
        assertThat(entries).hasSize(3);
        JsonNode lunch = byName(entries, "Hähnchen mit Reis");
        assertThat(lunch.get("meal").asString()).isEqualTo("lunch");
        assertThat(lunch.get("kcal").asInt()).isEqualTo(650);
        assertThat(lunch.get("date").asString()).isEqualTo("2026-10-05");
    }

    @Test
    void unknownOrNewerLocalliftFilesAreRejected() throws Exception {
        TestUser user = newUser();
        expect(user, "{\"format\": \"localift-backup\", \"version\": 3, \"plans\": []}", "error.import.unsupportedVersion");
        expect(user, "{\"format\": \"localift-backup\", \"version\": \"2\", \"plans\": []}", "error.import.invalid");
        expect(user, "{\"exportDate\": \"2026-11-27T10:00:00Z\", \"plans\": {}}", "error.import.invalid");
        expect(user, "{\"exportDate\": \"2026-11-27T10:00:00Z\", \"workouts\": []}", "error.import.unknownFormat");
        // Geteilter Plan aus LOCALlift (auch mit Übungen auf oberster Ebene) ist keine Sicherung
        expect(
            user,
            "{\"type\": \"localift-plan\", \"version\": 1, \"plan\": {\"name\": \"Push\", \"exercises\": []}, \"exercises\": [{\"id\": \"x\", \"name\": \"Eigene\"}]}",
            "error.import.unknownFormat"
        );
    }

    private void expect(TestUser user, String body, String errorKey) throws Exception {
        mockMvc
            .perform(post("/api/account/import/preview").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(body.getBytes(StandardCharsets.UTF_8)))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value(errorKey));
    }

    private ResultActions run(TestUser user, String resource, String path, boolean includeSettings, String weightUnit) throws Exception {
        MockHttpServletRequestBuilder request = request(user, resource, path).param("includeSettings", String.valueOf(includeSettings));
        if (weightUnit != null) {
            request.param("weightUnit", weightUnit);
        }
        return mockMvc.perform(request);
    }

    private MockHttpServletRequestBuilder request(TestUser user, String resource, String path) throws IOException {
        return post(path).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(file(resource));
    }

    private static byte[] file(String resource) throws IOException {
        try (InputStream in = LocalliftImportIT.class.getResourceAsStream(resource)) {
            return in.readAllBytes();
        }
    }

    private JsonNode exportOf(TestUser user) throws Exception {
        return json.readTree(mockMvc.perform(get("/api/account/export").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsByteArray());
    }

    private static JsonNode byName(JsonNode list, String name) {
        for (JsonNode item : list) {
            JsonNode field = item.has("nameDe") ? item.get("nameDe") : item.get("name");
            if (name.equals(field.asString())) {
                return item;
            }
        }
        throw new AssertionError("Nicht gefunden: " + name);
    }

    private static long count(JsonNode summary, String category, String kind) {
        return summary.get(category).get(kind).asLong();
    }

    private long changes(TestUser user) {
        return jdbc.queryForObject("select count(*) from sync_change where owner_id = ?", Long.class, user.ownerId());
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }
}
