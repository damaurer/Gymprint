package app.gymprint.rival.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen der Administration des Kontrahenten-Modus über alle Personen (#121): Ausschlüsse, Summen für die
 * Kennzahlen und auffällige Muster für den Nachtlauf. Personen verlassen den Dienst nur als Nummer
 * ({@link RivalSubjectStore}) oder als Zahl; nie Name, Verlauf oder Inhalt.
 */
@Repository
public class RivalAdminStore {

    private final NamedParameterJdbcTemplate jdbc;

    public RivalAdminStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ein wirksamer Ausschluss. */
    public record ExclusionRow(UUID personId, Instant excludedAt, Instant until, String reason) {}

    /** Wirksame Ausschlüsse (dauerhaft oder Frist nach {@code now}), neueste zuerst. */
    public List<ExclusionRow> exclusions(Instant now, int limit) {
        return jdbc.query(
            "select id, excluded_at, excluded_until, excluded_reason from rival_profile where excluded_at is not null and (excluded_until is null or excluded_until > :now) " +
            "order by excluded_at desc, id limit :limit",
            new MapSqlParameterSource("now", Timestamp.from(now)).addValue("limit", limit),
            (rs, i) -> {
                Timestamp until = rs.getTimestamp("excluded_until");
                return new ExclusionRow(rs.getObject("id", UUID.class), rs.getTimestamp("excluded_at").toInstant(), until == null ? null : until.toInstant(), rs.getString("excluded_reason"));
            }
        );
    }

    /** Personen mit eingeschaltetem, wirksamem Modus (Einwilligung in {@code consentVersion}, ohne Ausschluss). */
    public long activePersons(int consentVersion, Instant now) {
        Long count = jdbc.queryForObject(
            "select count(*) from rival_profile where active and consent_version = :version and (excluded_at is null or (excluded_until is not null and excluded_until <= :now))",
            new MapSqlParameterSource("version", consentVersion).addValue("now", Timestamp.from(now)),
            Long.class
        );
        return count == null ? 0 : count;
    }

    /** Bestehende Verbindungen (ohne Sperren). */
    public long connections() {
        Long count = jdbc.queryForObject("select count(*) from rival_connection where status = 'confirmed'", Map.of(), Long.class);
        return count == null ? 0 : count;
    }

    /** Personen mit mindestens {@code threshold} neuen Verbindungen seit {@code since}, mit ihrer Zahl. */
    public Map<UUID, Integer> manyConnections(Instant since, int threshold) {
        Map<UUID, Integer> result = new LinkedHashMap<>();
        jdbc.query(
            "select person, count(*) as n from (select person_a as person from rival_connection where status = 'confirmed' and connected_at >= :since " +
            "union all select person_b from rival_connection where status = 'confirmed' and connected_at >= :since) c group by person having count(*) >= :threshold order by n desc",
            new MapSqlParameterSource("since", Timestamp.from(since)).addValue("threshold", threshold),
            rs -> {
                result.put(rs.getObject("person", UUID.class), rs.getInt("n"));
            }
        );
        return result;
    }
}
