package app.gymprint.gym.service.catalog;

import app.gymprint.gym.domain.GymSearchText;
import java.nio.charset.StandardCharsets;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import tools.jackson.databind.json.JsonMapper;

/**
 * Typmodelle (#135, ADR 0107): je Gerätetyp ein Gerätedatensatz mit Herkunft {@code type} und fester ID aus der Typ-ID
 * ({@link #modelId}). Ein Gerät aus einer Vorlage ist damit ein gewöhnliches Gym-Gerät, das auch offline über die
 * Warteschlange übernommen werden kann ({@code action: adopt}), und die Gerätesuche findet Gerätetypen wie Modelle.
 *
 * <p>Name, Art, Gewichtswerte und Prüfstatus folgen dem Typ; die notwendigen Übungen des Typs stehen mit Herkunft
 * {@code auto} am Datensatz (von Mitgliedern ergänzte bleiben). Ein abgeschalteter Typ macht sein Typmodell
 * „eingestellt“. Gym-Geräte ohne abweichende Werte folgen geänderten Gewichtswerten.
 */
public final class TypeModels {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private TypeModels() {}

    /** Feste ID des Typmodells eines Gerätetyps (UUID Version 3 aus der Typ-ID). */
    public static UUID modelId(String deviceTypeId) {
        return UUID.nameUUIDFromBytes(("gymprint:device-type:" + deviceTypeId).getBytes(StandardCharsets.UTF_8));
    }

    /** Zählungen eines Abgleichs. */
    public record Result(int created, int updated, int gyms) {}

    private record TypeRow(String id, String kindId, String nameDe, String nameEn, String synonyms, String weightKind, java.math.BigDecimal min, java.math.BigDecimal max, java.math.BigDecimal step, boolean active) {}

    /** Gleicht alle Typmodelle mit den Gerätetypen und ihren notwendigen Übungen ab. */
    public static Result sync(NamedParameterJdbcTemplate jdbc, Instant now) {
        List<TypeRow> types = jdbc.query(
            "select id, kind_id, name_de, name_en, synonyms::text, weight_kind, weight_min, weight_max, weight_step, active from device_type order by position",
            new MapSqlParameterSource(),
            (rs, i) ->
                new TypeRow(
                    rs.getString("id"),
                    rs.getString("kind_id"),
                    rs.getString("name_de"),
                    rs.getString("name_en"),
                    rs.getString(5),
                    rs.getString("weight_kind"),
                    rs.getBigDecimal("weight_min"),
                    rs.getBigDecimal("weight_max"),
                    rs.getBigDecimal("weight_step"),
                    rs.getBoolean("active")
                )
        );
        int created = 0;
        int updated = 0;
        java.util.Set<UUID> gyms = new java.util.HashSet<>();
        Timestamp at = Timestamp.from(now);
        for (TypeRow type : types) {
            UUID id = modelId(type.id());
            StringBuilder words = new StringBuilder(type.nameDe()).append(' ').append(type.nameEn());
            for (String synonym : JSON.readValue(type.synonyms(), String[].class)) {
                words.append(' ').append(synonym);
            }
            String searchName = GymSearchText.normalize(type.nameDe());
            String searchText = GymSearchText.normalize(words.toString());
            MapSqlParameterSource params = new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("now", at)
                .addValue("name", type.nameDe())
                .addValue("kind", type.kindId())
                .addValue("weightKind", type.weightKind())
                .addValue("min", type.min(), java.sql.Types.NUMERIC)
                .addValue("max", type.max(), java.sql.Types.NUMERIC)
                .addValue("step", type.step(), java.sql.Types.NUMERIC)
                .addValue("status", type.active() ? "current" : "discontinued")
                .addValue("searchName", searchName)
                .addValue("searchText", searchText)
                .addValue("deviceType", type.id());
            int changed = jdbc.update(
                """
                update equipment_model set version = version + 1, updated_at = :now, name = :name, type_id = :kind, weight_kind = :weightKind,
                  weight_min = :min, weight_max = :max, weight_step = :step, status = :status, search_name = :searchName, search_text = :searchText
                where id = :id and origin = 'type' and (name is distinct from :name or type_id is distinct from :kind
                  or weight_kind is distinct from :weightKind or weight_min is distinct from cast(:min as numeric)
                  or weight_max is distinct from cast(:max as numeric) or weight_step is distinct from cast(:step as numeric)
                  or status is distinct from :status or search_text is distinct from :searchText)""",
                params
            );
            if (changed > 0) {
                updated++;
                gyms.addAll(
                    jdbc.queryForList(
                        """
                        update gym_equipment set version = version + 1, updated_at = :now,
                          weight_min = case when weight_min_custom then weight_min else :min end,
                          weight_max = case when weight_max_custom then weight_max else :max end,
                          weight_step = case when weight_step_custom then weight_step else :step end
                        where equipment_model_id = :id returning gym_id""",
                        params,
                        UUID.class
                    )
                );
            } else if (
                jdbc.update(
                    """
                    insert into equipment_model (id, version, created_at, updated_at, name, type_id, weight_kind, weight_min, weight_max, weight_step, status,
                      origin, review_status, search_name, search_manufacturer, search_text, device_type_id, catalog_hold)
                    values (:id, 0, :now, :now, :name, :kind, :weightKind, :min, :max, :step, :status, 'type', 'reviewed', :searchName, '', :searchText,
                      :deviceType, false)
                    on conflict (id) do nothing""",
                    params
                ) >
                0
            ) {
                created++;
            }
            // Notwendige Übungen des Typs als „auto“; weggefallene Zuordnungen verschwinden, Ergänzungen der Mitglieder bleiben
            int removed = jdbc.update(
                """
                delete from equipment_model_exercise e where e.equipment_model_id = :id and e.origin = 'auto'
                  and not exists (select 1 from device_type_exercise d where d.device_type_id = :deviceType and d.exercise_id = e.exercise_id and d.role = 'required')""",
                params
            );
            int added = jdbc.update(
                """
                insert into equipment_model_exercise (equipment_model_id, exercise_id, origin, added_at)
                select :id, d.exercise_id, 'auto', :now from device_type_exercise d where d.device_type_id = :deviceType and d.role = 'required'
                on conflict do nothing""",
                params
            );
            if ((removed > 0 || added > 0) && changed == 0) {
                jdbc.update("update equipment_model set version = version + 1, updated_at = :now where id = :id", params);
                gyms.addAll(jdbc.queryForList("select distinct gym_id from gym_equipment where equipment_model_id = :id", params, UUID.class));
            }
        }
        for (UUID gym : gyms) {
            jdbc.update(
                """
                insert into gym_executability (gym_id, due_at) values (:gym, :now)
                on conflict (gym_id) do update set due_at = coalesce(gym_executability.due_at, excluded.due_at)""",
                new MapSqlParameterSource("gym", gym).addValue("now", at)
            );
        }
        return new Result(created, updated, gyms.size());
    }
}
