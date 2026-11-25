package app.gymprint.sync.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Änderungsfolge in {@code sync_change} (#48, ADR 0023). Bewusst JDBC statt JPA: Die Tabelle ist ein Protokoll ohne
 * Lebenszyklus, die Folge-Nummer vergibt die Datenbank, und alle Abfragen sind eigentümergebunden.
 */
@Repository
public class SyncChangeStore {

    private final JdbcTemplate jdbc;

    public SyncChangeStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine gespeicherte Änderung. */
    public record Row(long seq, String entity, UUID entityId, String kind, long version, Instant changedAt) {}

    /** Neue Änderung zu einer vorgemerkten Zeile, z. B. aus {@code SyncChangeRecorder}. */
    public record Pending(UUID ownerId, String entity, UUID entityId, String kind, long version, Instant changedAt) {}

    /**
     * Sperrt die Änderungsfolge der Person bis zum Ende der Transaktion. Wer danach Nummern vergibt, wartet auf deren
     * Commit; so erscheinen Nummern einer Person in der Reihenfolge, in der sie sichtbar werden.
     */
    public void lockOwner(UUID ownerId) {
        jdbc.queryForList("select pg_advisory_xact_lock(?)", lockKey(ownerId));
    }

    public void insert(List<Pending> rows) {
        jdbc.batchUpdate(
            "insert into sync_change (seq, owner_id, entity, entity_id, kind, version, changed_at) values (nextval('sync_change_seq'), ?, ?, ?, ?, ?, ?)",
            rows,
            rows.size(),
            (statement, row) -> {
                statement.setObject(1, row.ownerId());
                statement.setString(2, row.entity());
                statement.setObject(3, row.entityId());
                statement.setString(4, row.kind());
                statement.setLong(5, row.version());
                statement.setTimestamp(6, Timestamp.from(row.changedAt()));
            }
        );
    }

    public List<Row> findAfter(UUID ownerId, long since, int limit) {
        return jdbc.query(
            "select seq, entity, entity_id, kind, version, changed_at from sync_change where owner_id = ? and seq > ? order by seq limit ?",
            (rs, i) -> new Row(rs.getLong(1), rs.getString(2), rs.getObject(3, UUID.class), rs.getString(4), rs.getLong(5), rs.getTimestamp(6).toInstant()),
            ownerId,
            since,
            limit
        );
    }

    /** Höchste sichtbare Folge-Nummer der Person, 0 ohne Änderungen. */
    public long latestSeq(UUID ownerId) {
        Long seq = jdbc.queryForObject("select coalesce(max(seq), 0) from sync_change where owner_id = ?", Long.class, ownerId);
        return seq == null ? 0 : seq;
    }

    /** Wurde das Objekt der Person gelöscht? Grundlage für „Löschen gewinnt“. */
    public boolean wasDeleted(UUID ownerId, String entity, UUID entityId) {
        Boolean deleted = jdbc.queryForObject(
            "select exists (select 1 from sync_change where owner_id = ? and entity_id = ? and entity = ? and kind = 'DELETED')",
            Boolean.class,
            ownerId,
            entityId,
            entity
        );
        return Boolean.TRUE.equals(deleted);
    }

    public long countByOwnerId(UUID ownerId) {
        Long count = jdbc.queryForObject("select count(*) from sync_change where owner_id = ?", Long.class, ownerId);
        return count == null ? 0 : count;
    }

    public void deleteAllByOwnerId(UUID ownerId) {
        jdbc.update("delete from sync_change where owner_id = ?", ownerId);
    }

    /** Fester 64-Bit-Schlüssel für die Sperre je Person. */
    static long lockKey(UUID ownerId) {
        return ownerId.getMostSignificantBits() ^ ownerId.getLeastSignificantBits();
    }
}
