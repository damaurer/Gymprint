package app.gymprint.gym.repository;

import app.gymprint.gym.service.ExecutabilityRules.EquipmentRef;
import app.gymprint.gym.service.ExecutabilityRules.Executable;
import java.sql.Array;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.core.namedparam.SqlParameterSource;
import org.springframework.stereotype.Repository;

/**
 * Abfragen der Ausführbarkeit (#85, ADR 0058): Eingaben der Regel (gelistete Übungen, Geräte mit Übungen ihres
 * Datensatzes, Anpassungen je Gym), die abgeleitete Tabelle {@code gym_executable_exercise} und der Stand je Gym
 * ({@code gym_executability}: fällig, Bibliotheksversion). JDBC wegen Felder-Arrays und Sammel-Updates.
 */
@Repository
public class ExecutabilityStore {

    private final NamedParameterJdbcTemplate jdbc;

    public ExecutabilityStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Stand der Berechnung eines Gyms; {@code computedAt} leer = noch nie berechnet. */
    public record State(UUID gymId, Instant computedAt, Instant dueAt, Long libraryRevision) {}

    /** Merkt Gyms zur Neuberechnung vor; ein schon fälliges Gym behält seinen früheren Zeitpunkt (Entprellen). */
    public void markDue(Collection<UUID> gymIds, Instant dueAt) {
        if (gymIds.isEmpty()) {
            return;
        }
        jdbc.batchUpdate(
            """
            insert into gym_executability (gym_id, due_at) values (:gym, :due)
            on conflict (gym_id) do update set due_at = coalesce(gym_executability.due_at, excluded.due_at)""",
            gymIds
                .stream()
                .distinct()
                .sorted()
                .map(id -> (SqlParameterSource) new MapSqlParameterSource().addValue("gym", id).addValue("due", Timestamp.from(dueAt)))
                .toArray(SqlParameterSource[]::new)
        );
    }

    /** Sperrt den Stand eines Gyms für die Berechnung (legt ihn bei Bedarf an); leer, wenn es das Gym nicht gibt. */
    public Optional<State> lock(UUID gymId) {
        MapSqlParameterSource params = new MapSqlParameterSource("gym", gymId);
        jdbc.update("insert into gym_executability (gym_id) select id from gym where id = :gym on conflict (gym_id) do nothing", params);
        return jdbc
            .query(
                "select gym_id, computed_at, due_at, library_revision from gym_executability where gym_id = :gym for update",
                params,
                (rs, i) ->
                    new State(
                        rs.getObject("gym_id", UUID.class),
                        instant(rs.getTimestamp("computed_at")),
                        instant(rs.getTimestamp("due_at")),
                        rs.getObject("library_revision", Long.class)
                    )
            )
            .stream()
            .findFirst();
    }

    public Optional<State> state(UUID gymId) {
        return jdbc
            .query(
                "select gym_id, computed_at, due_at, library_revision from gym_executability where gym_id = :gym",
                new MapSqlParameterSource("gym", gymId),
                (rs, i) ->
                    new State(
                        rs.getObject("gym_id", UUID.class),
                        instant(rs.getTimestamp("computed_at")),
                        instant(rs.getTimestamp("due_at")),
                        rs.getObject("library_revision", Long.class)
                    )
            )
            .stream()
            .findFirst();
    }

    /**
     * Aktive Gyms, die neu zu rechnen sind: fällig, noch nie berechnet oder mit älterer Bibliotheksversion; fällige
     * zuerst.
     */
    public List<UUID> due(Instant now, long libraryRevision, int limit) {
        return jdbc.queryForList(
            """
            select g.id from gym g left join gym_executability s on s.gym_id = g.id
            where g.status = 'active'
              and (s.gym_id is null or s.computed_at is null or s.due_at <= :now or s.library_revision is distinct from :revision)
            order by s.due_at nulls last, g.id limit :limit""",
            new MapSqlParameterSource().addValue("now", Timestamp.from(now)).addValue("revision", libraryRevision).addValue("limit", limit),
            UUID.class
        );
    }

    public void finish(UUID gymId, Instant now, long libraryRevision) {
        jdbc.update(
            "update gym_executability set computed_at = :now, due_at = null, library_revision = :revision where gym_id = :gym",
            new MapSqlParameterSource().addValue("gym", gymId).addValue("now", Timestamp.from(now)).addValue("revision", libraryRevision)
        );
    }

