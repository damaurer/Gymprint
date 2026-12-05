package app.gymprint.gym.repository;

import java.security.SecureRandom;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen der Moderation (#90, ADR 0063): offene Missbrauchsmeldungen und Prüfpunkte öffentlicher Gyms, Pseudonyme
 * und Zählungen je Person. Personen verlassen diese Klasse nur als Pseudonym oder als Zahl; Homegyms erscheinen nie
 * (ADR 0062).
 */
@Repository
public class GymModerationStore {

    /** Zeichen der Pseudonyme ohne leicht verwechselbare (0/O, 1/I/L). */
    private static final char[] ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ".toCharArray();
    private static final int PSEUDONYM_LENGTH = 6;

    private final NamedParameterJdbcTemplate jdbc;
    private final SecureRandom random = new SecureRandom();

    public GymModerationStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // --- Pseudonyme ---

    /** Stabiles Pseudonym je Person; beim ersten Bedarf zufällig vergeben ({@code P-XXXXXX}). */
    public String pseudonym(UUID person) {
        Optional<String> existing = findPseudonym(person);
        if (existing.isPresent()) {
            return existing.get();
        }
        for (int attempt = 0; attempt < 5; attempt++) {
            // „on conflict do nothing“ ohne Ziel: Eine Kollision des Pseudonyms darf keinen Fehler werfen, sonst bricht
            // PostgreSQL die ganze Transaktion der Moderation ab; danach neu würfeln
            jdbc.update(
                "insert into gym_moderation_subject (user_id, pseudonym, created_at) values (:user, :pseudonym, now()) on conflict do nothing",
                new MapSqlParameterSource().addValue("user", person).addValue("pseudonym", "P-" + randomCode())
            );
            existing = findPseudonym(person);
            if (existing.isPresent()) {
                return existing.get();
            }
        }
        throw new IllegalStateException("pseudonym");
    }

    private Optional<String> findPseudonym(UUID person) {
        return jdbc
            .queryForList("select pseudonym from gym_moderation_subject where user_id = :user", new MapSqlParameterSource("user", person), String.class)
            .stream()
            .findFirst();
    }

    /** Person zu einem Pseudonym, nur für Ausschluss und Zählungen. */
    public Optional<UUID> person(String pseudonym) {
        return jdbc
            .queryForList("select user_id from gym_moderation_subject where pseudonym = :pseudonym", new MapSqlParameterSource("pseudonym", pseudonym), UUID.class)
            .stream()
            .findFirst();
    }

    private String randomCode() {
        StringBuilder code = new StringBuilder(PSEUDONYM_LENGTH);
        for (int i = 0; i < PSEUDONYM_LENGTH; i++) {
            code.append(ALPHABET[random.nextInt(ALPHABET.length)]);
        }
        return code.toString();
    }

    /** Einträge im Verlauf je Person (für „dieselbe Person: n weitere Änderungen“). */
    public Map<UUID, Long> changeCounts(Collection<UUID> persons) {
        Map<UUID, Long> counts = new HashMap<>();
        if (persons.isEmpty()) {
            return counts;
        }
        jdbc.query(
            "select changed_by, count(*) as n from gym_change_log where changed_by in (:persons) and not by_admin group by changed_by",
            new MapSqlParameterSource("persons", persons),
            rs -> {
                counts.put(rs.getObject("changed_by", UUID.class), rs.getLong("n"));
            }
        );
        return counts;
    }

    // --- Missbrauchsmeldungen ---

    /** Offene Meldung mit Gym und, falls vorhanden, der gemeldeten Änderung samt ihrer Person (nur intern). */
    public record ReportRow(
        UUID id,
        Instant createdAt,
        UUID gymId,
        String gymName,
        String gymCity,
        String gymStatus,
        UUID changeId,
        String reason,
        String text,
        UUID changedBy
    ) {}

    private static final String REPORT_SELECT = """
        select r.id, r.created_at, r.gym_id, g.name as gym_name, g.city as gym_city, g.status as gym_status, r.gym_change_id,
          r.reason, r.text, c.changed_by
        from gym_abuse_report r join gym g on g.id = r.gym_id left join gym_change_log c on c.id = r.gym_change_id
        where g.kind = 'public'""";

    public List<ReportRow> openReports(int limit) {
        return jdbc.query(
            REPORT_SELECT + " and r.status = 'open' order by r.created_at, r.id limit :limit",
            new MapSqlParameterSource("limit", limit),
            GymModerationStore::report
        );
    }

    public Optional<ReportRow> lockReport(UUID id) {
        return jdbc
            .query(REPORT_SELECT + " and r.id = :id for update of r", new MapSqlParameterSource("id", id), GymModerationStore::report)
            .stream()
            .findFirst();
    }

    /** Status der Meldung ({@code open} oder {@code done}); leer, wenn es sie nicht gibt oder sie ein Homegym betrifft. */
    public Optional<String> reportStatus(UUID id) {
        return jdbc
            .queryForList(
                "select r.status from gym_abuse_report r join gym g on g.id = r.gym_id where r.id = :id and g.kind = 'public'",
                new MapSqlParameterSource("id", id),
                String.class
            )
            .stream()
            .findFirst();
    }

    private static ReportRow report(java.sql.ResultSet rs, int i) throws java.sql.SQLException {
        return new ReportRow(
            rs.getObject("id", UUID.class),
            rs.getTimestamp("created_at").toInstant(),
            rs.getObject("gym_id", UUID.class),
            rs.getString("gym_name"),
            rs.getString("gym_city"),
            rs.getString("gym_status"),
            rs.getObject("gym_change_id", UUID.class),
            rs.getString("reason"),
            rs.getString("text"),
            rs.getObject("changed_by", UUID.class)
        );
    }

    /** Erledigt eine offene Meldung; liefert {@code false}, wenn sie schon erledigt war. */
    public boolean closeReport(UUID id, String resolution, Instant now) {
        return (
            jdbc.update(
                "update gym_abuse_report set status = 'done', resolution = :resolution, closed_at = :now, updated_at = :now where id = :id and status = 'open'",
                new MapSqlParameterSource().addValue("id", id).addValue("resolution", resolution).addValue("now", Timestamp.from(now))
            ) ==
            1
        );
    }

    /** Erledigt weitere offene Meldungen derselben Änderung. */
    public int closeReportsOfChange(UUID changeId, String resolution, Instant now) {
        return jdbc.update(
            "update gym_abuse_report set status = 'done', resolution = :resolution, closed_at = :now, updated_at = :now where gym_change_id = :change and status = 'open'",
            new MapSqlParameterSource().addValue("change", changeId).addValue("resolution", resolution).addValue("now", Timestamp.from(now))
        );
    }

    /** Erledigt alle offenen Meldungen eines Gyms (Sperren, Zusammenführen); liefert die Anzahl. */
    public int closeReportsOfGym(UUID gymId, String resolution, Instant now) {
        return jdbc.update(
            "update gym_abuse_report set status = 'done', resolution = :resolution, closed_at = :now, updated_at = :now where gym_id = :gym and status = 'open'",
            new MapSqlParameterSource().addValue("gym", gymId).addValue("resolution", resolution).addValue("now", Timestamp.from(now))
        );
    }

    /** Offene Meldungen zu öffentlichen Gyms. */
    public long countOpenReports() {
        Long count = jdbc
            .getJdbcTemplate()
            .queryForObject("select count(*) from gym_abuse_report r join gym g on g.id = r.gym_id where r.status = 'open' and g.kind = 'public'", Long.class);
        return count == null ? 0 : count;
    }

    /** Zeitpunkt der ältesten offenen Meldung zu einem öffentlichen Gym (Metrik „Alter“, wie die Liste ohne Homegyms). */
    public Optional<Instant> oldestOpenReport() {
        Timestamp oldest = jdbc.getJdbcTemplate().queryForObject(
                "select min(r.created_at) from gym_abuse_report r join gym g on g.id = r.gym_id where r.status = 'open' and g.kind = 'public'",
                Timestamp.class
            );
        return Optional.ofNullable(oldest).map(Timestamp::toInstant);
    }

    // --- Prüfpunkte der Auffälligkeitserkennung ---

    public record ReviewRow(
        UUID id,
        Instant createdAt,
        String kind,
        UUID gymId,
        String gymName,
        String gymCity,
        String gymStatus,
        UUID equipmentId,
        String equipmentName,
        UUID subjectId,
        String detail
    ) {}

    private static final String REVIEW_SELECT = """
        select i.id, i.created_at, i.kind, i.gym_id, g.name as gym_name, g.city as gym_city, g.status as gym_status,
          i.gym_equipment_id, em.name as equipment_name, i.subject_id, i.detail::text as detail
        from gym_review_item i left join gym g on g.id = i.gym_id
          left join gym_equipment ge on ge.id = i.gym_equipment_id left join equipment_model em on em.id = ge.equipment_model_id
        where (g.id is null or g.kind = 'public')""";

    public List<ReviewRow> openReviews(int limit) {
        return jdbc.query(
            REVIEW_SELECT + " and i.status = 'open' order by i.created_at, i.id limit :limit",
            new MapSqlParameterSource("limit", limit),
            GymModerationStore::review
        );
    }

    public Optional<ReviewRow> review(UUID id) {
        return jdbc.query(REVIEW_SELECT + " and i.id = :id", new MapSqlParameterSource("id", id), GymModerationStore::review).stream().findFirst();
    }

    private static ReviewRow review(java.sql.ResultSet rs, int i) throws java.sql.SQLException {
        return new ReviewRow(
            rs.getObject("id", UUID.class),
            rs.getTimestamp("created_at").toInstant(),
            rs.getString("kind"),
            rs.getObject("gym_id", UUID.class),
            rs.getString("gym_name"),
            rs.getString("gym_city"),
            rs.getString("gym_status"),
            rs.getObject("gym_equipment_id", UUID.class),
            rs.getString("equipment_name"),
            rs.getObject("subject_id", UUID.class),
            rs.getString("detail")
        );
    }

    /** Schließt einen offenen Prüfpunkt ({@code done} oder {@code dismissed}). */
    public boolean closeReview(UUID id, String status, Instant now) {
        return (
            jdbc.update(
                "update gym_review_item set status = :status, closed_at = :now where id = :id and status = 'open'",
                new MapSqlParameterSource().addValue("id", id).addValue("status", status).addValue("now", Timestamp.from(now))
            ) ==
            1
        );
    }

    /** Offene Prüfpunkte ohne Homegyms. */
    public long countOpenReviews() {
        Long count = jdbc
            .getJdbcTemplate()
            .queryForObject(
                "select count(*) from gym_review_item i left join gym g on g.id = i.gym_id where i.status = 'open' and (g.id is null or g.kind = 'public')",
                Long.class
            );
        return count == null ? 0 : count;
    }

    // --- Ausschlüsse ---

    /** Geltender Ausschluss (nur intern mit Person). */
    public record BanRow(UUID id, UUID ownerId, String reason, Instant until, Instant createdAt) {}

    /** Ausschlüsse, die zum Zeitpunkt {@code now} gelten, neueste zuerst. */
    public List<BanRow> activeBans(Instant now, int limit) {
        return jdbc.query(
            "select id, owner_id, reason, until, created_at from gym_contribution_ban where until is null or until > :now order by created_at desc, id limit :limit",
            new MapSqlParameterSource().addValue("now", Timestamp.from(now)).addValue("limit", limit),
            (rs, i) ->
                new BanRow(
                    rs.getObject("id", UUID.class),
                    rs.getObject("owner_id", UUID.class),
                    rs.getString("reason"),
                    rs.getTimestamp("until") == null ? null : rs.getTimestamp("until").toInstant(),
                    rs.getTimestamp("created_at").toInstant()
                )
        );
    }

    /** Person eines Ausschlusses (zum Aufheben über das eigentümergebundene Repository). */
    public Optional<UUID> banOwner(UUID banId) {
        return jdbc
            .queryForList("select owner_id from gym_contribution_ban where id = :id", new MapSqlParameterSource("id", banId), UUID.class)
            .stream()
            .findFirst();
    }

    // --- Eigene Mitwirkung (FA-GYM-20) ---

    /** Bestätigte Geräte (verschiedene, ausdrücklich oder still) und gepflegte Geräte (verschiedene) der Person. */
    public record Contribution(long confirmed, long maintained) {}

    public Contribution contribution(UUID person) {
        MapSqlParameterSource params = new MapSqlParameterSource("person", person);
        Long confirmed = jdbc.queryForObject("select count(distinct gym_equipment_id) from equipment_confirmation where confirmed_by = :person", params, Long.class);
        Long maintained = jdbc.queryForObject(
            "select count(distinct gym_equipment_id) from gym_change_log where changed_by = :person and gym_equipment_id is not null and not by_admin",
            params,
            Long.class
        );
        return new Contribution(confirmed == null ? 0 : confirmed, maintained == null ? 0 : maintained);
    }
}
