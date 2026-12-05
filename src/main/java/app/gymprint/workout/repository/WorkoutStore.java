package app.gymprint.workout.repository;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Technische Abfragen des Trainings über JDBC (#64): vergebene IDs, bisherige Bestwerte und Verwendungen von Übungen.
 * Abfragen über alle Personen liefern nur IDs und Zahlen, nie Inhalte; Namen gibt es nur für die Person selbst.
 */
@Repository
public class WorkoutStore {

    /** Spalten, deren Höchstwert eine Bestleistung ist; feste Namen, nie aus Eingaben. */
    public enum RecordColumn {
        WEIGHT_KG("weight_kg"),
        REPS("reps"),
        DURATION_SECONDS("duration_seconds"),
        DISTANCE_METERS("distance_meters"),
        ROUNDS("rounds");

        private final String column;

        RecordColumn(String column) {
            this.column = column;
        }
    }

    private final JdbcTemplate jdbc;

    public WorkoutStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Einheit und Eigentümer, für Änderungen über alle Personen (Zusammenführen von Übungen). */
    public record Ref(UUID id, UUID ownerId) {}

    /** Ist die UUID schon als Übung einer Einheit vergeben, bei welcher Person auch immer? Dringt nie nach außen. */
    public boolean sessionExerciseIdTaken(UUID id) {
        Long count = jdbc.queryForObject("select count(*) from session_exercise where id = ?", Long.class, id);
        return count != null && count > 0;
    }

    /**
     * Bisher höchster Wert der Person für Übung und Erfassungsart aus Einheiten, die vor {@code before} begonnen haben,
     * ohne Aufwärmsätze und ohne die Einheit {@code sessionId}; leer, wenn es noch keinen gibt.
     */
    public Optional<BigDecimal> previousBest(UUID ownerId, UUID exerciseId, String trackingType, RecordColumn column, UUID sessionId, Instant before) {
        BigDecimal best = jdbc.queryForObject(
            "select max(l." +
                column.column +
                ") from logged_set l join session_exercise e on e.id = l.session_exercise_id join workout_session w on w.id = e.session_id " +
                "where w.owner_id = ? and e.exercise_id = ? and e.tracking_type = ? and w.id <> ? and w.started_at < ? and l.set_type <> 'warmup'",
            BigDecimal.class,
            ownerId,
            exerciseId,
            trackingType,
            sessionId,
            Timestamp.from(before)
        );
        return Optional.ofNullable(best);
    }

    /** Planname (sonst Datum in UTC) der Einheiten der Person, die die Übung enthalten. */
    public List<String> sessionLabelsUsing(UUID exerciseId, UUID ownerId) {
        return jdbc.queryForList(
            """
            select distinct coalesce(w.plan_name, to_char(w.started_at at time zone 'UTC', 'YYYY-MM-DD')) as label
            from workout_session w join session_exercise e on e.session_id = w.id
            where e.exercise_id = ? and w.owner_id = ? order by label
            """,
            String.class,
            exerciseId,
            ownerId
        );
    }

    /** Planname (sonst Startdatum) des aktiven Trainings der Person, falls sein Stand die Übung enthält. */
    public Optional<String> activeWorkoutLabelUsing(UUID exerciseId, UUID ownerId) {
        return jdbc
            .queryForList(
                "select coalesce(plan_name, to_char(started_at at time zone 'UTC', 'YYYY-MM-DD')) from active_workout where owner_id = ? and position(? in state) > 0",
                String.class,
                ownerId,
                exerciseId.toString()
            )
            .stream()
            .findFirst();
    }

    /** In wie vielen Einheiten aller Personen die Übung vorkommt; nur die Zahl. */
    public long countSessionsUsing(UUID exerciseId) {
        Long count = jdbc.queryForObject("select count(distinct session_id) from session_exercise where exercise_id = ?", Long.class, exerciseId);
        return count == null ? 0 : count;
    }

    public List<Ref> sessionsUsing(UUID exerciseId) {
        return jdbc.query(
            "select distinct w.id, w.owner_id from workout_session w join session_exercise e on e.session_id = w.id where e.exercise_id = ? order by w.id",
            (rs, row) -> new Ref(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class)),
            exerciseId
        );
    }

    /** Aktive Trainings aller Personen, deren Stand die ID enthält (grob; der Aufrufer prüft den Stand selbst). */
    public List<Ref> activeWorkoutsMentioning(UUID exerciseId) {
        return jdbc.query(
            "select id, owner_id from active_workout where position(? in state) > 0 order by id",
            (rs, row) -> new Ref(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class)),
            exerciseId.toString()
        );
    }
}
