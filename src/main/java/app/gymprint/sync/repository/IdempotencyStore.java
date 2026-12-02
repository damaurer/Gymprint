package app.gymprint.sync.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Ergebnisse je Idempotenzschlüssel in {@code idempotency_key} (#48, docs/02 §3.3). Der Schlüssel gilt je Person;
 * derselbe Wert einer anderen Person ist ein anderer Eintrag.
 */
@Repository
public class IdempotencyStore {

    private final JdbcTemplate jdbc;

    public IdempotencyStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /**
     * Beansprucht den Schlüssel in der laufenden Transaktion. Läuft dieselbe Operation gerade parallel, wartet die
     * Datenbank auf deren Ende. {@code false}: Es gibt schon ein gespeichertes Ergebnis.
     */
    public boolean claim(UUID ownerId, UUID key, Instant now) {
        return (
            jdbc.update(
                "insert into idempotency_key (owner_id, idempotency_key, created_at) values (?, ?, ?) on conflict (owner_id, idempotency_key) do nothing",
                ownerId,
                key,
                Timestamp.from(now)
            ) ==
            1
        );
    }

    public void storeResult(UUID ownerId, UUID key, String resultJson) {
        jdbc.update("update idempotency_key set result = ? where owner_id = ? and idempotency_key = ?", resultJson, ownerId, key);
    }

    public Optional<String> findResult(UUID ownerId, UUID key) {
        return jdbc
            .queryForList("select result from idempotency_key where owner_id = ? and idempotency_key = ?", String.class, ownerId, key)
            .stream()
            .findFirst();
    }

    /** Entfernt Schlüssel, die älter als {@code before} sind; liefert die Anzahl. */
    public int deleteOlderThan(Instant before, int limit) {
        return jdbc.update("delete from idempotency_key where ctid = any(array(select ctid from idempotency_key where created_at < ? limit ?))", Timestamp.from(before), limit);
    }

    public long countByOwnerId(UUID ownerId) {
        Long count = jdbc.queryForObject("select count(*) from idempotency_key where owner_id = ?", Long.class, ownerId);
        return count == null ? 0 : count;
    }

    public void deleteAllByOwnerId(UUID ownerId) {
        jdbc.update("delete from idempotency_key where owner_id = ?", ownerId);
    }
}
