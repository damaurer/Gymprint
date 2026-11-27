package app.gymprint.ai.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen über alle Personen für Betrieb und Aufbewahrung (#98): Läufe, die ein Neustart unterbrochen hat, und das
 * Löschen nach Ablauf der Frist (TNFA-05). Nie für Anfragen einer Person.
 */
@Repository
public class AgentRunStore {

    private final JdbcTemplate jdbc;

    public AgentRunStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ein unterbrochener Lauf: Person, Lauf, Assistentennachricht und ob er noch wartete (nicht gestartet). */
    public record Interrupted(UUID ownerId, UUID runId, UUID messageId, boolean queued) {}

    /** Läufe, die beim Start dieser Instanz noch als wartend oder laufend gelten (im MVP gibt es eine Instanz). */
    public List<Interrupted> active() {
        return jdbc.query(
            "select owner_id, id, message_id, status from agent_run where status in ('queued', 'running')",
            (rs, row) -> new Interrupted(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getObject(3, UUID.class), "queued".equals(rs.getString(4)))
        );
    }

    /** Läufe älter als {@code before}, ohne aktive. */
    public int deleteRunsOlderThan(Instant before) {
        return jdbc.update("delete from agent_run where created_at < ? and status not in ('queued', 'running')", Timestamp.from(before));
    }

    public int deleteToolInvocationsOlderThan(Instant before) {
        return jdbc.update("delete from tool_invocation where created_at < ?", Timestamp.from(before));
    }
}
