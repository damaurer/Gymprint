package app.gymprint.gym.repository;

import java.time.LocalDate;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Zähler der Gym-Änderungen je Person und Tag (UTC) für das Tageslimit (#80, docs/03 Konfiguration). JDBC statt JPA:
 * ein Zähler ohne Lebenszyklus, hochgezählt in einer Anweisung, damit parallele Anfragen nichts verlieren.
 */
@Repository
public class GymContributionCounter {

    private final JdbcTemplate jdbc;

    public GymContributionCounter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Zählt eine Änderung und liefert die Zahl des Tages einschließlich dieser; zählt in der laufenden Transaktion. */
    public int increment(UUID ownerId, LocalDate day) {
        Integer count = jdbc.queryForObject(
            "insert into gym_contribution_count (owner_id, day, changes) values (?, ?, 1)" +
            " on conflict (owner_id, day) do update set changes = gym_contribution_count.changes + 1 returning changes",
            Integer.class,
            ownerId,
            day
        );
        return count == null ? 0 : count;
    }

    /** Änderungen der Person an diesem Tag bisher. */
    public int current(UUID ownerId, LocalDate day) {
        Integer count = jdbc.query(
            "select changes from gym_contribution_count where owner_id = ? and day = ?",
            rs -> rs.next() ? rs.getInt(1) : 0,
            ownerId,
            day
        );
        return count == null ? 0 : count;
    }

    public long countByOwnerId(UUID ownerId) {
        Long count = jdbc.queryForObject("select count(*) from gym_contribution_count where owner_id = ?", Long.class, ownerId);
        return count == null ? 0 : count;
    }

    public void deleteAllByOwnerId(UUID ownerId) {
        jdbc.update("delete from gym_contribution_count where owner_id = ?", ownerId);
    }
}
