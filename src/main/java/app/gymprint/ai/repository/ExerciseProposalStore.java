package app.gymprint.ai.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Ablauf offener Vorschauen über alle Personen (#102); nur für den täglichen Lauf, nie für Anfragen einer Person. */
@Repository
public class ExerciseProposalStore {

    private final JdbcTemplate jdbc;

    public ExerciseProposalStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine abgelaufene Vorschau mit neuer Version für die Änderungsfolge. */
    public record Expired(UUID ownerId, UUID id, long version) {}

    /** Setzt offene Vorschauen mit {@code expires_at <= now} auf {@code expired}. */
    public List<Expired> expire(Instant now) {
        return jdbc.query(
            "update exercise_proposal set status = 'expired', version = version + 1, updated_at = ? where status = 'open' and expires_at <= ? returning owner_id, id, version",
            (rs, row) -> new Expired(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getLong(3)),
            Timestamp.from(now),
            Timestamp.from(now)
        );
    }
}
