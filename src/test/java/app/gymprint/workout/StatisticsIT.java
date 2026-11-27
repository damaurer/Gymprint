package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.workout.domain.WeeklyStat;
import app.gymprint.workout.repository.WeeklyStatRepository;
import app.gymprint.workout.service.WeeklyStatsJobs;
import app.gymprint.workout.service.WeeklyStatsService;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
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

/**
 * Statistik (#77): Wochenwerte stimmen sofort nach Abschluss, Korrektur und Löschen und gleichen dem Neuaufbau; Wochen in
 * der Zeitzone der Person; Endpunkte unter {@code /api/statistics}; Spiegel in der Synchronisation; Eigentümerprinzip.
 */
class StatisticsIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID SQUAT = Exercise.libraryId("ex-box-squat");

    /** Sonntag, 8.11.2026, 23:30 in Berlin; in UTC 22:30. */
    private static final Instant SUNDAY_LATE = Instant.parse("2026-11-08T22:30:00Z");
    /** Montag, 9.11.2026, 00:30 in Berlin; in UTC noch Sonntag 23:30. */
    private static final Instant MONDAY_EARLY = Instant.parse("2026-11-08T23:30:00Z");

    @Autowired
    private JsonMapper json;

    @Autowired
    private WeeklyStatRepository stats;

    @Autowired
    private WeeklyStatsService weeklyStats;

    @Autowired
    private WeeklyStatsJobs jobs;

    @Autowired
    private UserProfileService profiles;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void weeksAreCorrectRightAfterSavingCorrectingAndDeletingAndEqualARebuild() throws Exception {
        TestUser user = newUser();
        profiles.changeTimeZone(user.ownerId(), ZoneId.of("Europe/Berlin"));
        UUID late = pushSession(user, SUNDAY_LATE, exercise(BENCH, "reps_weight", set(100, 5), set(100, 5)));
        UUID early = pushSession(user, MONDAY_EARLY, exercise(SQUAT, "reps_weight", set(120, 5)));

        assertThat(weeks(user)).containsExactly(Map.entry("2026-11-02", 1), Map.entry("2026-11-09", 1));
        WeeklyStat first = stat(user, "2026-11-02");
        assertThat(first.getVolumeKg()).isEqualByComparingTo("1000.0");
        assertThat(first.getSetCount()).isEqualTo(2);
        assertThat(first.getDurationSeconds()).isEqualTo(2700);
        assertThat(first.getStrengthSeconds()).isEqualTo(2700);
        assertThat(first.getZone()).isEqualTo("Europe/Berlin");
        assertThat(first.getMuscleGroups()).contains("\"group\":\"chest\"").contains("\"sets\":2");
        assertSameAsRebuild(user);

        // Korrektur des Endes: Die Einheit von Montag früh endet jetzt am Sonntag; beide Wochen rechnen neu
        pushOperation(user, "workout-session", early, "UPDATE", Map.of("endedAt", MONDAY_EARLY.minusSeconds(2400).toString()));
        assertThat(weeks(user)).containsExactly(Map.entry("2026-11-02", 2));
        assertThat(stat(user, "2026-11-02").getVolumeKg()).isEqualByComparingTo("1600.0");
        assertSameAsRebuild(user);

        // Löschen
        pushOperation(user, "workout-session", late, "DELETE", null);
        assertThat(weeks(user)).containsExactly(Map.entry("2026-11-02", 1));
        assertThat(stat(user, "2026-11-02").getVolumeKg()).isEqualByComparingTo("600.0");
        assertSameAsRebuild(user);

        // Die Wochen gehen an die Änderungsfolge (Spiegel im Client); Geräte schreiben sie nie
        JsonNode changes = getJson(user, "/api/sync/changes?since=0");
        assertThat(changes.get("changes").valueStream().filter(change -> change.get("entity").asString().equals("weekly-stat")).count()).isPositive();
        JsonNode rejected = pushOperation(user, "weekly-stat", WeeklyStat.idOf(user.ownerId(), LocalDate.parse("2026-11-02")), "UPDATE", Map.of("sessionCount", 9));
        assertThat(rejected.get("status").asString()).isNotEqualTo("APPLIED");
    }

    @Test
    void weeksFollowTheTimeZoneOfThePerson() throws Exception {
        TestUser berlin = newUser();
        profiles.changeTimeZone(berlin.ownerId(), ZoneId.of("Europe/Berlin"));
        TestUser utc = newUser();
        for (TestUser user : List.of(berlin, utc)) {
            pushSession(user, SUNDAY_LATE, exercise(BENCH, "reps_weight", set(100, 5)));
            pushSession(user, MONDAY_EARLY, exercise(BENCH, "reps_weight", set(100, 5)));
        }
        assertThat(weeks(berlin)).containsExactly(Map.entry("2026-11-02", 1), Map.entry("2026-11-09", 1));
        assertThat(weeks(utc)).containsExactly(Map.entry("2026-11-02", 2));

        // Neue Zeitzone: Beim nächsten Lesen baut der Server alle Wochen neu auf
        profiles.changeTimeZone(utc.ownerId(), ZoneId.of("Asia/Tokyo"));
        JsonNode summary = getJson(utc, "/api/statistics?period=all");
        assertThat(summary.get("zone").asString()).isEqualTo("Asia/Tokyo");
        assertThat(weeks(utc)).containsExactly(Map.entry("2026-11-09", 2));
        assertThat(summary.get("range").get("from").asString()).isEqualTo("2026-11-09");
    }

    @Test
    void summaryHasAllPeriodsWithChangeToThePreviousPeriod() throws Exception {
        TestUser user = newUser();
        Instant now = Instant.now();
        pushSession(user, now.minusSeconds(3600), exercise(BENCH, "reps_weight", set(100, 5)));
        pushSession(user, now.minusSeconds(35L * 86400), exercise(BENCH, "reps_weight", set(90, 5)));
        pushSession(user, now.minusSeconds(36L * 86400), exercise(SQUAT, "reps_weight", set(100, 5)));

        for (String period : List.of("4w", "3m", "6m", "1y", "all")) {
            JsonNode summary = getJson(user, "/api/statistics?period=" + period);
            assertThat(summary.get("period").asString()).isEqualTo(period);
            assertThat(summary.get("weeks")).hasSize(summary.get("range").get("weeks").asInt());
            assertThat(summary.get("kpis").get("sessionCount").asInt()).isPositive();
            if (period.equals("all")) {
                assertThat(summary.get("previousRange").isNull()).isTrue();
                assertThat(summary.get("change").isNull()).isTrue();
                assertThat(summary.get("kpis").get("sessionCount").asInt()).isEqualTo(3);
            } else {
                assertThat(summary.get("previousKpis").isObject()).isTrue();
            }
        }
        JsonNode fourWeeks = getJson(user, "/api/statistics?period=4w");
        assertThat(fourWeeks.get("range").get("weeks").asInt()).isEqualTo(4);
        assertThat(fourWeeks.get("kpis").get("sessionCount").asInt()).isEqualTo(1);
        assertThat(fourWeeks.get("previousKpis").get("sessionCount").asInt()).isEqualTo(2);
        assertThat(fourWeeks.get("change").get("sessionCount").asInt()).isEqualTo(-50);
        assertThat(fourWeeks.get("muscles").get(0).get("group").asString()).isEqualTo("chest");
        assertThat(getJson(user, "/api/statistics").get("period").asString()).isEqualTo("4w");

        mockMvc
            .perform(get("/api/statistics").param("period", "2w").with(user.login()))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.validation"));
        // Eine andere Person sieht nichts davon
        assertThat(getJson(newUser(), "/api/statistics?period=all").get("kpis").get("sessionCount").asInt()).isZero();
    }

    @Test
    void progressCalendarRecordsAndNutrition() throws Exception {
        TestUser user = newUser();
        Instant now = Instant.now();
        UUID first = pushSession(user, now.minusSeconds(8L * 86400), exercise(BENCH, "reps_weight", set(80, 8), set(85, 5)));
        UUID second = pushSession(user, now.minusSeconds(86400), exercise(BENCH, "reps_weight", set(90, 5)));

        JsonNode progress = getJson(user, "/api/statistics/exercises/" + BENCH + "?period=4w");
        assertThat(progress.get("trackingTypes").get(0).asString()).isEqualTo("reps_weight");
        JsonNode points = progress.get("points");
        assertThat(points).hasSize(2);
        assertThat(points.get(0).get("sessionId").asString()).isEqualTo(first.toString());
        assertThat(points.get(0).get("values").get("heaviest_weight").decimalValue()).isEqualByComparingTo("85");
        assertThat(points.get(1).get("sessionId").asString()).isEqualTo(second.toString());
        assertThat(points.get(1).get("values").get("heaviest_weight").decimalValue()).isEqualByComparingTo("90");
        assertThat(points.get(1).get("records").valueStream().map(JsonNode::asString).toList()).contains("heaviest_weight");
        assertThat(progress.get("markers")).isEmpty();
        // Unbekannte Übung: 404; eine andere Person sieht für dieselbe Übung keine Punkte
        mockMvc.perform(get("/api/statistics/exercises/" + UUID.randomUUID()).with(user.login())).andExpect(status().isNotFound());
        assertThat(getJson(newUser(), "/api/statistics/exercises/" + BENCH).get("points")).isEmpty();

        JsonNode calendar = getJson(user, "/api/statistics/calendar?period=4w");
        assertThat(calendar.get("days")).hasSize(2);
        assertThat(calendar.get("days").get(1).get("sessionIds").get(0).asString()).isEqualTo(second.toString());

        JsonNode records = getJson(user, "/api/statistics/records?muscleGroup=chest");
        assertThat(records).isNotEmpty();
        assertThat(records.valueStream().allMatch(record -> record.get("muscleGroup").asString().equals("chest"))).isTrue();
        assertThat(getJson(user, "/api/statistics/records?muscleGroup=quads")).isEmpty();
        mockMvc.perform(get("/api/statistics/records").param("muscleGroup", "wings").with(user.login())).andExpect(status().isBadRequest());

        JsonNode nutrition = getJson(user, "/api/statistics/nutrition?period=4w");
        assertThat(nutrition.get("days")).isEmpty();
    }

    @Test
    void theBackgroundJobBuildsMissingWeeks() throws Exception {
        TestUser user = newUser();
        pushSession(user, SUNDAY_LATE, exercise(BENCH, "reps_weight", set(100, 5)));
        // Wie Einheiten von vor #77 oder nach einer neuen Regelversion
        jdbc.update("update weekly_stat set rules_version = 0 where owner_id = ?", user.ownerId());
        while (jobs.rebuildOutdated(100) > 0) {
            // bis alle Personen auf dem aktuellen Stand sind
        }
        assertThat(stats.findAllByOwnerIdOrderByWeekStartAsc(user.ownerId())).singleElement().satisfies(week -> {
            assertThat(week.getRulesVersion()).isEqualTo(app.gymprint.workout.service.StatisticsRules.RULES_VERSION);
            assertThat(week.getSessionCount()).isEqualTo(1);
        });
    }

    @Test
    void personsWithSessionsFromBeforeStatisticsGetAllWeeksOnTheirNextSessionOrRead() throws Exception {
        TestUser user = newUser();
        pushSession(user, SUNDAY_LATE, exercise(BENCH, "reps_weight", set(100, 5)));
        // Wie Einheiten von vor #77: keine Wochenwerte gespeichert
        jdbc.update("delete from weekly_stat where owner_id = ?", user.ownerId());
        // Die nächste Einheit (eine Woche später) baut alle Wochen auf, nicht nur ihre eigene
        pushSession(user, SUNDAY_LATE.plus(java.time.Duration.ofDays(7)), exercise(SQUAT, "reps_weight", set(120, 5)));
        assertThat(weeks(user)).containsExactly(Map.entry("2026-11-02", 1), Map.entry("2026-11-09", 1));

        // Ohne Schreiben baut der erste Statistikaufruf die Wochen auf
        jdbc.update("delete from weekly_stat where owner_id = ?", user.ownerId());
        JsonNode summary = getJson(user, "/api/statistics?period=all");
        assertThat(summary.get("kpis").get("sessionCount").asInt()).isEqualTo(2);
        assertThat(weeks(user)).hasSize(2);
    }

    @Test
    void requiresConsent() throws Exception {
        mockMvc.perform(get("/api/statistics").with(newUserWithoutConsent().login())).andExpect(status().isForbidden());
        mockMvc.perform(get("/api/statistics")).andExpect(status().isUnauthorized());
    }

    private void assertSameAsRebuild(TestUser user) {
        List<String> before = snapshot(user);
        tx.executeWithoutResult(status -> weeklyStats.rebuild(user.ownerId()));
        assertThat(snapshot(user)).isEqualTo(before);
    }

    private List<String> snapshot(TestUser user) {
        return jdbc.queryForList(
            "select concat_ws('|', week_start, session_count, duration_seconds, strength_seconds, interval_seconds, endurance_seconds, active_seconds, " +
                "set_count, volume_kg, distance_meters, personal_record_count, plan_fulfillment_sum, plan_fulfillment_count, muscle_groups, version) " +
                "from weekly_stat where owner_id = ? order by week_start",
            String.class,
            user.ownerId()
        );
    }

    private List<Map.Entry<String, Integer>> weeks(TestUser user) {
        return stats
            .findAllByOwnerIdOrderByWeekStartAsc(user.ownerId())
            .stream()
            .map(week -> Map.entry(week.getWeekStart().toString(), week.getSessionCount()))
            .toList();
    }

    private WeeklyStat stat(TestUser user, String weekStart) {
        return stats.findByIdAndOwnerId(WeeklyStat.idOf(user.ownerId(), LocalDate.parse(weekStart)), user.ownerId()).orElseThrow();
    }

    private static Map<String, Object> set(double weightKg, int reps) {
        return Map.of("weightKg", weightKg, "reps", reps);
    }

    @SafeVarargs
    private static Map<String, Object> exercise(UUID exerciseId, String trackingType, Map<String, Object>... sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", exerciseId.toString());
        exercise.put("exerciseName", "Übung");
        exercise.put("trackingType", trackingType);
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

    private UUID pushSession(TestUser user, Instant end, Map<String, Object> exercise) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planName", "Tag A");
        patch.put("startedAt", end.minusSeconds(2700).toString());
        patch.put("endedAt", end.toString());
        patch.put("exercises", List.of(exercise));
        JsonNode result = pushOperation(user, "workout-session", id, "CREATE", patch);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private JsonNode pushOperation(TestUser user, String entity, UUID id, String op, Map<String, Object> patch) throws Exception {
        Map<String, Object> operation = new LinkedHashMap<>();
        operation.put("idempotencyKey", UUID.randomUUID());
        operation.put("entity", entity);
        operation.put("id", id);
        operation.put("op", op);
        if (patch != null) {
            operation.put("patch", patch);
        }
        operation.put("clientTs", Instant.now());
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

    private JsonNode getJson(TestUser user, String path) throws Exception {
        return json.readTree(mockMvc.perform(get(path).with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}
