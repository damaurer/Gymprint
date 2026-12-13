package app.gymprint.gym.repository;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen und Nebentabellen der Geräte (#83, ADR 0056): Gerätesuche mit Trigrammen und Verbreitung, Dublettenkandidaten,
 * Weitergabe von Datensatzwerten an die Gym-Geräte, Bestätigungen, Änderungsverlauf, Prüfpunkte und das Umhängen von
 * Übungen. JDBC statt JPA wegen Trigrammen, Sammel-Updates und {@code jsonb}.
 *
 * <p>Gerätedatensätze sind für alle Angemeldeten lesbar; die Verbreitung zählt nur Gyms, ohne zu sagen, welche.
 */
@Repository
public class EquipmentStore {

    private final NamedParameterJdbcTemplate jdbc;

    public EquipmentStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Treffer der Gerätesuche. */
    public record ModelHit(UUID id, int gymCount, boolean sameProvider) {}

    /** Gym-Gerät nach einer Sammeländerung: neue Version für die Änderungsfolge. */
    public record TouchedEquipment(UUID id, UUID gymId, long version) {}

    /**
     * Gerätesuche (FA-GYM-08): Jedes Wort der Anfrage muss ungefähr oder als Teilwort in Bezeichnung, Hersteller- oder
     * Modelltext vorkommen. Rangfolge: erst Datensätze aus Gyms des Anbieters {@code providerId}, dann nach Verbreitung
     * (Gyms mit dem Gerät, ohne entfernte), dann nach Ähnlichkeit und Name.
     */
    public List<ModelHit> search(String query, String typeId, UUID providerId, int offset, int limit) {
        return search(query, typeId, providerId, null, null, offset, limit);
    }

    /**
     * Gerätesuche beim Einrichten (#135): Modelle der Hersteller, die dem Gym {@code gymId} zugewiesen sind, stehen vor
     * allen anderen; eingestellte Modelle bleiben wählbar.
     */
    public List<ModelHit> search(String query, String typeId, UUID providerId, UUID gymId, int offset, int limit) {
        return search(query, typeId, providerId, gymId, null, offset, limit);
    }

    /**
     * Wie {@link #search(String, String, UUID, int, int)}; {@code reviewStatus} leer = ohne verworfene und
     * zusammengeführte (Gerätesuche der Mitglieder), {@code all} = alle (Gerätekatalog der Administration, #90), sonst
     * genau dieser Prüfstatus.
     */
    public List<ModelHit> search(String query, String typeId, UUID providerId, String reviewStatus, int offset, int limit) {
        return search(query, typeId, providerId, null, reviewStatus, offset, limit);
    }

    private List<ModelHit> search(String query, String typeId, UUID providerId, UUID gymId, String reviewStatus, int offset, int limit) {
        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("offset", offset)
            .addValue("limit", limit)
            .addValue("provider", providerId)
            .addValue("gym", gymId);
        StringBuilder where = new StringBuilder("true");
        if (reviewStatus == null) {
            // Herstellermodelle mit unbekanntem Gerätetyp wirken erst nach Freigabe (#133, FA-HERST-05)
            where.append(" and m.review_status not in ('discarded', 'merged') and not m.catalog_hold");
        } else if (!"all".equals(reviewStatus)) {
            params.addValue("review", reviewStatus);
            where.append(" and m.review_status = :review");
        }
        String similarity = "0";
        if (!query.isEmpty()) {
            params.addValue("q", query);
            String[] words = query.split(" ");
            for (int i = 0; i < words.length && i < 10; i++) {
                params.addValue("w" + i, words[i]).addValue("l" + i, "%" + words[i] + "%");
                where.append(" and (:w").append(i).append(" <% m.search_text or m.search_text like :l").append(i).append(")");
            }
            similarity = "word_similarity(:q, m.search_text)";
        }
        if (typeId != null) {
            params.addValue("type", typeId);
            where.append(" and m.type_id = :type");
        }
        String sql =
            """
            select m.id,
              (select count(distinct ge.gym_id) from gym_equipment ge where ge.equipment_model_id = m.id and ge.status <> 'removed') as gym_count,
              (cast(:provider as uuid) is not null and exists (select 1 from gym_equipment ge join gym g on g.id = ge.gym_id
                 where ge.equipment_model_id = m.id and ge.status <> 'removed' and g.provider_id = cast(:provider as uuid))) as same_provider,
              (cast(:gym as uuid) is not null and m.manufacturer_id is not null and exists (select 1 from gym_manufacturer gm
                 where gm.gym_id = cast(:gym as uuid) and gm.manufacturer_id = m.manufacturer_id)) as gym_manufacturer,
              %s as score, m.name
            from equipment_model m where %s
            order by gym_manufacturer desc, same_provider desc, gym_count desc, score desc, m.name, m.id offset :offset limit :limit""".formatted(similarity, where);
        return jdbc.query(sql, params, (rs, i) -> new ModelHit(rs.getObject("id", UUID.class), rs.getInt("gym_count"), rs.getBoolean("same_provider")));
    }

    /** Zahl der Gyms, in denen das Gerät steht (ohne entfernte). */
    public Map<UUID, Integer> gymCounts(Collection<UUID> modelIds) {
        Map<UUID, Integer> counts = new HashMap<>();
        if (modelIds.isEmpty()) {
            return counts;
        }
        jdbc.query(
            "select equipment_model_id, count(distinct gym_id) as n from gym_equipment where equipment_model_id in (:ids) and status <> 'removed' group by equipment_model_id",
            new MapSqlParameterSource("ids", modelIds),
            rs -> {
                counts.put(rs.getObject("equipment_model_id", UUID.class), rs.getInt("n"));
            }
        );
        return counts;
    }

    /**
     * Mögliche Dubletten eines Datensatzes: ähnliche Bezeichnung (Trigramme ab {@code threshold}), gleiche Art und
     * gleicher Herstellertext (normalisiert, auch beide leer).
     */
    public List<UUID> duplicates(UUID modelId, String searchName, String typeId, String searchManufacturer, double threshold, int limit) {
        return jdbc.queryForList(
            """
            select m.id from equipment_model m
            where m.id <> :id and m.review_status not in ('discarded', 'merged') and not m.catalog_hold and m.type_id = :type and m.search_manufacturer = :manufacturer and similarity(m.search_name, :name) >= :threshold
            order by similarity(m.search_name, :name) desc, m.id limit :limit""",
            new MapSqlParameterSource()
                .addValue("id", modelId)
                .addValue("type", typeId)
                .addValue("manufacturer", searchManufacturer)
                .addValue("name", searchName)
                .addValue("threshold", threshold)
                .addValue("limit", limit),
            UUID.class
        );
    }

    /** Prüfpunkt für Administratoren: mögliche Dublette unter den Mitgliederdatensätzen (Prüfliste in #90). */
    public void insertDuplicateReview(UUID modelId, UUID suggestedId, Instant now) {
        jdbc.update(
            "insert into catalog_review_item (id, created_at, kind, equipment_model_id, suggested_model_id, status) values (:id, :now, 'member-duplicate', :model, :suggested, 'open')",
            new MapSqlParameterSource()
                .addValue("id", UUID.randomUUID())
                .addValue("now", Timestamp.from(now))
                .addValue("model", modelId)
                .addValue("suggested", suggestedId)
        );
    }

    public void insertConfirmation(UUID equipmentId, UUID confirmedBy, String kind, Instant now) {
        jdbc.update(
            "insert into equipment_confirmation (id, gym_equipment_id, confirmed_by, kind, confirmed_at) values (:id, :equipment, :by, :kind, :now)",
            new MapSqlParameterSource()
                .addValue("id", UUID.randomUUID())
                .addValue("equipment", equipmentId)
                .addValue("by", confirmedBy)
                .addValue("kind", kind)
                .addValue("now", Timestamp.from(now))
        );
    }

    /**
     * Gibt geänderte Gewichtswerte des Datensatzes an alle Gym-Geräte weiter, deren Wert nicht abweichend ist (FR-19),
     * und erhöht bei allen Geräten des Datensatzes die Version (Bezeichnung und Übungen stehen in ihrem Stand).
     */
    public List<TouchedEquipment> propagate(UUID modelId, BigDecimal min, BigDecimal max, BigDecimal step, Instant now) {
        return jdbc.query(
            """
            update gym_equipment set version = version + 1, updated_at = :now,
              weight_min = case when weight_min_custom then weight_min else :min end,
              weight_max = case when weight_max_custom then weight_max else :max end,
              weight_step = case when weight_step_custom then weight_step else :step end
            where equipment_model_id = :model returning id, gym_id, version""",
            new MapSqlParameterSource()
                .addValue("model", modelId)
                .addValue("min", min, java.sql.Types.NUMERIC)
                .addValue("max", max, java.sql.Types.NUMERIC)
                .addValue("step", step, java.sql.Types.NUMERIC)
                .addValue("now", Timestamp.from(now)),
            (rs, i) -> new TouchedEquipment(rs.getObject("id", UUID.class), rs.getObject("gym_id", UUID.class), rs.getLong("version"))
        );
    }

    /**
     * Zusammenführen zweier Datensätze (#90): alle Gym-Geräte von {@code sourceId} zeigen danach auf {@code targetId}.
     * Ihre Gewichtswerte bleiben; wo sie vom Ziel abweichen, gelten sie danach als abweichend ({@code *_custom}).
     */
    public List<TouchedEquipment> repointModel(UUID sourceId, UUID targetId, BigDecimal min, BigDecimal max, BigDecimal step, Instant now) {
        return jdbc.query(
            """
            update gym_equipment set version = version + 1, updated_at = :now, equipment_model_id = :target,
              weight_min_custom = weight_min_custom or weight_min is distinct from cast(:min as numeric),
              weight_max_custom = weight_max_custom or weight_max is distinct from cast(:max as numeric),
              weight_step_custom = weight_step_custom or weight_step is distinct from cast(:step as numeric)
            where equipment_model_id = :source returning id, gym_id, version""",
            new MapSqlParameterSource()
                .addValue("source", sourceId)
                .addValue("target", targetId)
                .addValue("min", min, java.sql.Types.NUMERIC)
                .addValue("max", max, java.sql.Types.NUMERIC)
                .addValue("step", step, java.sql.Types.NUMERIC)
                .addValue("now", Timestamp.from(now)),
            (rs, i) -> new TouchedEquipment(rs.getObject("id", UUID.class), rs.getObject("gym_id", UUID.class), rs.getLong("version"))
        );
    }

    /** Gym-Geräte eines Datensatzes überhaupt, auch entfernte (Verwerfen nur ohne). */
    public long countEquipmentOfModel(UUID modelId) {
        Long count = jdbc.queryForObject("select count(*) from gym_equipment where equipment_model_id = :model", new MapSqlParameterSource("model", modelId), Long.class);
        return count == null ? 0 : count;
    }

    /** Offene Prüfpunkte zu Datensätzen: Datensatz und vorgeschlagene Dublette. */
    public record CatalogReviewRow(UUID id, UUID modelId, UUID suggestedId) {}

    public List<CatalogReviewRow> openCatalogReviews(Collection<UUID> modelIds) {
        if (modelIds.isEmpty()) {
            return List.of();
        }
        return jdbc.query(
            "select id, equipment_model_id, suggested_model_id from catalog_review_item where status = 'open' and kind = 'member-duplicate' and equipment_model_id in (:models) order by created_at, id",
            new MapSqlParameterSource("models", modelIds),
            (rs, i) -> new CatalogReviewRow(rs.getObject("id", UUID.class), rs.getObject("equipment_model_id", UUID.class), rs.getObject("suggested_model_id", UUID.class))
        );
    }

    /**
     * Schließt offene Dubletten-Prüfpunkte, in denen der Datensatz vorkommt ({@code approved} oder {@code dismissed}).
     * Beim Verwerfen und Zusammenführen ({@code dismissed}) fallen auch seine Vorschläge für Gerätetyp und Hersteller
     * weg (#132); Freigeben lässt sie offen, sie sind eine eigene Entscheidung.
     */
    public void closeCatalogReviews(UUID modelId, String status) {
        jdbc.update(
            """
            update catalog_review_item set status = :status, closed_at = now() where status = 'open'
              and ((kind = 'member-duplicate' and (equipment_model_id = :model or suggested_model_id = :model))
                or (:status = 'dismissed' and equipment_model_id = :model))""",
            new MapSqlParameterSource().addValue("model", modelId).addValue("status", status)
        );
    }

    /** Ungeprüfte Datensätze, neueste zuerst (Prüfliste, #90). */
    public List<UUID> unreviewedModels(int limit) {
        return jdbc.queryForList(
            "select id from equipment_model where review_status = 'unreviewed' and not catalog_hold order by created_at desc, id limit :limit",
            new MapSqlParameterSource("limit", limit),
            UUID.class
        );
    }

    public long countUnreviewedModels() {
        Long count = jdbc.getJdbcTemplate().queryForObject("select count(*) from equipment_model where review_status = 'unreviewed' and not catalog_hold", Long.class);
        return count == null ? 0 : count;
    }

    /** Öffentliches Gym, in dem der Datensatz zuerst erfasst wurde (Name und Ort; Homegyms nie). */
    public record FirstGym(UUID modelId, UUID gymId, String name, String city) {}

    public Map<UUID, FirstGym> firstPublicGyms(Collection<UUID> modelIds) {
        Map<UUID, FirstGym> result = new java.util.HashMap<>();
        if (modelIds.isEmpty()) {
            return result;
        }
        jdbc.query(
            """
            select distinct on (ge.equipment_model_id) ge.equipment_model_id, g.id, g.name, g.city
            from gym_equipment ge join gym g on g.id = ge.gym_id
            where ge.equipment_model_id in (:models) and g.kind = 'public'
            order by ge.equipment_model_id, ge.created_at, ge.id""",
            new MapSqlParameterSource("models", modelIds),
            rs -> {
                UUID model = rs.getObject(1, UUID.class);
                result.put(model, new FirstGym(model, rs.getObject(2, UUID.class), rs.getString(3), rs.getString(4)));
            }
        );
        return result;
    }

    /** Erhöht die Version aller Gym-Geräte der Datensätze, ohne Werte zu ändern (z. B. nach Umhängen von Übungen). */
    public List<TouchedEquipment> touch(Collection<UUID> modelIds, Instant now) {
        if (modelIds.isEmpty()) {
            return List.of();
        }
        return jdbc.query(
            "update gym_equipment set version = version + 1, updated_at = :now where equipment_model_id in (:models) returning id, gym_id, version",
            new MapSqlParameterSource().addValue("models", modelIds).addValue("now", Timestamp.from(now)),
            (rs, i) -> new TouchedEquipment(rs.getObject("id", UUID.class), rs.getObject("gym_id", UUID.class), rs.getLong("version"))
        );
    }

    /**
     * Hängt eine Übung in allen Datensätzen um (Zusammenführen, FA-EXER-09). Hat ein Datensatz das Ziel schon, fällt
     * der alte Verweis weg. Liefert die geänderten Datensätze; deren Version steigt.
     */
    public List<UUID> reassignExercise(UUID from, UUID to, Instant now) {
        MapSqlParameterSource params = new MapSqlParameterSource().addValue("from", from).addValue("to", to).addValue("now", Timestamp.from(now));
        List<UUID> models = jdbc.queryForList("select equipment_model_id from equipment_model_exercise where exercise_id = :from order by 1", params, UUID.class);
        if (models.isEmpty()) {
            return models;
        }
        jdbc.update(
            """
            delete from equipment_model_exercise e where e.exercise_id = :from
              and exists (select 1 from equipment_model_exercise t where t.equipment_model_id = e.equipment_model_id and t.exercise_id = :to)""",
            params
        );
        jdbc.update("update equipment_model_exercise set exercise_id = :to where exercise_id = :from", params);
        jdbc.update("update equipment_model set version = version + 1, updated_at = :now where id in (:models)", params.addValue("models", models));
        return models;
    }

    /**
     * Entfernt eine Übung aus allen Datensätzen (vor dem Löschen einer eigenen Übung mit dem Konto). Liefert die
     * geänderten Datensätze; deren Version steigt.
     */
    public List<UUID> removeExercise(UUID exerciseId, Instant now) {
        MapSqlParameterSource params = new MapSqlParameterSource().addValue("id", exerciseId).addValue("now", Timestamp.from(now));
        List<UUID> models = jdbc.queryForList("delete from equipment_model_exercise where exercise_id = :id returning equipment_model_id", params, UUID.class);
        if (!models.isEmpty()) {
            jdbc.update("update equipment_model set version = version + 1, updated_at = :now where id in (:models)", params.addValue("models", models));
        }
        return models.stream().sorted().toList();
    }

    /** Bezeichnungen der Datensätze mit der Übung (Löschschutz) und ihre Zahl (Prüfliste). */
    public List<String> modelNamesUsing(UUID exerciseId) {
        return jdbc.queryForList(
            "select m.name from equipment_model m join equipment_model_exercise e on e.equipment_model_id = m.id where e.exercise_id = :id and not (m.origin = 'type' and e.origin = 'auto') order by m.name limit 20",
            new MapSqlParameterSource("id", exerciseId),
            String.class
        );
    }

    public long countModelsUsing(UUID exerciseId) {
        Long count = jdbc.queryForObject("select count(*) from equipment_model_exercise e where e.exercise_id = :id and not (e.origin = 'auto' and exists (select 1 from equipment_model t where t.id = e.equipment_model_id and t.origin = 'type'))", new MapSqlParameterSource("id", exerciseId), Long.class);
        return count == null ? 0 : count;
    }

    /**
     * Wie {@link #countModelsUsing} für alle Übungen mit mindestens einer Verwendung (#104, Prüfliste „Beschreibungen“).
     * Pflichtübungen der Typmodelle (#135, ADR 0107) sind Katalogdaten, keine Verwendung, und zählen in allen drei Abfragen nicht.
     */
    public java.util.Map<UUID, Long> countModelsByExercise() {
        java.util.Map<UUID, Long> counts = new java.util.HashMap<>();
        jdbc.query("select e.exercise_id, count(*) from equipment_model_exercise e where not (e.origin = 'auto' and exists (select 1 from equipment_model t where t.id = e.equipment_model_id and t.origin = 'type')) group by e.exercise_id", java.util.Map.of(), rs -> {
            counts.put(rs.getObject(1, UUID.class), rs.getLong(2));
        });
        return counts;
    }

    /** Offene eigene Meldungen der Person zu diesen Geräten: Gerät → gemeldeter Status. */
    public Map<UUID, String> openReports(UUID reporter, Collection<UUID> equipmentIds) {
        Map<UUID, String> reports = new HashMap<>();
        if (equipmentIds.isEmpty() || reporter == null) {
            return reports;
        }
        jdbc.query(
            """
            select gym_equipment_id, reported_status from equipment_status_report
            where reported_by = :reporter and gym_equipment_id in (:ids) and closed_at is null and effective_at is null""",
            new MapSqlParameterSource().addValue("reporter", reporter).addValue("ids", equipmentIds),
            rs -> {
                reports.put(rs.getObject("gym_equipment_id", UUID.class), rs.getString("reported_status"));
            }
        );
        return reports;
    }

    /**
     * Offener Stand der Meldungen je Gerät (#87): zuletzt gemeldeter Status, älteste offene Meldung (ab ihr läuft die
     * Wartezeit) und ob andere als {@code viewer} gemeldet haben. Personen stehen nicht im Ergebnis.
     */
    public record Pending(String status, Instant since, boolean byOthers) {}

    public Map<UUID, Pending> pendingReports(UUID viewer, Collection<UUID> equipmentIds) {
        Map<UUID, Pending> pending = new HashMap<>();
        if (equipmentIds.isEmpty()) {
            return pending;
        }
        jdbc.query(
            """
            select gym_equipment_id,
              (array_agg(reported_status order by reported_at desc, id desc))[1] as status,
              min(reported_at) as since,
              bool_or(reported_by is null or reported_by <> cast(:viewer as uuid)) as by_others
            from equipment_status_report
            where gym_equipment_id in (:ids) and closed_at is null and effective_at is null
            group by gym_equipment_id""",
            new MapSqlParameterSource().addValue("viewer", viewer).addValue("ids", equipmentIds),
            rs -> {
                pending.put(
                    rs.getObject("gym_equipment_id", UUID.class),
                    new Pending(rs.getString("status"), rs.getTimestamp("since").toInstant(), rs.getBoolean("by_others"))
                );
            }
        );
        return pending;
    }

    /**
     * Bezug einer Person zu einem Gym (ADR 0119): festes Gym oder Favorit.
     * Nur solche Personen zählen als Stimme, wenn ein Gerät „nicht mehr da“ bzw. „falsch zugeordnet“ ist.
     */
    private static final String HAS_GYM_TIE =
        """
        exists (select 1 from user_gym_preference p where p.id = %1$s and (p.home_gym_id = %2$s
          or exists (select 1 from user_gym_favorite f where f.preference_id = p.id and f.gym_id = %2$s)))""";

    /** Gyms, zu denen die Person einen Bezug hat (siehe {@link #HAS_GYM_TIE}). */
    public Set<UUID> tiedGyms(UUID person) {
        Set<UUID> gyms = new java.util.HashSet<>();
        if (person == null) {
            return gyms;
        }
        jdbc.query(
            """
            select home_gym_id as gym_id from user_gym_preference where id = :person and home_gym_id is not null
            union select f.gym_id from user_gym_favorite f where f.preference_id = :person""",
            new MapSqlParameterSource("person", person),
            rs -> {
                gyms.add(rs.getObject("gym_id", UUID.class));
            }
        );
        return gyms;
    }

    /**
     * Offene Stimmen zum Entfernen je Gerät (ADR 0119): verschiedene Personen mit offener Meldung „nicht mehr da“ und
     * Bezug zum Gym des Geräts. Personen stehen nicht im Ergebnis.
     */
    public Map<UUID, Integer> removalVotes(Collection<UUID> equipmentIds) {
        Map<UUID, Integer> votes = new HashMap<>();
        if (equipmentIds.isEmpty()) {
            return votes;
        }
        jdbc.query(
            """
            select r.gym_equipment_id, count(distinct r.reported_by) as votes
            from equipment_status_report r join gym_equipment e on e.id = r.gym_equipment_id
            where r.gym_equipment_id in (:ids) and r.closed_at is null and r.effective_at is null and r.reported_status = 'removed'
              and r.reported_by is not null and\s""" +
            HAS_GYM_TIE.formatted("r.reported_by", "e.gym_id") +
            "\n            group by r.gym_equipment_id",
            new MapSqlParameterSource("ids", equipmentIds),
            rs -> {
                votes.put(rs.getObject("gym_equipment_id", UUID.class), rs.getInt("votes"));
            }
        );
        return votes;
    }

    /**
     * Wer ein Gerät hinzugefügt hat (ADR 0119): Person des jüngsten nicht zurückgenommenen Eintrags
     * {@code equipment-added} je Gerät, ohne Einträge der Administration. Nur intern, nie nach außen.
     */
    public Map<UUID, UUID> addedBy(Collection<UUID> equipmentIds) {
        Map<UUID, UUID> added = new HashMap<>();
        if (equipmentIds.isEmpty()) {
            return added;
        }
        jdbc.query(
            """
            select distinct on (gym_equipment_id) gym_equipment_id, changed_by from gym_change_log
            where gym_equipment_id in (:ids) and kind = 'equipment-added' and undone_by is null and not by_admin
            order by gym_equipment_id, changed_at desc, id desc""",
            new MapSqlParameterSource("ids", equipmentIds),
            rs -> {
                UUID by = rs.getObject("changed_by", UUID.class);
                if (by != null) {
                    added.put(rs.getObject("gym_equipment_id", UUID.class), by);
                }
            }
        );
        return added;
    }

    /** Kontolöschung: Beiträge bleiben, der Personenbezug geht (E-19). Ändert nichts Synchronisiertes. */
    public void anonymize(UUID userId) {
        MapSqlParameterSource params = new MapSqlParameterSource("user", userId);
        jdbc.update("update equipment_model set created_by = null where created_by = :user", params);
        jdbc.update("update equipment_model_exercise set added_by = null where added_by = :user", params);
        jdbc.update("update equipment_confirmation set confirmed_by = null where confirmed_by = :user", params);
        jdbc.update("update equipment_status_report set reported_by = null where reported_by = :user", params);
        jdbc.update("update gym_change_log set changed_by = null where changed_by = :user", params);
        jdbc.update("update gym_exercise_override set changed_by = null where changed_by = :user", params);
    }
}
