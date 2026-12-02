package app.gymprint.notification.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Plan und Protokoll der Trainingserinnerungen (#92, ADR 0065). {@code reminder_schedule} hält je Person den nächsten
 * Zeitpunkt, {@code reminder_dispatch} je Person und geplantem Zeitpunkt genau eine Zeile: Der eindeutige Schlüssel
 * entscheidet, welche Instanz versendet. Abfragen über alle Personen gibt es nur für den Job.
 */
@Repository
public class ReminderStore {

    private final JdbcTemplate jdbc;

    public ReminderStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine fällige Erinnerung. */
    public record Due(UUID ownerId, Instant scheduledAt) {}

    /** Eine Zeile des Protokolls. */
    public record Dispatch(UUID id, Instant scheduledAt, String outcome, Instant finishedAt) {}

    public void schedule(UUID ownerId, Instant next, Instant now) {
        jdbc.update(
            """
            insert into reminder_schedule (owner_id, next_reminder_at, updated_at) values (?, ?, ?)
            on conflict (owner_id) do update set next_reminder_at = excluded.next_reminder_at, updated_at = excluded.updated_at
            """,
            ownerId,
            Timestamp.from(next),
            Timestamp.from(now)
        );
    }

    public void unschedule(UUID ownerId) {
        jdbc.update("delete from reminder_schedule where owner_id = ?", ownerId);
    }

    /** Nächster geplanter Zeitpunkt der Person; {@code null} ohne Erinnerung. */
    public Instant next(UUID ownerId) {
        List<Instant> next = jdbc.query(
            "select next_reminder_at from reminder_schedule where owner_id = ?",
            (rs, row) -> rs.getTimestamp(1).toInstant(),
            ownerId
        );
        return next.isEmpty() ? null : next.getFirst();
    }

    /**
     * Fällige Erinnerungen, älteste zuerst (Index auf {@code next_reminder_at}), seitenweise nach {@code (zeitpunkt,
     * person)}: {@code from} ist die letzte Zeile der vorigen Seite, {@code null} für die erste. So kommen alle fälligen
     * Personen dran, auch wenn Zeilen einer Seite fällig bleiben (z. B. nach dem Nachholfenster oder einem Fehler).
     */
    public List<Due> due(Instant now, Due from, int limit) {
        if (from == null) {
            return jdbc.query(
                "select owner_id, next_reminder_at from reminder_schedule where next_reminder_at <= ? order by next_reminder_at, owner_id limit ?",
                (rs, row) -> new Due(rs.getObject(1, UUID.class), rs.getTimestamp(2).toInstant()),
                Timestamp.from(now),
                limit
            );
        }
        return jdbc.query(
            """
            select owner_id, next_reminder_at from reminder_schedule
            where next_reminder_at <= ? and (next_reminder_at, owner_id) > (?, ?)
            order by next_reminder_at, owner_id limit ?
            """,
            (rs, row) -> new Due(rs.getObject(1, UUID.class), rs.getTimestamp(2).toInstant()),
            Timestamp.from(now),
            Timestamp.from(from.scheduledAt()),
            from.ownerId(),
            limit
        );
    }

    /**
     * Vermerkt den Versand; {@code false}, wenn es die Zeile schon gibt (eine andere Instanz oder ein früherer Lauf
     * hat diese Erinnerung übernommen).
     */
    public boolean claim(UUID id, UUID ownerId, Instant scheduledAt, String outcome, Instant now) {
        return (
            jdbc.update(
                """
                insert into reminder_dispatch (id, owner_id, scheduled_at, created_at, outcome, finished_at)
                values (?, ?, ?, ?, ?, ?) on conflict (owner_id, scheduled_at) do nothing
                """,
                id,
                ownerId,
                Timestamp.from(scheduledAt),
                Timestamp.from(now),
                outcome,
                "pending".equals(outcome) ? null : Timestamp.from(now)
            ) >
            0
        );
    }

    /** Rückt den Plan weiter, nur wenn er noch auf {@code expected} steht (sonst hat ihn eine Änderung neu berechnet). */
    public void advance(UUID ownerId, Instant expected, Instant next, Instant now) {
        if (next == null) {
            jdbc.update("delete from reminder_schedule where owner_id = ? and next_reminder_at = ?", ownerId, Timestamp.from(expected));
            return;
        }
        jdbc.update(
            "update reminder_schedule set next_reminder_at = ?, updated_at = ? where owner_id = ? and next_reminder_at = ?",
            Timestamp.from(next),
            Timestamp.from(now),
            ownerId,
            Timestamp.from(expected)
        );
    }

    public void finish(UUID id, String outcome, int devices, int delivered, Instant at) {
        jdbc.update(
            "update reminder_dispatch set outcome = ?, devices = ?, delivered = ?, finished_at = ? where id = ?",
            outcome,
            devices,
            delivered,
            Timestamp.from(at),
            id
        );
    }

    /** Spätester schon vermerkter Zeitpunkt der Person; {@code null} ohne Protokoll. */
    public Instant lastScheduled(UUID ownerId) {
        Timestamp last = jdbc.queryForObject("select max(scheduled_at) from reminder_dispatch where owner_id = ?", Timestamp.class, ownerId);
        return last == null ? null : last.toInstant();
    }

    public List<Dispatch> dispatches(UUID ownerId) {
        return jdbc.query(
            "select id, scheduled_at, outcome, finished_at from reminder_dispatch where owner_id = ? order by scheduled_at, id",
            (rs, row) ->
                new Dispatch(
                    rs.getObject(1, UUID.class),
                    rs.getTimestamp(2).toInstant(),
                    rs.getString(3),
                    rs.getTimestamp(4) == null ? null : rs.getTimestamp(4).toInstant()
                ),
            ownerId
        );
    }

    public long count(UUID ownerId) {
        Long count = jdbc.queryForObject(
            "select (select count(*) from reminder_schedule where owner_id = ?) + (select count(*) from reminder_dispatch where owner_id = ?)",
            Long.class,
            ownerId,
            ownerId
        );
        return count == null ? 0 : count;
    }

    public void deleteAll(UUID ownerId) {
        jdbc.update("delete from reminder_schedule where owner_id = ?", ownerId);
        jdbc.update("delete from reminder_dispatch where owner_id = ?", ownerId);
    }

    /** Aufbewahrung: Protokoll älter als {@code before} löschen. */
    public int purge(Instant before, int limit) {
        return jdbc.update("delete from reminder_dispatch where ctid = any(array(select ctid from reminder_dispatch where created_at < ? limit ?))", Timestamp.from(before), limit);
    }
}
