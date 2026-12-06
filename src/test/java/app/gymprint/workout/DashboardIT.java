package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** {@code GET /api/dashboard} (#76): Kennzahlen aus den Einheiten der Person, Zeitzone, Eigentümerprinzip. */
class DashboardIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID TREADMILL = Exercise.libraryId("ex-assault-bike");

    @Autowired
    private JsonMapper json;

    @Test
    void summarizesTheWeekStreakAndLastSessions() throws Exception {
        TestUser user = newUser();
        Instant end = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(60);
        UUID older = pushSession(user, end.minus(1, ChronoUnit.HOURS), "Ausdauer", exercise(TREADMILL, "endurance", Map.of("durationSeconds", 1200, "distanceMeters", 4200.5)));
        UUID newer = pushSession(user, end, "Tag A", exercise(BENCH, "reps_weight", Map.of("weightKg", 100, "reps", 5), Map.of("weightKg", 100.5, "reps", 5)));
        for (int i = 0; i < 3; i++) {
            pushSession(user, end.minus(30 + i, ChronoUnit.DAYS), "Alt " + i, exercise(BENCH, "reps_weight", Map.of("weightKg", 50, "reps", 5)));
        }

        JsonNode dashboard = getJson(user, "/api/dashboard?zone=UTC");
        assertThat(dashboard.get("zone").asString()).isEqualTo("UTC");
        assertThat(dashboard.get("weekStart").asInt()).isEqualTo(1);
        assertThat(dashboard.get("today").asString()).isEqualTo(Instant.now().atZone(ZoneOffset.UTC).toLocalDate().toString());
        assertThat(dashboard.get("days")).hasSize(7);
        assertThat(dashboard.get("streak").get("weeks").asInt()).isPositive();
        assertThat(dashboard.get("streak").get("weeklyTarget").asInt()).isEqualTo(1);
        // Die beiden Einheiten von eben liegen (außer kurz nach Mitternacht am Wochenbeginn) in dieser Woche
        JsonNode week = dashboard.get("week").get("totals");
        if (week.get("sessionCount").asInt() == 2) {
            assertThat(week.get("volumeKg").decimalValue()).isEqualByComparingTo("1002.5");
            assertThat(week.get("distanceMeters").decimalValue()).isEqualByComparingTo("4200.5");
            assertThat(week.get("setCount").asInt()).isEqualTo(3);
        }
        JsonNode recent = dashboard.get("recent");
        assertThat(recent).hasSize(3);
        assertThat(recent.get(0).get("id").asString()).isEqualTo(newer.toString());
        assertThat(recent.get(0).get("planName").asString()).isEqualTo("Tag A");
        assertThat(recent.get(1).get("id").asString()).isEqualTo(older.toString());
        assertThat(dashboard.get("nextDue").isNull()).isTrue();
        assertThat(dashboard.get("empty").asBoolean()).isFalse();

        // Eigentümerprinzip: Eine andere Person sieht nichts davon
        JsonNode other = getJson(newUser(), "/api/dashboard");
        assertThat(other.get("recent")).isEmpty();
        assertThat(other.get("week").get("totals").get("sessionCount").asInt()).isZero();
        assertThat(other.get("streak").get("weeks").asInt()).isZero();
        // Neues Konto ohne Einheit, Plan und laufendes Training: Leerzustand schon vor der Erstbefüllung (#280)
        assertThat(other.get("empty").asBoolean()).isTrue();
    }

    @Test
    void rejectsAnUnknownTimeZone() throws Exception {
        mockMvc
            .perform(get("/api/dashboard").param("zone", "Mars/Olympus").with(newUser().login()))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.account.invalidTimeZone"));
    }

    @Test
    void requiresConsent() throws Exception {
        mockMvc.perform(get("/api/dashboard").with(newUserWithoutConsent().login())).andExpect(status().isForbidden());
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

    private UUID pushSession(TestUser user, Instant end, String planName, Map<String, Object> exercise) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planName", planName);
        patch.put("startedAt", end.minusSeconds(2700).toString());
        patch.put("endedAt", end.toString());
        patch.put("exercises", List.of(exercise));
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "workout-session");
        op.put("id", id);
        op.put("op", "CREATE");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        String body = mockMvc
            .perform(
                post("/api/sync/push")
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("operations", List.of(op))))
            )
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(json.readTree(body).get("results").get(0).get("status").asString()).as(body).isEqualTo("APPLIED");
        return id;
    }

    private JsonNode getJson(TestUser user, String path) throws Exception {
        return json.readTree(mockMvc.perform(get(path).with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}
