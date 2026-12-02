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
 * Warteschlange lebt nur im Speicher, ADR 0071). Für #109 außerdem Ablauf und Erinnerung, die Personen für den
 * nächtlichen Lauf und für vorgemerkte Auslöser sowie die Sperre „ein Lauf je Person und Nacht“.
 */
@Repository
public class ProposalStore {

    private final JdbcTemplate jdbc;

    public ProposalStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Interrupted(UUID id, UUID ownerId, long version) {}

    /** Vorschläge, die seit vor {@code before} in Erstellung sind (Überwachung, #124); nur eine Zahl. */
    public long countGeneratingSince(Instant before) {
        Long count = jdbc.queryForObject("select count(*) from plan_proposal where status = 'generating' and started_at < ?", Long.class, java.sql.Timestamp.from(before));
        return count == null ? 0 : count;
    }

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

    /** Offene Vorschläge mit {@code valid_until} vor {@code now}: abgelaufen (FA-PROG-15), die bisherige Version bleibt. */
    public List<Interrupted> expire(Instant now) {
        return jdbc.query(
            "update plan_proposal set status = 'expired', updated_at = ?, version = version + 1 where status = 'open' and valid_until <= ? returning id, owner_id, version",
            (rs, row) -> new Interrupted(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getLong(3)),
            Timestamp.from(now),
            Timestamp.from(now)
        );
    }

    /**
     * Offene Vorschläge, die bis {@code until} ablaufen und noch nicht erinnert wurden: als erinnert markiert (genau
     * einmal, auch mit mehreren Instanzen). Liefert ID und Person.
     */
    public List<Interrupted> claimReminders(Instant now, Instant until) {
        return jdbc.query(
            "update plan_proposal set reminded_at = ? where status = 'open' and reminded_at is null and valid_until > ? and valid_until <= ? returning id, owner_id, version",
            (rs, row) -> new Interrupted(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getLong(3)),
            Timestamp.from(now),
            Timestamp.from(now),
            Timestamp.from(until)
        );
    }

    /**
     * Offene, noch nicht erinnerte Vorschläge, die bis {@code until} ablaufen, als erinnert markieren, ohne zu erinnern
     * (nach einer Wiederherstellung, #125). Liefert die Anzahl.
     */
    public int skipRemindersDueBefore(Instant until, Instant now) {
        return jdbc.update(
            "update plan_proposal set reminded_at = ? where status = 'open' and reminded_at is null and valid_until <= ?",
            Timestamp.from(now),
            Timestamp.from(until)
        );
    }

    /**
     * Personen mit „Automatisch nach Leistung“ und aktivem Programm, deren letzter Nachtlauf vor {@code before} liegt,
     * seitenweise nach ID ab {@code after} (ausschließlich; {@code null} = von vorn). Seitenweise, weil Personen, deren
     * Platz im Zeitfenster noch nicht erreicht ist, sonst die Seite füllen und andere aus ihrer Nacht verdrängen.
     */
    public List<UUID> nightCandidates(java.time.LocalDate before, UUID after, int limit) {
        return jdbc.queryForList(
            "select s.owner_id from program_settings s where s.auto_update and (s.night_run_on is null or s.night_run_on < ?) " +
            "and (cast(? as uuid) is null or s.owner_id > ?) " +
            "and exists (select 1 from training_program p where p.owner_id = s.owner_id and p.status = 'active' and p.active_version_id is not null) " +
            "order by s.owner_id limit ?",
            UUID.class,
            java.sql.Date.valueOf(before),
            after,
            after,
            limit
        );
    }

    /** Sperre je Person und Nacht: {@code true} nur für den ersten Lauf mit diesem Datum (FR-31, mehrere Instanzen). */
    public boolean claimNight(UUID ownerId, java.time.LocalDate night) {
        return (
            jdbc.update(
                "update program_settings set night_run_on = ? where id = ? and (night_run_on is null or night_run_on <> ?)",
                java.sql.Date.valueOf(night),
                ownerId,
                java.sql.Date.valueOf(night)
            ) ==
            1
        );
    }

    /**
     * Personen mit vorgemerkter Profil- oder Gymänderung, vorgemerkt bis {@code settledBefore} (ruhige Zeit) und ohne
     * Vorschlag aus einem Ereignis seit {@code lastBefore} (Entprellung 24 Stunden).
     */
    public List<UUID> pendingCandidates(Instant settledBefore, Instant lastBefore, int limit) {
        return jdbc.queryForList(
            "select owner_id from program_settings where auto_update and (pending_profile_at <= ? or pending_gym_at <= ?) " +
            "and (last_event_proposal_at is null or last_event_proposal_at <= ?) order by owner_id limit ?",
            UUID.class,
            Timestamp.from(settledBefore),
            Timestamp.from(settledBefore),
            Timestamp.from(lastBefore),
            limit
        );
    }

    /** Personen, deren Programm im Gym {@code gymId} geplant ist und die automatische Vorschläge zulassen. */
    public List<UUID> ownersWithProgramGym(UUID gymId) {
        return jdbc.queryForList(
            "select s.owner_id from program_settings s where s.gym_id = ? and s.auto_update " +
            "and exists (select 1 from training_program p where p.owner_id = s.owner_id and p.status = 'active')",
            UUID.class,
            gymId
        );
    }
}
