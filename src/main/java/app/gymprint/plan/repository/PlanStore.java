package app.gymprint.plan.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Technische Abfragen der Pläne über JDBC (#58): Fassungen für die Drei-Wege-Zusammenführung, Verwendungen von
 * Übungen und geteilte Pläne über die Prüfsumme ihres Tokens (#62). Abfragen über alle Personen liefern nur IDs und Zahlen, nie Inhalte; Namen gibt es nur für die Person
 * selbst.
 */
@Repository
public class PlanStore {

    private final JdbcTemplate jdbc;

    public PlanStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Plan und Eigentümer, für Änderungen über alle Personen (Zusammenführen von Übungen). */
    public record PlanRef(UUID planId, UUID ownerId) {}

    /** Geteilter Plan, gefunden über die Prüfsumme seines Tokens; bei jeder Person (#62). */
    public record SharedRef(UUID id, UUID ownerId, String snapshot, String note, Instant expiresAt, boolean revoked) {
        /** Für andere nutzbar: nicht widerrufen und nicht abgelaufen. */
        public boolean usable(Instant now) {
            return !revoked && (expiresAt == null || now.isBefore(expiresAt));
        }
    }

    /** Link mit dieser Token-Prüfsumme, bei welcher Person auch immer; der Aufrufer gibt nie den Eigentümer preis. */
    public Optional<SharedRef> findSharedPlan(String tokenHash) {
        return jdbc
            .query(
                "select id, owner_id, snapshot, note, expires_at, revoked from shared_plan where token_hash = ?",
                (rs, row) ->
                    new SharedRef(
                        rs.getObject(1, UUID.class),
                        rs.getObject(2, UUID.class),
                        rs.getString(3),
                        rs.getString(4),
                        rs.getTimestamp(5) == null ? null : rs.getTimestamp(5).toInstant(),
                        rs.getBoolean(6)
                    ),
                tokenHash
            )
            .stream()
            .findFirst();
    }

    /** Ist die Token-Prüfsumme schon vergeben, auch bei einer anderen Person? Das Ergebnis dringt nie nach außen. */
    public boolean sharedTokenTaken(String tokenHash) {
        Long count = jdbc.queryForObject("select count(*) from shared_plan where token_hash = ?", Long.class, tokenHash);
        return count != null && count > 0;
    }

    /** Speichert den Stand einer Version; eine schon gespeicherte Version bleibt unverändert. */
    public void storeRevision(UUID planId, long version, String state, Instant now) {
        jdbc.update(
            "insert into workout_plan_revision (plan_id, version, state, created_at) values (?, ?, ?, ?) on conflict (plan_id, version) do nothing",
            planId,
            version,
            state,
            Timestamp.from(now)
        );
    }

    /** Stand einer früheren Version, solange sie noch aufbewahrt wird. */
    public Optional<String> findRevision(UUID planId, long version) {
        return jdbc
            .queryForList("select state from workout_plan_revision where plan_id = ? and version = ?", String.class, planId, version)
            .stream()
            .findFirst();
    }

    /** Behält nur die jüngsten {@code keep} Fassungen eines Plans. */
    public void pruneRevisions(UUID planId, long currentVersion, int keep) {
        jdbc.update("delete from workout_plan_revision where plan_id = ? and version <= ?", planId, currentVersion - keep);
    }

    /** Namen der Pläne der Person, die die Übung verwenden, alphabetisch. */
    public List<String> planNamesUsing(UUID exerciseId, UUID ownerId) {
        return jdbc.queryForList(
            """
            select distinct p.name from workout_plan p join plan_exercise e on e.plan_id = p.id
            where e.exercise_id = ? and p.owner_id = ? order by p.name
            """,
            String.class,
            exerciseId,
            ownerId
        );
    }

    /** In wie vielen Plänen aller Personen die Übung vorkommt; nur die Zahl. */
    public long countPlansUsing(UUID exerciseId) {
        Long count = jdbc.queryForObject("select count(distinct plan_id) from plan_exercise where exercise_id = ?", Long.class, exerciseId);
        return count == null ? 0 : count;
    }

    /** Wie {@link #countPlansUsing} für alle Übungen mit mindestens einer Verwendung (#104, Prüfliste „Beschreibungen“). */
    public java.util.Map<UUID, Long> countPlansByExercise() {
        java.util.Map<UUID, Long> counts = new java.util.HashMap<>();
        jdbc.query("select exercise_id, count(distinct plan_id) from plan_exercise group by exercise_id", rs -> {
            counts.put(rs.getObject(1, UUID.class), rs.getLong(2));
        });
        return counts;
    }

    /** Alle Pläne aller Personen, die die Übung verwenden. */
    public List<PlanRef> plansUsing(UUID exerciseId) {
        return jdbc.query(
            "select distinct p.id, p.owner_id from workout_plan p join plan_exercise e on e.plan_id = p.id where e.exercise_id = ? order by p.id",
            (rs, row) -> new PlanRef(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class)),
            exerciseId
        );
    }

    /** Ist die UUID schon als Planübung vergeben, auch bei einer anderen Person? Das Ergebnis dringt nie nach außen. */
    public boolean planExerciseIdTaken(UUID id, UUID planId) {
        Long count = jdbc.queryForObject("select count(*) from plan_exercise where id = ? and plan_id <> ?", Long.class, id, planId);
        return count != null && count > 0;
    }
}