    /**
     * Geräte eines Gyms mit wirksamem Status und den Übungen ihres Datensatzes, dazu die notwendigen Übungen der globalen
     * Zuordnung seines feinen Gerätetyps (#132, FR-11, ADR 0104; nur aktive Typen). Die Vereinigung nimmt keinem Gerät
     * eine Übung weg; Anpassungen je Gym wirken danach in {@code ExecutabilityRules} wie bisher.
     */
    public List<EquipmentRef> equipment(UUID gymId) {
        return jdbc.query(
            """
            select ge.id, ge.status, array_remove(array_agg(distinct x.exercise_id order by x.exercise_id), null) as exercise_ids
            from gym_equipment ge
            join equipment_model m on m.id = ge.equipment_model_id
            left join lateral (
              select e.exercise_id from equipment_model_exercise e where e.equipment_model_id = m.id
              union
              select d.exercise_id from device_type_exercise d join device_type t on t.id = d.device_type_id
              where d.device_type_id = m.device_type_id and d.role = 'required' and t.active
            ) x on true
            where ge.gym_id = :gym group by ge.id, ge.status order by ge.id""",
            new MapSqlParameterSource("gym", gymId),
            (rs, i) -> new EquipmentRef(rs.getObject("id", UUID.class).toString(), rs.getString("status"), strings(rs.getArray("exercise_ids")))
        );
    }

    /** Gespeicherte ausführbare Übungen eines Gyms, nach Übungs-ID. */
    public List<Executable> executable(UUID gymId) {
        return jdbc.query(
            "select exercise_id, equipment_ids, anywhere from gym_executable_exercise where gym_id = :gym",
            new MapSqlParameterSource("gym", gymId),
            (rs, i) -> new Executable(rs.getObject("exercise_id", UUID.class).toString(), sorted(strings(rs.getArray("equipment_ids"))), rs.getBoolean("anywhere"))
        )
            .stream()
            .sorted(java.util.Comparator.comparing(Executable::exerciseId))
            .toList();
    }

    /** Schreibt das neue Ergebnis: entfernt weggefallene Übungen, legt neue an und ändert geänderte. */
    public void replace(UUID gymId, Collection<String> removed, Collection<Executable> upserts, Instant now) {
        if (!removed.isEmpty()) {
            jdbc.update(
                "delete from gym_executable_exercise where gym_id = :gym and exercise_id in (:ids)",
                new MapSqlParameterSource().addValue("gym", gymId).addValue("ids", removed.stream().map(UUID::fromString).toList())
            );
        }
        if (upserts.isEmpty()) {
            return;
        }
        jdbc.batchUpdate(
            """
            insert into gym_executable_exercise (gym_id, exercise_id, equipment_ids, anywhere, computed_at)
            values (:gym, :exercise, cast(:equipment as uuid[]), :anywhere, :now)
            on conflict (gym_id, exercise_id) do update set equipment_ids = excluded.equipment_ids, anywhere = excluded.anywhere, computed_at = excluded.computed_at""",
            upserts
                .stream()
                .map(item ->
                    (SqlParameterSource) new MapSqlParameterSource()
                        .addValue("gym", gymId)
                        .addValue("exercise", UUID.fromString(item.exerciseId()))
                        .addValue("equipment", "{" + String.join(",", item.equipmentIds()) + "}")
                        .addValue("anywhere", item.anywhere())
                        .addValue("now", Timestamp.from(now))
                )
                .toArray(SqlParameterSource[]::new)
        );
    }

    /** Gyms mit Geräten dieser feinen Gerätetypen (#132: globale Zuordnung geändert). */
    public List<UUID> gymsWithDeviceTypes(Collection<String> deviceTypeIds) {
        if (deviceTypeIds.isEmpty()) {
            return List.of();
        }
        return jdbc.queryForList(
            """
            select distinct ge.gym_id from gym_equipment ge join equipment_model m on m.id = ge.equipment_model_id
            where m.device_type_id in (:types) order by 1""",
            new MapSqlParameterSource("types", deviceTypeIds),
            UUID.class
        );
    }

    /** Gyms mit Geräten dieser Datensätze (auch entfernte: ihr Wegfall ändert nichts, schadet aber nicht). */
    public List<UUID> gymsWithModels(Collection<UUID> modelIds) {
        if (modelIds.isEmpty()) {
            return List.of();
        }
        return jdbc.queryForList(
            "select distinct gym_id from gym_equipment where equipment_model_id in (:models) order by 1",
            new MapSqlParameterSource("models", modelIds),
            UUID.class
        );
    }

    /** Gyms, in denen die Übung ausführbar ist oder angepasst wurde. */
    public List<UUID> gymsWithExercise(UUID exerciseId) {
        return jdbc.queryForList(
            """
            select gym_id from gym_executable_exercise where exercise_id = :id
            union select gym_id from gym_exercise_override where exercise_id = :id order by 1""",
            new MapSqlParameterSource("id", exerciseId),
            UUID.class
        );
    }

    // --- Anpassungen je Gym (gym_exercise_override) ---

