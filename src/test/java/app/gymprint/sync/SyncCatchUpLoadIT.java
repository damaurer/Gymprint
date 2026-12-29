package app.gymprint.sync;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.sync.service.SyncFeedService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.workout.service.WeeklyStatsService;
import app.gymprint.workout.service.WorkoutSessionSyncHandler;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.http.converter.HttpMessageConverter;
import org.springframework.mock.http.MockHttpOutputMessage;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerAdapter;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Nachholen der Änderungsfolge (#257, Lasttest #126, TNFA-02): Ein Gerät, das lange nicht abgeglichen hat, holt Seiten
 * voller Einheiten. Die Zahl der SQL-Abfragen je Seite hängt nicht von der Zahl der Zeilen ab, und eine Seite mit 500
 * Einheiten (fünf Übungen mit je vier Sätzen, rund 5,6 MB) braucht ohne Last unter 300 ms am Server (Median nach dem
 * Aufwärmen, Lesen und Schreiben der Antwort). Vor #257 waren es rund 780 ms und eine Abfrage je Einheit.
 */
class SyncCatchUpLoadIT extends AbstractRepositoryIT {

    /**
     * Budget auf einem Entwicklerrechner. Die Runner der CI (zwei geteilte Kerne) brauchten im ersten Lauf 345 ms für
     * dieselbe Seite; dort gilt das Doppelte, damit die Messung nicht vom Runner abhängt. Die feste Zahl der Abfragen
     * je Seite prüft der Test überall gleich streng.
     */
    private static final long BUDGET_MS = System.getenv("CI") != null ? 600 : 300;
    private static final int SESSIONS = 520;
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
    private WorkoutSessionSyncHandler sessionHandler;

    @Autowired
    private JsonMapper json;

    @Autowired
    private SyncFeedService feed;

    @Autowired
    private RequestMappingHandlerAdapter handlerAdapter;

    @Test
    void aPageOfSessionsNeedsAFixedNumberOfQueriesAndStaysWithinTheBudget() throws Exception {
        TestUser user = newUser();
        insertSessions(user.ownerId());
        // Wochenwerte erzeugen eigene Änderungen (weekly-stat) am Ende der Folge
        tx.executeWithoutResult(status -> weeklyStats.rebuild(user.ownerId()));

        long small = queriesFor(user, 50);
        long large = queriesFor(user, 500);
        assertThat(large).as("Abfragen je Seite mit 500 statt 50 Einheiten").isEqualTo(small);

        // Stand je Einheit wie beim einzelnen Lesen, mit allen Übungen und Sätzen
        JsonNode page = read(user, 500);
        assertThat(page.get("changes")).hasSize(500);
        for (JsonNode change : page.get("changes")) {
            assertThat(change.get("entity").asString()).isEqualTo(WorkoutSessionSyncHandler.ENTITY);
            assertThat(change.get("data").get("exercises")).hasSize(EXERCISES.size());
        }
        JsonNode first = page.get("changes").get(0);
        UUID firstId = UUID.fromString(first.get("id").asString());
        Map<String, Object> single = tx.execute(status -> sessionHandler.read(user.ownerId(), firstId).orElseThrow());
        assertThat(first.get("data")).isEqualTo(json.readTree(json.writeValueAsString(single)));

        // Letzte Seite: restliche Einheiten und Wochenwerte gemischt
        JsonNode rest = read(user, 500, page.get("next").asLong());
        assertThat(rest.get("changes").size()).isGreaterThan(SESSIONS - 500);
        assertThat(rest.get("changes")).allSatisfy(change -> assertThat(change.get("data").isObject()).isTrue());
        assertThat(rest.get("changes").findValuesAsString("entity")).contains("weekly-stat", WorkoutSessionSyncHandler.ENTITY);

        assertThat(medianMillis(user, 500)).as("Seite mit 500 Einheiten").isLessThan(BUDGET_MS);
    }

    /**
     * Gezählt wird am Dienst, nicht über HTTP: Die Prüfungen vor dem Endpunkt lesen zwischengespeicherte Werte (z. B. die
     * Fassung der Datenschutzhinweise, 30 Sekunden). Läuft ein solcher Zwischenspeicher während der Messung ab, zählte
     * sonst eine Abfrage mehr, die nichts mit der Seite zu tun hat.
     */
    private long queriesFor(TestUser user, int limit) {
        Statistics statistics = statistics();
        statistics.clear();
        assertThat(feed.changes(user.ownerId(), 0, limit).changes()).hasSize(limit);
        return statistics.getPrepareStatementCount();
    }

    /**
     * Median am Server: Seite lesen und mit dem JSON-Konverter der App schreiben, wie in {@code SyncResource}. Nicht über
     * MockMvc, weil dessen Antwortstrom große Antworten Byte für Byte schreibt (mehrere hundert Millisekunden für 5 MB,
     * die es in Tomcat nicht gibt).
     */
    private long medianMillis(TestUser user, int limit) throws Exception {
        HttpMessageConverter<Object> converter = jsonConverter();
        for (int i = 0; i < 3; i++) {
            serverPage(user, limit, converter);
        }
        long[] times = new long[7];
        for (int i = 0; i < times.length; i++) {
            long start = System.nanoTime();
            serverPage(user, limit, converter);
            times[i] = Duration.ofNanos(System.nanoTime() - start).toMillis();
        }
        Arrays.sort(times);
        return times[times.length / 2];
    }

    private void serverPage(TestUser user, int limit, HttpMessageConverter<Object> converter) throws Exception {
        MockHttpOutputMessage out = new MockHttpOutputMessage();
        converter.write(feed.changes(user.ownerId(), 0, limit), MediaType.APPLICATION_JSON, out);
        assertThat(out.getBodyAsBytes().length).isGreaterThan(1_000_000);
    }

    @SuppressWarnings("unchecked")
    private HttpMessageConverter<Object> jsonConverter() {
        return (HttpMessageConverter<Object>) handlerAdapter
            .getMessageConverters()
            .stream()
            .filter(converter -> converter.canWrite(SyncFeedService.ChangesDto.class, MediaType.APPLICATION_JSON))
            .findFirst()
            .orElseThrow();
    }

    private JsonNode read(TestUser user, int limit) throws Exception {
        return read(user, limit, 0);
    }

    private JsonNode read(TestUser user, int limit, long since) throws Exception {
        return json.readTree(request(user, limit, since).getResponse().getContentAsByteArray());
    }

    /** Nur die Anfrage, ohne die Antwort im Test zu lesen: gemessen wird der Server. */
    private MvcResult request(TestUser user, int limit, long since) throws Exception {
        return mockMvc
            .perform(get("/api/sync/changes").param("since", Long.toString(since)).param("limit", Integer.toString(limit)).with(user.login()))
            .andExpect(status().isOk())
            .andReturn();
    }

    /** Einheiten mit Übungen und Sätzen per JDBC, dazu je Einheit eine Änderung in der Folge (wie nach einem Import). */
    private void insertSessions(UUID owner) {
        Instant end = Instant.now().truncatedTo(ChronoUnit.HOURS).minus(1, ChronoUnit.HOURS);
        List<Object[]> sessionRows = new ArrayList<>();
        List<Object[]> exerciseRows = new ArrayList<>();
        List<Object[]> setRows = new ArrayList<>();
        List<Object[]> changeRows = new ArrayList<>();
        Timestamp now = Timestamp.from(Instant.now());
        for (int s = 0; s < SESSIONS; s++) {
            Instant ended = end.minus((SESSIONS - s) * 2L, ChronoUnit.DAYS);
            Instant started = ended.minus(1, ChronoUnit.HOURS);
            UUID session = UUID.randomUUID();
            double weight = 40 + s * 0.25;
            sessionRows.add(new Object[] { session, now, now, owner, "Tag " + s, Timestamp.from(started), Timestamp.from(ended), 3600, 1800, 1800, 20, weight * 5 * 20 });
            for (int e = 0; e < EXERCISES.size(); e++) {
                UUID exercise = UUID.randomUUID();
                exerciseRows.add(new Object[] { exercise, now, now, session, e, EXERCISES.get(e), "Übung", owner, Timestamp.from(started) });
                for (int p = 0; p < 4; p++) {
                    setRows.add(new Object[] { UUID.randomUUID(), now, now, owner, exercise, p, weight, 5 });
                }
            }
            changeRows.add(new Object[] { owner, WorkoutSessionSyncHandler.ENTITY, session, Timestamp.from(ended) });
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
        jdbc.batchUpdate(
            "insert into sync_change (seq, owner_id, entity, entity_id, kind, version, changed_at) values (nextval('sync_change_seq'), ?, ?, ?, 'CREATED', 0, ?)",
            changeRows
        );
        jdbc.execute("analyze workout_session, session_exercise, logged_set, sync_change");
    }
}
