package app.gymprint.gym.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/** Schreibende Abfragen beim Zusammenführen zweier Gyms (#90, ADR 0063), alle in der Transaktion der Moderation. */
@Repository
public class GymMergeStore {

    private final NamedParameterJdbcTemplate jdbc;

    public GymMergeStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Gerät eines Gyms für den Abgleich nach Datensatz. */
    public record EquipmentRow(UUID id, UUID modelId, int quantity, String status) {}

    public List<EquipmentRow> equipment(UUID gymId) {
        return jdbc.query(
            "select id, equipment_model_id, quantity, status from gym_equipment where gym_id = :gym order by created_at, id",
            new MapSqlParameterSource("gym", gymId),
            (rs, i) -> new EquipmentRow(rs.getObject("id", UUID.class), rs.getObject("equipment_model_id", UUID.class), rs.getInt("quantity"), rs.getString("status"))
        );
    }

    /** Hängt ein Gerät in das Ziel-Gym um; liefert die neue Version. */
    public long moveEquipment(UUID equipmentId, UUID targetGymId, Instant now) {
        Long version = jdbc.queryForObject(
            "update gym_equipment set gym_id = :gym, version = version + 1, updated_at = :now where id = :id returning version",
            new MapSqlParameterSource().addValue("id", equipmentId).addValue("gym", targetGymId).addValue("now", Timestamp.from(now)),
            Long.class
        );
        return version == null ? 0 : version;
    }

    /** Gleiches Gerät im Ziel: höhere Anzahl gewinnt, ein verfügbares Gerät bleibt verfügbar; liefert die neue Version. */
    public long combineEquipment(UUID targetEquipmentId, int quantity, boolean available, Instant now) {
        Long version = jdbc.queryForObject(
            """
            update gym_equipment set quantity = greatest(quantity, :quantity),
              status = case when :available and status = 'removed' then 'available' else status end,
              version = version + 1, updated_at = :now
            where id = :id returning version""",
            new MapSqlParameterSource()
                .addValue("id", targetEquipmentId)
                .addValue("quantity", quantity)
                .addValue("available", available)
                .addValue("now", Timestamp.from(now)),
            Long.class
        );
        return version == null ? 0 : version;
    }

    /** Das doppelte Gerät bleibt im alten Gym als entfernt; Verweise darauf zeigen auf das Gerät im Ziel. Liefert seine neue Version. */
    public long retireDuplicate(UUID equipmentId, UUID targetEquipmentId, Instant now) {
        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("id", equipmentId)
            .addValue("target", targetEquipmentId)
            .addValue("now", Timestamp.from(now));
        Long version = jdbc.queryForObject(
            "update gym_equipment set status = 'removed', status_changed_at = :now, version = version + 1, updated_at = :now where id = :id returning version",
            params,
            Long.class
        );
        jdbc.update("update user_equipment_setting set gym_equipment_id = :target where gym_equipment_id = :id", params);
        jdbc.update("update gym_review_item set gym_equipment_id = :target where gym_equipment_id = :id", params);
        jdbc.update("update equipment_confirmation set gym_equipment_id = :target where gym_equipment_id = :id", params);
        return version == null ? 0 : version;
    }

    /** Verlauf, Meldungen und Prüfpunkte gehören danach zum Ziel; liefert die umgehängten Verlaufseinträge. */
    public List<UUID> moveHistory(UUID fromGymId, UUID toGymId) {
        MapSqlParameterSource params = new MapSqlParameterSource().addValue("from", fromGymId).addValue("to", toGymId);
        jdbc.update("update gym_abuse_report set gym_id = :to where gym_id = :from", params);
        jdbc.update("update gym_review_item set gym_id = :to where gym_id = :from", params);
        return jdbc.queryForList("update gym_change_log set gym_id = :to where gym_id = :from returning id", params, UUID.class);
    }

    /** Ausführbarkeit des alten Gyms entfällt; das Ziel rechnet neu. */
    public void dropExecutability(UUID gymId) {
        MapSqlParameterSource params = new MapSqlParameterSource("gym", gymId);
        jdbc.update("delete from gym_executable_exercise where gym_id = :gym", params);
    }

    /** Personen, deren festes Gym, Favoriten oder „zuletzt genutzt“ das Gym nennt. */
    public List<UUID> preferenceOwners(UUID gymId) {
        return jdbc.queryForList(
            """
            select p.owner_id from user_gym_preference p where p.home_gym_id = :gym
            union select p.owner_id from user_gym_preference p join user_gym_favorite f on f.preference_id = p.id where f.gym_id = :gym
            union select p.owner_id from user_gym_preference p join user_gym_last_used l on l.preference_id = p.id where l.gym_id = :gym""",
            new MapSqlParameterSource("gym", gymId),
            UUID.class
        );
    }
}
