package app.gymprint.workout.repository;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Technische Abfragen des Trainings über JDBC (#64): vergebene IDs, Sätze für Bestwerte (#67) und Verwendungen von Übungen.
 * Abfragen über alle Personen liefern nur IDs und Zahlen, nie Inhalte; Namen gibt es nur für die Person selbst.
 */
@Repository
public class WorkoutStore {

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

    /** Satz mit Einheit und Übung für Bestwerte (#67), mit Gruppe und Runde (#70); ohne Notizen und andere Inhalte. */
    public record SetRow(
        UUID sessionId,
        Instant sessionStartedAt,
        UUID exerciseId,
        String trackingType,
        UUID setId,
        String setType,
        BigDecimal weightKg,
        Integer reps,
        Integer durationSeconds,
        BigDecimal distanceMeters,
        Integer rounds,
        UUID groupId,
        String groupType,
        String groupParams,
        Integer round,
        boolean partial
    ) {}

    /**
     * Sätze der Person zu den Übungen in zeitlicher Reihenfolge (Start der Einheit, Übung, Satz), ohne Aufwärmsätze.
     * Mit {@code before} nur aus Einheiten, die davor begonnen haben, und nie aus {@code exceptSession}.
     */
    public List<SetRow> setsOf(UUID ownerId, Collection<UUID> exerciseIds, UUID exceptSession, Instant before) {
        if (exerciseIds.isEmpty()) {
            return List.of();
        }
        StringBuilder sql = new StringBuilder(
            "select w.id, w.started_at, e.exercise_id, e.tracking_type, l.id, l.set_type, l.weight_kg, l.reps, l.duration_seconds, l.distance_meters, l.rounds, " +
                "e.group_id, e.group_type, e.group_params, l.group_round, l.partial_round " +
                "from logged_set l join session_exercise e on e.id = l.session_exercise_id join workout_session w on w.id = e.session_id " +
                "where w.owner_id = ? and l.set_type <> 'warmup' and e.exercise_id = any(?)"
        );
        List<Object> args = new ArrayList<>();
        args.add(ownerId);
        args.add(exerciseIds.toArray(UUID[]::new));
        if (exceptSession != null) {
            sql.append(" and w.id <> ?");
            args.add(exceptSession);
        }
        if (before != null) {
            sql.append(" and w.started_at < ?");
            args.add(Timestamp.from(before));
        }
        sql.append(" order by w.started_at, w.id, e.position, l.position");
        return jdbc.query(
            sql.toString(),
            (rs, row) ->
                new SetRow(
                    rs.getObject(1, UUID.class),
                    rs.getTimestamp(2).toInstant(),
                    rs.getObject(3, UUID.class),
                    rs.getString(4),
                    rs.getObject(5, UUID.class),
                    rs.getString(6),
                    rs.getBigDecimal(7),
                    rs.getObject(8, Integer.class),
                    rs.getObject(9, Integer.class),
                    rs.getBigDecimal(10),
                    rs.getObject(11, Integer.class),
                    rs.getObject(12, UUID.class),
                    rs.getString(13),
                    rs.getString(14),
                    rs.getObject(15, Integer.class),
                    rs.getBoolean(16)
                ),
            args.toArray()
        );
    }

    /** Satz einer Übung für den Verlauf je Übung (#77), mit Ende und neuen Bestleistungen der Einheit; ohne Notizen. */
    public record ProgressRow(
        UUID sessionId,
        Instant endedAt,
        String personalRecords,
        String trackingType,
        UUID setId,
        String setType,
        BigDecimal weightKg,
        Integer reps,
        Integer durationSeconds,
        BigDecimal distanceMeters,
        Integer rounds
    ) {}

    /**
     * Sätze der Person zu einer Übung aus Einheiten, die in {@code [from, to)} enden, ohne Aufwärmsätze, in zeitlicher
     * Reihenfolge. Liest über den Index {@code (owner_id, exercise_id, performed_at)}; eine Einheit beginnt höchstens
     * {@code maxDuration} vor ihrem Ende.
     */
    public List<ProgressRow> progressOf(UUID ownerId, UUID exerciseId, Instant from, Instant to, java.time.Duration maxDuration) {
        return jdbc.query(
            "select w.id, w.ended_at, w.personal_records, e.tracking_type, l.id, l.set_type, l.weight_kg, l.reps, l.duration_seconds, l.distance_meters, l.rounds " +
                "from session_exercise e join workout_session w on w.id = e.session_id join logged_set l on l.session_exercise_id = e.id " +
                "where e.owner_id = ? and e.exercise_id = ? and e.performed_at >= ? and e.performed_at < ? and w.ended_at >= ? and w.ended_at < ? " +
                "and l.set_type <> 'warmup' order by w.ended_at, w.id, e.position, l.position",
            (rs, row) ->
                new ProgressRow(
                    rs.getObject(1, UUID.class),
                    rs.getTimestamp(2).toInstant(),
                    rs.getString(3),
                    rs.getString(4),
                    rs.getObject(5, UUID.class),
                    rs.getString(6),
                    rs.getBigDecimal(7),
                    rs.getObject(8, Integer.class),
                    rs.getObject(9, Integer.class),
                    rs.getBigDecimal(10),
                    rs.getObject(11, Integer.class)
                ),
            ownerId,
            exerciseId,
            Timestamp.from(from.minus(maxDuration)),
            Timestamp.from(to),
            Timestamp.from(from),
            Timestamp.from(to)
        );
    }

    /** Personen mit Einheiten, deren Wochenwerte fehlen oder nach älteren Regeln gerechnet sind (#77); nur IDs. */
    public List<UUID> ownersWithOutdatedWeeklyStats(int rulesVersion, int limit) {
        return jdbc.queryForList(
            "select distinct w.owner_id from workout_session w where not exists " +
                "(select 1 from weekly_stat s where s.owner_id = w.owner_id and s.rules_version = ?) order by w.owner_id limit ?",
            UUID.class,
            rulesVersion,
            limit
        );
    }

    /** Übungen, die die Person in Einheiten trainiert hat. */
    public List<UUID> exercisesOf(UUID ownerId) {
        return jdbc.queryForList(
            "select distinct e.exercise_id from session_exercise e join workout_session w on w.id = e.session_id where w.owner_id = ?",
            UUID.class,
            ownerId
        );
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

    /** Wie {@link #countSessionsUsing} für alle Übungen mit mindestens einer Verwendung (#104, Prüfliste „Beschreibungen“). */
    public java.util.Map<UUID, Long> countSessionsByExercise() {
        java.util.Map<UUID, Long> counts = new java.util.HashMap<>();
        jdbc.query("select exercise_id, count(distinct session_id) from session_exercise group by exercise_id", rs -> {
            counts.put(rs.getObject(1, UUID.class), rs.getLong(2));
        });
        return counts;
    }

    /** Einheiten, die die Übung enthalten oder sie nur heute ersetzt haben (#72). */
    public List<Ref> sessionsUsing(UUID exerciseId) {
        return jdbc.query(
            "select distinct w.id, w.owner_id from workout_session w join session_exercise e on e.session_id = w.id " +
                "where e.exercise_id = ? or e.replaced_exercise_id = ? order by w.id",
            (rs, row) -> new Ref(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class)),
            exerciseId,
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

    /** Einheiten und aktive Trainings aller Personen in einem Gym (#90, Zusammenführen). */
    public List<Ref> sessionsAtGym(UUID gymId) {
        return jdbc.query(
            "select id, owner_id from workout_session where gym_id = ? order by id",
            (rs, row) -> new Ref(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class)),
            gymId
        );
    }

    public List<Ref> activeWorkoutsAtGym(UUID gymId) {
        return jdbc.query(
            "select id, owner_id from active_workout where gym_id = ? order by id",
            (rs, row) -> new Ref(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class)),
            gymId
        );
    }
}
