package app.gymprint.repository;

import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;

/**
 * Wiederherstellungen der Datenbank in {@code restore_event} (#125, docs/03 B7, ADR 0098). Die Zeilen legt
 * {@code gymprint-backup post-restore} in der zurückgespielten Datenbank an, bevor Gymprint startet.
 *
 * <ul>
 *   <li>{@link #epoch()}: Sync-Epoche, die ID der neuesten Wiederherstellung ({@value #INITIAL_EPOCH} ohne). Geräte, die
 *       eine andere Epoche kennen, senden ihre Warteschlange und frische Einheiten erneut und laden neu.
 *   <li>{@link #notificationCutoff()}: vor diesem Zeitpunkt entstandene Anlässe werden nicht mehr versendet; ihre
 *       Zustellnachweise gingen mit der Wiederherstellung verloren (TNFA-15).
 *   <li>Abgleich der Profile mit Keycloak ({@code reconcile_*}), ausgeführt im Modul {@code account}.
 * </ul>
 *
 * <p>Gelesen wird oft (jede Abfrage von Änderungen, jede Zustellung), geändert fast nie: Epoche und Sperrzeitpunkt
 * bleiben einige Sekunden zwischengespeichert.
 */
@Repository
public class RestoreEventStore {

    public static final String INITIAL_EPOCH = "initial";

    private static final Duration CACHE = Duration.ofSeconds(5);

    private static final RowMapper<RestoreEvent> ROW = (rs, row) ->
        new RestoreEvent(
            rs.getObject("id", UUID.class),
            rs.getTimestamp("restored_at").toInstant(),
            rs.getString("reconcile_status"),
            rs.getBoolean("reconcile_dry_run"),
            (Integer) rs.getObject("reconcile_allow"),
            (Integer) rs.getObject("reconcile_found"),
            (Integer) rs.getObject("reconcile_deleted")
        );

    private final JdbcTemplate jdbc;
    private final Clock clock;
    private volatile Cached cached;

    public RestoreEventStore(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    /** Eine Wiederherstellung mit dem Stand ihres Abgleichs. */
    public record RestoreEvent(UUID id, Instant restoredAt, String status, boolean dryRun, Integer allow, Integer found, Integer deleted) {}

    private record Cached(Instant until, String epoch, Instant cutoff) {}

    /** Sync-Epoche: ID der neuesten Wiederherstellung, ohne Wiederherstellung {@value #INITIAL_EPOCH}. */
    public String epoch() {
        return current().epoch();
    }

    /** Zeitpunkt der neuesten Wiederherstellung: Anlässe davor werden nicht mehr versendet. */
    public Optional<Instant> notificationCutoff() {
        return Optional.ofNullable(current().cutoff());
    }

    /** {@code true}, wenn ein Anlass zum Zeitpunkt {@code occasion} nach der letzten Wiederherstellung noch versendet werden darf. */
    public boolean mayNotify(Instant occasion) {
        Instant cutoff = current().cutoff();
        return cutoff == null || occasion == null || !occasion.isBefore(cutoff);
    }

    private Cached current() {
        Cached value = cached;
        Instant now = clock.instant();
        if (value == null || now.isAfter(value.until())) {
            Optional<RestoreEvent> latest = latest();
            value = new Cached(
                now.plus(CACHE),
                latest.map(event -> event.id().toString()).orElse(INITIAL_EPOCH),
                latest.map(RestoreEvent::restoredAt).orElse(null)
            );
            cached = value;
        }
        return value;
    }

    public Optional<RestoreEvent> latest() {
        return jdbc.query("select * from restore_event order by restored_at desc, id limit 1", ROW).stream().findFirst();
    }

    /** Wiederherstellungen, deren Abgleich noch läuft oder auf Keycloak wartet, älteste zuerst. */
    public List<RestoreEvent> openReconciliations() {
        return jdbc.query("select * from restore_event where reconcile_status in ('pending', 'keycloak_incomplete') order by restored_at, id", ROW);
    }

    /** Ergebnis des Abgleichs festhalten; {@code deleted} leer, wenn nichts gelöscht wurde. */
    public void reconciled(UUID id, String status, int found, Integer deleted, Instant at) {
        jdbc.update(
            "update restore_event set reconcile_status = ?, reconcile_found = ?, reconcile_deleted = ?, reconciled_at = ? where id = ?",
            status,
            found,
            deleted,
            Timestamp.from(at),
            id
        );
    }

    /** Neue Wiederherstellung (wie {@code gymprint-backup post-restore}); nur für Tests und die Entwicklung. */
    public UUID record(Instant restoredAt, String target, boolean dryRun) {
        UUID id = UUID.randomUUID();
        jdbc.update(
            "insert into restore_event (id, restored_at, target, reconcile_dry_run) values (?, ?, ?, ?)",
            id,
            Timestamp.from(restoredAt),
            target,
            dryRun
        );
        cached = null;
        return id;
    }
}
