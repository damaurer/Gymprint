package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.workout.repository.WeeklyStatRepository;
import app.gymprint.workout.service.WeeklyStatsService;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Lasttest der Statistik (#77, TNFA-02): Abfragen über „gesamt“ antworten bei fünf Jahren Testdaten (vier Einheiten je
 * Woche mit je fünf Übungen und vier Sätzen) in unter 200 ms. Gemessen wird der Median aus mehreren Aufrufen nach dem
 * Aufwärmen, über den ganzen Weg durch MockMvc.
 */
class StatisticsLoadIT extends AbstractRepositoryIT {

    private static final long BUDGET_MS = 200;
    private static final int YEARS = 5;
    private static final int SESSIONS_PER_WEEK = 4;
    private static final List<UUID> EXERCISES = List.of(
        Exercise.libraryId("ex-bench-press"),
        Exercise.libraryId("ex-box-squat"),
        Exercise.libraryId("ex-dragon-squat"),
        Exercise.libraryId("ex-box-squat-with-chains"),
        Exercise.libraryId("ex-box-squat-with-bands")
    );

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private WeeklyStatsService weeklyStats;

    @Autowired
    private WeeklyStatRepository stats;

    @Autowired
    private JsonMapper json;

    @Test
    void queriesOverAllTimeAnswerWithinTheBudget() throws Exception {
        TestUser user = newUser();
        int sessions = insertFiveYears(user.ownerId());
        tx.executeWithoutResult(status -> weeklyStats.rebuild(user.ownerId()));
        assertThat(stats.countByOwnerId(user.ownerId())).isGreaterThan(250);

        JsonNode summary = read(user, "/api/statistics?period=all");
        assertThat(summary.get("kpis").get("sessionCount").asInt()).isEqualTo(sessions);
        assertThat(read(user, "/api/statistics/exercises/" + EXERCISES.getFirst() + "?period=all").get("points")).hasSize(sessions);

        for (String path : List.of(
            "/api/statistics?period=all",
            "/api/statistics/calendar?period=all",
            "/api/statistics/exercises/" + EXERCISES.getFirst() + "?period=all",
            "/api/statistics/records"
        )) {
            assertThat(medianMillis(user, path)).as(path).isLessThan(BUDGET_MS);
        }
    }

    private long medianMillis(TestUser user, String path) throws Exception {
        for (int i = 0; i < 3; i++) {
            read(user, path);
        }
        long[] times = new long[7];
        for (int i = 0; i < times.length; i++) {
            long start = System.nanoTime();
            read(user, path);
            times[i] = Duration.ofNanos(System.nanoTime() - start).toMillis();
        }
        Arrays.sort(times);
        return times[times.length / 2];
    }

    private JsonNode read(TestUser user, String path) throws Exception {
        return json.readTree(mockMvc.perform(get(path).with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    /** Einheiten, Übungen und Sätze direkt per JDBC, wie sie der Abschluss speichern würde (Kennzahlen vereinfacht). */
    private int insertFiveYears(UUID owner) {
        Instant end = Instant.now().truncatedTo(ChronoUnit.HOURS).minus(1, ChronoUnit.HOURS);
        int weeks = YEARS * 52;
        List<Object[]> sessionRows = new ArrayList<>();
        List<Object[]> exerciseRows = new ArrayList<>();
        List<Object[]> setRows = new ArrayList<>();
        Timestamp now = Timestamp.from(Instant.now());
        int count = 0;
        for (int week = 0; week < weeks; week++) {
            for (int s = 0; s < SESSIONS_PER_WEEK; s++) {
                Instant ended = end.minus(week * 7L + s, ChronoUnit.DAYS);
                Instant started = ended.minus(1, ChronoUnit.HOURS);
                UUID session = UUID.randomUUID();
                double weight = 40 + (weeks - week) * 0.25;
                sessionRows.add(
                    new Object[] { session, now, now, owner, "Tag " + s, Timestamp.from(started), Timestamp.from(ended), 3600, 1800, 1800, 20, weight * 5 * 20 }
                );
                for (int e = 0; e < EXERCISES.size(); e++) {
                    UUID exercise = UUID.randomUUID();
                    exerciseRows.add(new Object[] { exercise, now, now, session, e, EXERCISES.get(e), "Übung", owner, Timestamp.from(started) });
                    for (int p = 0; p < 4; p++) {
                        setRows.add(new Object[] { UUID.randomUUID(), now, now, owner, exercise, p, weight, 5 });
                    }
                }
                count++;
            }
        }
        jdbc.batchUpdate(
            "insert into workout_session (id, version, created_at, updated_at, owner_id, plan_name, started_at, ended_at, end_corrected, " +
                "duration_seconds, active_seconds, pause_seconds, set_count, volume_kg, work_seconds, distance_meters, personal_record_count, " +
                "field_clock, personal_records) values (?, 0, ?, ?, ?, ?, ?, ?, false, ?, ?, ?, ?, ?, 0, 0, 0, '', '[]')",
            sessionRows
        );
        jdbc.batchUpdate(
            "insert into session_exercise (id, version, created_at, updated_at, session_id, position, exercise_id, exercise_name, tracking_type, " +
                "owner_id, performed_at) values (?, 0, ?, ?, ?, ?, ?, ?, 'reps_weight', ?, ?)",
            exerciseRows
        );
        jdbc.batchUpdate(
            "insert into logged_set (id, version, created_at, updated_at, owner_id, session_exercise_id, position, set_type, weight_kg, reps, " +
                "input_method, field_clock) values (?, 0, ?, ?, ?, ?, ?, 'normal', ?, ?, 'tap', '')",
            setRows
        );
        jdbc.execute("analyze workout_session, session_exercise, logged_set");
        return count;
    }
}
