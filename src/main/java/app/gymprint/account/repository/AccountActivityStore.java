package app.gymprint.account.repository;

import java.sql.Date;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Tag der letzten Anfrage je Profil (#103, FA-ADM-05). Geschrieben nur für die eigene Person, gelesen nur als Summe
 * über alle Personen (aktive Konten); eine Liste der Personen gibt es nicht.
 */
@Repository
public class AccountActivityStore {

    private final JdbcTemplate jdbc;

    public AccountActivityStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Setzt den Tag, falls er neuer ist; {@code true}, wenn die Person an {@code day} zum ersten Mal aktiv ist. */
    public boolean markSeen(UUID ownerId, LocalDate day) {
        return jdbc.update("update user_profile set last_seen_on = ? where id = ? and (last_seen_on is null or last_seen_on < ?)", Date.valueOf(day), ownerId, Date.valueOf(day)) > 0;
    }

    /** Konten mit einer Anfrage an {@code since} oder später. */
    public long countSeenSince(LocalDate since) {
        Long count = jdbc.queryForObject("select count(*) from user_profile where last_seen_on >= ?", Long.class, Date.valueOf(since));
        return count == null ? 0 : count;
    }
}
