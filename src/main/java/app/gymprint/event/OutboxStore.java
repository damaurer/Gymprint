package app.gymprint.event;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Tabelle {@code domain_event} über JDBC (#64, ADR 0038). Zeilen enthalten nur IDs und die nötigsten Werte; sie
 * gelangen nie in Logs.
 */
@Repository
class OutboxStore {

    private final JdbcTemplate jdbc;

    OutboxStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ältestes noch nicht zugestelltes Ereignis (Rückstau, #124); leer = nichts offen. */
    Optional<Instant> oldestPending() {
        Timestamp oldest = jdbc.queryForObject("select min(occurred_at) from domain_event where delivered_at is null and failed_at is null", Timestamp.class);
        return Optional.ofNullable(oldest).map(Timestamp::toInstant);
    }

    /** Aufgegebene Ereignisse (nach {@code maxAttempts}), #124. */
    long countFailed() {
        Long count = jdbc.queryForObject("select count(*) from domain_event where failed_at is not null and delivered_at is null", Long.class);
        return count == null ? 0 : count;
    }

    /** Gespeichertes Ereignis vor dem Zustellen. */
    record Row(UUID id, String type, String payload, int attempts) {}

    void insert(UUID id, UUID ownerId, String type, String payload, Instant now) {
        jdbc.update(
            "insert into domain_event (id, owner_id, event_type, payload, occurred_at, attempts, next_attempt_at) values (?, ?, ?, ?, ?, 0, ?)",
            id,
            ownerId,
            type,
            payload,
            Timestamp.from(now),
            Timestamp.from(now)
        );
    }

    /**
     * Sperrt ein noch nicht zugestelltes Ereignis bis zum Ende der Transaktion. Ist es schon zugestellt, liegen
     * geblieben oder gerade bei einem anderen Lauf in Arbeit, ist das Ergebnis leer.
     */
    Optional<Row> lockPending(UUID id) {
        return jdbc
            .query(
                "select id, event_type, payload, attempts from domain_event where id = ? and delivered_at is null and failed_at is null for update skip locked",
                (rs, row) -> new Row(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3), rs.getInt(4)),
                id
            )
            .stream()
            .findFirst();
    }

    /** Fällige, nicht zugestellte Ereignisse in der Reihenfolge ihres Entstehens. */
    List<UUID> findDue(Instant now, int limit) {
        return jdbc.queryForList(
            "select id from domain_event where delivered_at is null and failed_at is null and next_attempt_at <= ? order by seq limit ?",
            UUID.class,
            Timestamp.from(now),
            limit
        );
    }

    void markDelivered(UUID id, Instant now) {
        jdbc.update("update domain_event set delivered_at = ?, attempts = attempts + 1 where id = ?", Timestamp.from(now), id);
    }

    /** Merkt einen Fehlschlag; {@code failedAt} gesetzt heißt: kein weiterer Versuch. */
    void markAttemptFailed(UUID id, Instant nextAttemptAt, Instant failedAt) {
        jdbc.update(
            "update domain_event set attempts = attempts + 1, next_attempt_at = ?, failed_at = ? where id = ? and delivered_at is null",
            Timestamp.from(nextAttemptAt),
            failedAt == null ? null : Timestamp.from(failedAt),
            id
        );
    }

    int attempts(UUID id) {
        return jdbc.queryForList("select attempts from domain_event where id = ?", Integer.class, id).stream().findFirst().orElse(0);
    }

    int deleteDeliveredBefore(Instant before, int limit) {
        return jdbc.update("delete from domain_event where ctid = any(array(select ctid from domain_event where delivered_at < ? limit ?))", Timestamp.from(before), limit);
    }

    void deleteAllByOwnerId(UUID ownerId) {
        jdbc.update("delete from domain_event where owner_id = ?", ownerId);
    }
}
