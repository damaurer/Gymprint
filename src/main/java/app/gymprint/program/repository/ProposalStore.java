package app.gymprint.program.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen über alle Personen zu Planvorschlägen (#107), außerhalb des eigentümergebundenen Repositories: nach einem
 * Neustart setzt {@link #failInterrupted} Vorschläge, die noch erstellt wurden, auf „fehlgeschlagen“ (die
 * Warteschlange lebt nur im Speicher, ADR 0071).
 */
@Repository
public class ProposalStore {

    private final JdbcTemplate jdbc;

    public ProposalStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Interrupted(UUID id, UUID ownerId, long version) {}

    /** Vorschläge in Erstellung, begonnen vor {@code before}: fehlgeschlagen mit Grund {@code interrupted}. */
    public List<Interrupted> failInterrupted(Instant before, Instant now) {
        return jdbc.query(
            "update plan_proposal set status = 'failed', failure_reason = 'interrupted', finished_at = ?, updated_at = ?, version = version + 1 " +
            "where status = 'generating' and started_at < ? returning id, owner_id, version",
            (rs, row) -> new Interrupted(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getLong(3)),
            Timestamp.from(now),
            Timestamp.from(now),
            Timestamp.from(before)
        );
    }
}
