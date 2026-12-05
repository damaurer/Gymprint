package app.gymprint.sync.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Änderungsfolge in {@code sync_change} (#48, ADR 0023). Bewusst JDBC statt JPA: Die Tabelle ist ein Protokoll ohne
 * Lebenszyklus, die Folge-Nummer vergibt die Datenbank, und alle Abfragen sind eigentümergebunden. Änderungen an
 * gemeinsamen Daten (Gyms, #80, ADR 0053) gehören statt einer Person einem Bereich ({@code scope}, z. B.
 * {@code gym:<id>}); gelesen werden sie nur für die Bereiche, die ein Gerät spiegelt.
 */
@Repository
public class SyncChangeStore {

    private final JdbcTemplate jdbc;

    public SyncChangeStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine gespeicherte Änderung. */
    public record Row(long seq, String entity, UUID entityId, String kind, long version, Instant changedAt) {}

    /** Neue Änderung zu einer vorgemerkten Zeile, z. B. aus {@code SyncChangeRecorder}; genau eins von Person und Bereich. */
    public record Pending(UUID ownerId, String scope, String entity, UUID entityId, String kind, long version, Instant changedAt) {}

    /** Fester Schlüssel der Sperre für alle Bereiche; Bereichsänderungen sind selten (Tageslimit der Gym-Pflege). */
    static final long SCOPE_LOCK_KEY = 0x5c09e_5c09eL;

    /**
     * Sperrt die Änderungsfolge der Person bis zum Ende der Transaktion. Wer danach Nummern vergibt, wartet auf deren
     * Commit; so erscheinen Nummern einer Person in der Reihenfolge, in der sie sichtbar werden.
     */
    public void lockOwner(UUID ownerId) {
        jdbc.queryForList("select pg_advisory_xact_lock(?)", lockKey(ownerId));
    }

    /**
     * Sperrt die Änderungsfolge aller Bereiche bis zum Ende der Transaktion, wie {@link #lockOwner} für eine Person. Wird
     * immer nach den Personen gesperrt, damit zwei Transaktionen nicht übers Kreuz warten.
     */
    public void lockScopes() {
        jdbc.queryForList("select pg_advisory_xact_lock(?)", SCOPE_LOCK_KEY);
    }

    public void insert(List<Pending> rows) {
        jdbc.batchUpdate(
            "insert into sync_change (seq, owner_id, scope, entity, entity_id, kind, version, changed_at) values (nextval('sync_change_seq'), ?, ?, ?, ?, ?, ?, ?)",
            rows,
            rows.size(),
            (statement, row) -> {
                statement.setObject(1, row.ownerId());
                statement.setString(2, row.scope());
                statement.setString(3, row.entity());
                statement.setObject(4, row.entityId());
                statement.setString(5, row.kind());
                statement.setLong(6, row.version());
                statement.setTimestamp(7, Timestamp.from(row.changedAt()));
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

    /** Änderungen der Bereiche mit Folge-Nummer größer {@code since}; leer ohne Bereiche. */
    public List<Row> findScopedAfter(java.util.Collection<String> scopes, long since, int limit) {
        if (scopes.isEmpty()) {
            return List.of();
        }
        return jdbc.query(
            "select seq, entity, entity_id, kind, version, changed_at from sync_change where scope = any(?) and seq > ? order by seq limit ?",
            (rs, i) -> new Row(rs.getLong(1), rs.getString(2), rs.getObject(3, UUID.class), rs.getString(4), rs.getLong(5), rs.getTimestamp(6).toInstant()),
            scopes.toArray(String[]::new),
            since,
            limit
        );
    }

    /**
     * Höchste sichtbare Folge-Nummer aller Bereiche, 0 ohne Änderungen. Bewusst über alle Bereiche: Ein Gerät, das danach
     * einen Bereich dazubekommt, lädt dessen Stand einmal nach (ADR 0053).
     */
    public long latestScopeSeq() {
        Long seq = jdbc.queryForObject("select coalesce(max(seq), 0) from sync_change where scope is not null", Long.class);
        return seq == null ? 0 : seq;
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
        jdbc.update("delete from sync_change_floor where owner_id = ?", ownerId);
    }

    /**
     * Aufbewahrung (#125): löscht höchstens {@code limit} Änderungen vor {@code before} und hebt in derselben Anweisung
     * die Untergrenze je Person bzw. Bereich ({@code sync_change_floor}) auf die höchste gelöschte Folge-Nummer.
     * Liefert die Zahl der Zeilen.
     */
    public int deleteOlderThan(java.time.Instant before, int limit) {
        Integer removed = jdbc.queryForObject(
            "with removed as (delete from sync_change where ctid = any(array(select ctid from sync_change where changed_at < ? limit ?)) returning seq, owner_id, scope), " +
            "owners as (insert into sync_change_floor (id, owner_id, seq) select gen_random_uuid(), owner_id, max(seq) from removed where owner_id is not null group by owner_id " +
            "on conflict (owner_id) where owner_id is not null do update set seq = greatest(sync_change_floor.seq, excluded.seq) returning 1), " +
            "scopes as (insert into sync_change_floor (id, scope, seq) select gen_random_uuid(), scope, max(seq) from removed where scope is not null group by scope " +
            "on conflict (scope) where scope is not null do update set seq = greatest(sync_change_floor.seq, excluded.seq) returning 1) " +
            "select count(*) from removed",
            Integer.class,
            Timestamp.from(before),
            limit
        );
        return removed == null ? 0 : removed;
    }

    /**
     * Höchste gelöschte Folge-Nummer der Person (0 ohne): Ein Gerät mit kleinerem Stand hat Änderungen verpasst, die
     * es nicht mehr gibt, und lädt neu (410).
     */
    public long floor(UUID ownerId) {
        return jdbc.queryForList("select seq from sync_change_floor where owner_id = ?", Long.class, ownerId).stream().findFirst().orElse(0L);
    }

    /** Höchste gelöschte Folge-Nummer der genannten Bereiche (0 ohne). */
    public long scopeFloor(java.util.Collection<String> scopes) {
        if (scopes.isEmpty()) {
            return 0;
        }
        Long seq = jdbc.queryForObject("select coalesce(max(seq), 0) from sync_change_floor where scope = any(?)", Long.class, (Object) scopes.toArray(String[]::new));
        return seq == null ? 0 : seq;
    }

    /** Höchste gelöschte Folge-Nummer aller Bereiche (0 ohne); Untergrenze für {@code scopeSeq} der Erstbefüllung. */
    public long maxScopeFloor() {
        Long seq = jdbc.queryForObject("select coalesce(max(seq), 0) from sync_change_floor where scope is not null", Long.class);
        return seq == null ? 0 : seq;
    }

    /** Fester 64-Bit-Schlüssel für die Sperre je Person. */
    static long lockKey(UUID ownerId) {
        return ownerId.getMostSignificantBits() ^ ownerId.getLeastSignificantBits();
    }
}
