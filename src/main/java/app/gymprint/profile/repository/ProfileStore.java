package app.gymprint.profile.repository;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Abfragen über alle Personen, nur mit Verweisen und ohne Inhalte (#105). */
@Repository
public class ProfileStore {

    private final JdbcTemplate jdbc;

    ProfileStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Personen mit einer Vorliebe für diese Übung (Zusammenführen, #57). */
    public List<UUID> ownersWithPreference(UUID exerciseId) {
        return jdbc.queryForList("select distinct owner_id from exercise_preference where exercise_id = ?", UUID.class, exerciseId);
    }
}