    /** Anpassung; {@code kind} leer = aufgehoben. */
    public record OverrideRow(UUID id, long version, UUID gymId, UUID exerciseId, UUID equipmentId, String kind, Instant updatedAt) {}

    private static final String OVERRIDE_COLUMNS = "id, version, gym_id, exercise_id, gym_equipment_id, kind, updated_at";

    private static OverrideRow override(java.sql.ResultSet rs, int i) throws SQLException {
        return new OverrideRow(
            rs.getObject("id", UUID.class),
            rs.getLong("version"),
            rs.getObject("gym_id", UUID.class),
            rs.getObject("exercise_id", UUID.class),
            rs.getObject("gym_equipment_id", UUID.class),
            rs.getString("kind"),
            rs.getTimestamp("updated_at").toInstant()
        );
    }

    public Optional<OverrideRow> findOverride(UUID id) {
        return jdbc
            .query("select " + OVERRIDE_COLUMNS + " from gym_exercise_override where id = :id", new MapSqlParameterSource("id", id), ExecutabilityStore::override)
            .stream()
            .findFirst();
    }

    /** Wirksame Anpassungen (mit Art) der Gyms, nach Gym und ID. */
    public List<OverrideRow> overrides(Collection<UUID> gymIds) {
        if (gymIds.isEmpty()) {
            return List.of();
        }
        return jdbc.query(
            "select " + OVERRIDE_COLUMNS + " from gym_exercise_override where gym_id in (:gyms) and kind is not null order by gym_id, id",
            new MapSqlParameterSource("gyms", gymIds),
            ExecutabilityStore::override
        );
    }

    /** Alle Anpassungen mit dieser Übung (Zusammenführen), auch aufgehobene. */
    public List<OverrideRow> overridesOfExercise(UUID exerciseId) {
        return jdbc.query(
            "select " + OVERRIDE_COLUMNS + " from gym_exercise_override where exercise_id = :id order by id",
            new MapSqlParameterSource("id", exerciseId),
            ExecutabilityStore::override
        );
    }

    /** Legt die Anpassung an oder ändert ihre Art; liefert die neue Version. */
    public long saveOverride(UUID id, UUID gymId, UUID exerciseId, UUID equipmentId, String kind, UUID changedBy, Instant now) {
        Long version = jdbc.queryForObject(
            """
            insert into gym_exercise_override (id, version, created_at, updated_at, gym_id, exercise_id, gym_equipment_id, kind, changed_by)
            values (:id, 0, :now, :now, :gym, :exercise, :equipment, :kind, :by)
            on conflict (id) do update set version = gym_exercise_override.version + 1, updated_at = :now, kind = :kind, changed_by = :by
            returning version""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("now", Timestamp.from(now))
                .addValue("gym", gymId)
                .addValue("exercise", exerciseId)
                .addValue("equipment", equipmentId)
                .addValue("kind", kind)
                .addValue("by", changedBy),
            Long.class
        );
        return version == null ? 0 : version;
    }

    public void deleteOverride(UUID id) {
        jdbc.update("delete from gym_exercise_override where id = :id", new MapSqlParameterSource("id", id));
    }

    /** Namen der Gyms mit einer wirksamen Anpassung dieser Übung (Löschschutz), höchstens 20. */
    public List<String> gymNamesWithOverride(UUID exerciseId) {
        return jdbc.queryForList(
            """
            select distinct g.name from gym g join gym_exercise_override o on o.gym_id = g.id
            where o.exercise_id = :id and o.kind is not null order by g.name limit 20""",
            new MapSqlParameterSource("id", exerciseId),
            String.class
        );
    }


    /** Wie {@link #gymNamesWithOverride} für alle Übungen mit mindestens einer Verwendung (#104, Prüfliste „Beschreibungen“). */
    public java.util.Map<UUID, Long> countGymsWithOverrideByExercise() {
        java.util.Map<UUID, Long> counts = new java.util.HashMap<>();
        jdbc.query("select exercise_id, count(distinct gym_id) from gym_exercise_override where kind is not null group by exercise_id", java.util.Map.of(), rs -> {
            counts.put(rs.getObject(1, UUID.class), rs.getLong(2));
        });
        return counts;
    }

    private static List<String> strings(Array array) throws SQLException {
        if (array == null) {
            return List.of();
        }
        Object[] values = (Object[]) array.getArray();
        List<String> result = new ArrayList<>(values.length);
        Arrays.stream(values).forEach(value -> result.add(value.toString()));
        return result;
    }

    private static List<String> sorted(List<String> values) {
        return values.stream().sorted().toList();
    }

    private static Instant instant(Timestamp timestamp) {
        return timestamp == null ? null : timestamp.toInstant();
    }
}
