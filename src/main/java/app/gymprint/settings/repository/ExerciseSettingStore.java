package app.gymprint.settings.repository;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Technische Abfragen der Übungseinstellungen über alle Personen (#71): nur Eigentümer, für das Umhängen beim
 * Zusammenführen von Übungen (FA-EXER-09). Liefert nie Inhalte.
 */
@Repository
public class ExerciseSettingStore {

    private final JdbcTemplate jdbc;

    public ExerciseSettingStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Personen mit Übungs- oder Geräteeinstellungen für diese Übung. */
    public List<UUID> ownersUsing(UUID exerciseId) {
        return jdbc.queryForList(
            "select owner_id from user_exercise_setting where exercise_id = ? union select owner_id from user_equipment_setting where exercise_id = ?",
            UUID.class,
            exerciseId,
            exerciseId
        );
    }

    /** Personen mit Geräteeinstellungen in einem Gym (#90, Zusammenführen). */
    public List<UUID> ownersAtGym(UUID gymId) {
        return jdbc.queryForList("select distinct owner_id from user_equipment_setting where gym_id = ?", UUID.class, gymId);
    }
}
