package app.gymprint.gym.repository;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Änderungsverlauf, Missbrauchsmeldungen und Prüfpunkte der Gyms (#88, ADR 0061). JDBC wegen {@code jsonb} und
 * Blätterns über (Zeitpunkt, ID). Die Person ({@code changed_by}, {@code reported_by}, {@code subject_id}) verlässt
 * diese Klasse nur für die Auffälligkeitserkennung und die Moderation (#90), nie in einem Gym-DTO.
 */
@Repository
public class GymChangeStore {

    private final NamedParameterJdbcTemplate jdbc;

    public GymChangeStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ein Eintrag ohne Person; alte und neue Werte als JSON-Text. */
    public record ChangeRow(
        UUID id,
        long version,
        UUID gymId,
        UUID modelId,
        UUID equipmentId,
        Instant changedAt,
        String kind,
        String oldValue,
        String newValue,
        UUID undoneBy,
        UUID revertsId,
        String equipmentName,
        boolean byAdmin
    ) {}

    private static final String COLUMNS =
        "c.id, c.version, c.gym_id, c.equipment_model_id, c.gym_equipment_id, c.changed_at, c.kind, c.old_value::text as old_value, c.new_value::text as new_value, c.undone_by, c.reverts_id, em.name as equipment_name, c.by_admin";

    /** Mit der Bezeichnung des Geräts (aktueller Name des Datensatzes), damit Verlauf auch entfernte Geräte nennt. */
    private static final String FROM =
        " from gym_change_log c left join gym_equipment ge on ge.id = c.gym_equipment_id left join equipment_model em on em.id = coalesce(c.equipment_model_id, ge.equipment_model_id)";

    private static ChangeRow row(ResultSet rs, int i) throws SQLException {
        return new ChangeRow(
            rs.getObject("id", UUID.class),
            rs.getLong("version"),
            rs.getObject("gym_id", UUID.class),
            rs.getObject("equipment_model_id", UUID.class),
            rs.getObject("gym_equipment_id", UUID.class),
            rs.getTimestamp("changed_at").toInstant(),
            rs.getString("kind"),
            rs.getString("old_value"),
            rs.getString("new_value"),
            rs.getObject("undone_by", UUID.class),
            rs.getObject("reverts_id", UUID.class),
            rs.getString("equipment_name"),
            rs.getBoolean("by_admin")
        );
    }

    public void insert(
        UUID id,
        UUID gymId,
        UUID modelId,
        UUID equipmentId,
        UUID changedBy,
        Instant now,
        String kind,
        String oldValue,
        String newValue,
        UUID revertsId,
        boolean byAdmin
    ) {
        jdbc.update(
            """
            insert into gym_change_log (id, gym_id, equipment_model_id, gym_equipment_id, changed_by, changed_at, kind, old_value, new_value, reverts_id, by_admin)
            values (:id, :gym, :model, :equipment, :by, :now, :kind, cast(:old as jsonb), cast(:new as jsonb), :reverts, :admin)""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("gym", gymId)
                .addValue("model", modelId)
                .addValue("equipment", equipmentId)
                .addValue("by", changedBy)
                .addValue("now", Timestamp.from(now))
                .addValue("kind", kind)
                .addValue("old", oldValue)
                .addValue("new", newValue)
                .addValue("reverts", revertsId)
                .addValue("admin", byAdmin)
        );
    }

    public Optional<ChangeRow> find(UUID id) {
        return jdbc.query("select " + COLUMNS + FROM + " where c.id = :id", new MapSqlParameterSource("id", id), GymChangeStore::row).stream().findFirst();
    }

    /** Für das Rückgängig: sperrt den Eintrag, damit zwei gleichzeitige Rückgängig nicht beide durchgehen. */
    public Optional<ChangeRow> lock(UUID id) {
        return jdbc
            .query("select " + COLUMNS + FROM + " where c.id = :id for update of c", new MapSqlParameterSource("id", id), GymChangeStore::row)
            .stream()
            .findFirst();
    }

    /** Markiert den Eintrag als rückgängig gemacht; liefert die neue Version. */
    public long markUndone(UUID id, UUID undoneBy) {
        Long version = jdbc.queryForObject(
            "update gym_change_log set undone_by = :undone, version = version + 1 where id = :id returning version",
            new MapSqlParameterSource().addValue("id", id).addValue("undone", undoneBy),
            Long.class
        );
        return version == null ? 0 : version;
    }

    /**
     * Verlauf eines Gyms, neueste zuerst, blätternd vor ({@code beforeAt}, {@code beforeId}); optional nur ein Gerät.
     * {@code limit} + 1 Zeilen, damit der Aufrufer weiß, ob es weitergeht.
     */
    public List<ChangeRow> page(UUID gymId, UUID equipmentId, Instant beforeAt, UUID beforeId, int limit) {
        MapSqlParameterSource params = new MapSqlParameterSource().addValue("gym", gymId).addValue("limit", limit + 1);
        StringBuilder where = new StringBuilder("c.gym_id = :gym");
        if (equipmentId != null) {
            where.append(" and c.gym_equipment_id = :equipment");
            params.addValue("equipment", equipmentId);
        }
        if (beforeAt != null && beforeId != null) {
            where.append(" and (c.changed_at, c.id) < (:at, :beforeId)");
            params.addValue("at", Timestamp.from(beforeAt)).addValue("beforeId", beforeId);
        }
        return jdbc.query(
            "select " + COLUMNS + FROM + " where " + where + " order by c.changed_at desc, c.id desc limit :limit",
            params,
            GymChangeStore::row
        );
    }

    /** Die jüngsten Einträge je Gym (Erstbefüllung des Spiegels), höchstens {@code perGym} je Gym. */
    public List<ChangeRow> latest(Collection<UUID> gymIds, int perGym) {
        if (gymIds.isEmpty()) {
            return List.of();
        }
        return jdbc.query(
            """
            select * from (
              select %s, row_number() over (partition by c.gym_id order by c.changed_at desc, c.id desc) as n
              %s where c.gym_id in (:gyms)
            ) ranked where n <= :limit order by gym_id, changed_at, id""".formatted(COLUMNS, FROM),
            new MapSqlParameterSource().addValue("gyms", gymIds).addValue("limit", perGym),
            GymChangeStore::row
        );
    }

    /**
     * Einträge nach {@code after} am selben Objekt, die nicht zurückgenommen sind: am Gerät, an der Anpassung
     * (Gym, Übung, Gerät in den Werten) oder an den Stammdaten des Gyms.
     */
    public List<ChangeRow> later(ChangeRow entry, Collection<String> kinds) {
        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("gym", entry.gymId())
            .addValue("at", Timestamp.from(entry.changedAt()))
            .addValue("id", entry.id())
            .addValue("kinds", kinds);
        String target;
        if (entry.equipmentId() != null) {
            target = "c.gym_equipment_id = :equipment";
            params.addValue("equipment", entry.equipmentId());
        } else {
            target = "c.gym_equipment_id is null";
        }
        return jdbc.query(
            "select " + COLUMNS + FROM + " where c.gym_id = :gym and " + target +
            " and c.kind in (:kinds) and (c.changed_at, c.id) > (:at, :id) and c.undone_by is null order by c.changed_at, c.id",
            params,
            GymChangeStore::row
        );
    }

    // --- Auffälligkeiten (nur intern) ---

    /** Einträge einer Person seit {@code since} mit einer der Arten. */
    public int countByPerson(UUID person, Collection<String> kinds, Instant since) {
        Integer count = jdbc.queryForObject(
            "select count(*) from gym_change_log where changed_by = :person and kind in (:kinds) and changed_at >= :since",
            new MapSqlParameterSource().addValue("person", person).addValue("kinds", kinds).addValue("since", Timestamp.from(since)),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /** Statusmeldungen ({@code defective}, {@code removed}) einer Person seit {@code since}, offen oder erledigt. */
    public int countStatusReports(UUID person, String status, Instant since) {
        Integer count = jdbc.queryForObject(
            "select count(*) from equipment_status_report where reported_by = :person and reported_status = :status and reported_at >= :since",
            new MapSqlParameterSource().addValue("person", person).addValue("status", status).addValue("since", Timestamp.from(since)),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /** Verschiedene Geräte des Gyms, die seit {@code since} mit einer der Arten geändert wurden. */
    public int countChangedEquipment(UUID gymId, Collection<String> kinds, Instant since) {
        Integer count = jdbc.queryForObject(
            "select count(distinct gym_equipment_id) from gym_change_log where gym_id = :gym and gym_equipment_id is not null and kind in (:kinds) and changed_at >= :since",
            new MapSqlParameterSource().addValue("gym", gymId).addValue("kinds", kinds).addValue("since", Timestamp.from(since)),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /** Geräte des Gyms, die nicht entfernt sind. */
    public int countEquipment(UUID gymId) {
        Integer count = jdbc.queryForObject(
            "select count(*) from gym_equipment where gym_id = :gym and status <> 'removed'",
            new MapSqlParameterSource("gym", gymId),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /** Einträge eines Geräts seit {@code since} (älteste zuerst), für das Hin- und Herändern. */
    public List<ChangeRow> recentForEquipment(UUID equipmentId, Collection<String> kinds, Instant since) {
        return jdbc.query(
            "select " + COLUMNS + FROM + " where c.gym_equipment_id = :equipment and c.kind in (:kinds) and c.changed_at >= :since order by c.changed_at, c.id",
            new MapSqlParameterSource().addValue("equipment", equipmentId).addValue("kinds", kinds).addValue("since", Timestamp.from(since)),
            GymChangeStore::row
        );
    }

    /** Gibt es schon einen offenen Prüfpunkt dieser Art für dasselbe Ziel seit {@code since}? */
    public boolean openReviewExists(String kind, UUID gymId, UUID equipmentId, UUID subjectId, Instant since) {
        Boolean exists = jdbc.queryForObject(
            """
            select exists (select 1 from gym_review_item where kind = :kind and status = 'open' and created_at >= :since
              and gym_id is not distinct from :gym and gym_equipment_id is not distinct from :equipment
              and subject_id is not distinct from :subject)""",
            new MapSqlParameterSource()
                .addValue("kind", kind)
                .addValue("gym", gymId, java.sql.Types.OTHER)
                .addValue("equipment", equipmentId, java.sql.Types.OTHER)
                .addValue("subject", subjectId, java.sql.Types.OTHER)
                .addValue("since", Timestamp.from(since)),
            Boolean.class
        );
        return Boolean.TRUE.equals(exists);
    }

    public void insertReview(String kind, UUID gymId, UUID equipmentId, UUID subjectId, String detail, Instant now) {
        jdbc.update(
            """
            insert into gym_review_item (id, created_at, kind, gym_id, gym_equipment_id, subject_id, detail, status)
            values (:id, :now, :kind, :gym, :equipment, :subject, cast(:detail as jsonb), 'open')""",
            new MapSqlParameterSource()
                .addValue("id", UUID.randomUUID())
                .addValue("now", Timestamp.from(now))
                .addValue("kind", kind)
                .addValue("gym", gymId)
                .addValue("equipment", equipmentId)
                .addValue("subject", subjectId)
                .addValue("detail", detail)
        );
    }

    /** Offene Prüfpunkte der Auffälligkeitserkennung (Metrik, Administration in #90). */
    public long countOpenReviews() {
        Long count = jdbc.getJdbcTemplate().queryForObject("select count(*) from gym_review_item where status = 'open'", Long.class);
        return count == null ? 0 : count;
    }

    // --- Missbrauchsmeldungen ---

    /** Meldung für die Datenauskunft der meldenden Person. */
    public record AbuseReportRow(UUID id, UUID gymId, UUID changeId, String reason, String text, String status, Instant createdAt) {}

    /** Offene Meldung derselben Person zum selben Ziel (eine weitere ändert nur Grund und Text). */
    public Optional<UUID> openAbuseReport(UUID reporter, UUID gymId, UUID changeId) {
        return jdbc
            .queryForList(
                "select id from gym_abuse_report where reported_by = :by and gym_id = :gym and gym_change_id is not distinct from :change and status = 'open'",
                new MapSqlParameterSource().addValue("by", reporter).addValue("gym", gymId).addValue("change", changeId, java.sql.Types.OTHER),
                UUID.class
            )
            .stream()
            .findFirst();
    }

    public void insertAbuseReport(UUID id, UUID gymId, UUID changeId, UUID reporter, String reason, String text, Instant now) {
        jdbc.update(
            """
            insert into gym_abuse_report (id, created_at, updated_at, gym_id, gym_change_id, reported_by, reason, text, status)
            values (:id, :now, :now, :gym, :change, :by, :reason, :text, 'open')""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("now", Timestamp.from(now))
                .addValue("gym", gymId)
                .addValue("change", changeId)
                .addValue("by", reporter)
                .addValue("reason", reason)
                .addValue("text", text)
        );
    }

    public void updateAbuseReport(UUID id, String reason, String text, Instant now) {
        jdbc.update(
            "update gym_abuse_report set reason = :reason, text = :text, updated_at = :now where id = :id",
            new MapSqlParameterSource().addValue("id", id).addValue("reason", reason).addValue("text", text).addValue("now", Timestamp.from(now))
        );
    }

    public List<AbuseReportRow> abuseReportsBy(UUID reporter) {
        return jdbc.query(
            "select id, gym_id, gym_change_id, reason, text, status, created_at from gym_abuse_report where reported_by = :by order by created_at, id",
            new MapSqlParameterSource("by", reporter),
            (rs, i) ->
                new AbuseReportRow(
                    rs.getObject("id", UUID.class),
                    rs.getObject("gym_id", UUID.class),
                    rs.getObject("gym_change_id", UUID.class),
                    rs.getString("reason"),
                    rs.getString("text"),
                    rs.getString("status"),
                    rs.getTimestamp("created_at").toInstant()
                )
        );
    }

    /** Offene Missbrauchsmeldungen, optional nur die älter als {@code olderThan} (Metriken, docs/03 B6). */
    public long countOpenAbuseReports(Instant olderThan) {
        Long count = olderThan == null
            ? jdbc.getJdbcTemplate().queryForObject("select count(*) from gym_abuse_report where status = 'open'", Long.class)
            : jdbc.queryForObject(
                "select count(*) from gym_abuse_report where status = 'open' and created_at < :before",
                new MapSqlParameterSource("before", Timestamp.from(olderThan)),
                Long.class
            );
        return count == null ? 0 : count;
    }

    /** Kontolöschung: Meldungen und Prüfpunkte bleiben für die Moderation, der Personenbezug geht (E-19). */
    public void anonymize(UUID userId) {
        MapSqlParameterSource params = new MapSqlParameterSource("user", userId);
        jdbc.update("update gym_abuse_report set reported_by = null where reported_by = :user", params);
        jdbc.update("update gym_review_item set subject_id = null where subject_id = :user", params);
        jdbc.update("delete from gym_moderation_subject where user_id = :user", params);
    }
}
