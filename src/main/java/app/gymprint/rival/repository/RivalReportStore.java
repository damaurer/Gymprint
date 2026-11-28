package app.gymprint.rival.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Meldungen im Kontrahenten-Modus (#120, FA-RIVAL-22, docs/02 §3.3 RivalReport). Die meldende Person steht nur hier und
 * gelangt nie zu Mitgliedern; bearbeitet werden Meldungen in der Administration (#121). Freitext nie in Logs.
 */
@Repository
public class RivalReportStore {

    /** Anlässe wie im Artboard {@code KontrahentMelden}. */
    public static final List<String> REASONS = List.of("unwanted", "reactions", "name", "other");

    /** Automatisch erkannte Auffälligkeiten (#121, nächtlicher Lauf). */
    public static final String MANY_CONNECTIONS = "many_connections";
    public static final String MANY_REACTIONS = "many_reactions";

    public static final String OPEN = "open";
    public static final String DONE = "done";

    /** Von der Kontolöschung der gemeldeten Person geschlossen (#122), ohne Ergebnis der Administration. */
    public static final String ACCOUNT_DELETED = "account_deleted";

    private final NamedParameterJdbcTemplate jdbc;

    public RivalReportStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine eigene Meldung (Export): wer ({@code null} nach dessen Kontolöschung), warum, wann und Stand der Bearbeitung. */
    public record ReportRow(UUID id, UUID reportedId, String reason, String note, boolean ended, String status, Instant createdAt) {}

    public void insert(UUID id, UUID reporter, UUID reported, String reason, String note, boolean ended, Instant now) {
        jdbc.update(
            "insert into rival_report (id, reporter_id, reported_id, reason, note, ended, status, created_at) values (:id, :reporter, :reported, :reason, :note, :ended, 'open', :now)",
            new MapSqlParameterSource("id", id)
                .addValue("reporter", reporter)
                .addValue("reported", reported)
                .addValue("reason", reason)
                .addValue("note", note)
                .addValue("ended", ended)
                .addValue("now", Timestamp.from(now))
        );
    }

    /**
     * Meldung für die Administration (#121): meldende Person nur als ID (die Nummer vergibt der Dienst), {@code source}
     * {@code member} oder {@code auto} mit Zahl, Grenze und Tagen der Auffälligkeit.
     */
    public record AdminReportRow(
        UUID id,
        UUID reporterId,
        UUID reportedId,
        String reason,
        String source,
        String note,
        boolean ended,
        String status,
        String result,
        String closure,
        Integer autoCount,
        Integer autoLimit,
        Integer autoDays,
        Instant createdAt,
        Instant resolvedAt
    ) {}

    private static final String ADMIN_COLUMNS =
        "id, reporter_id, reported_id, reason, source, note, ended, status, result, closure, auto_count, auto_limit, auto_days, created_at, resolved_at";

    private static AdminReportRow adminRow(java.sql.ResultSet rs) throws java.sql.SQLException {
        Timestamp resolved = rs.getTimestamp("resolved_at");
        return new AdminReportRow(
            rs.getObject("id", UUID.class),
            rs.getObject("reporter_id", UUID.class),
            rs.getObject("reported_id", UUID.class),
            rs.getString("reason"),
            rs.getString("source"),
            rs.getString("note"),
            rs.getBoolean("ended"),
            rs.getString("status"),
            rs.getString("result"),
            rs.getString("closure"),
            (Integer) rs.getObject("auto_count"),
            (Integer) rs.getObject("auto_limit"),
            (Integer) rs.getObject("auto_days"),
            rs.getTimestamp("created_at").toInstant(),
            resolved == null ? null : resolved.toInstant()
        );
    }

    /** Meldungen im Zustand {@code status} ({@code open} älteste zuerst, {@code done} neueste zuerst), höchstens {@code limit}. */
    public List<AdminReportRow> list(String status, int limit) {
        String order = OPEN.equals(status) ? "created_at, id" : "resolved_at desc nulls last, id";
        return jdbc.query(
            "select " + ADMIN_COLUMNS + " from rival_report where status = :status order by " + order + " limit :limit",
            new MapSqlParameterSource("status", status).addValue("limit", limit),
            (rs, i) -> adminRow(rs)
        );
    }

    public java.util.Optional<AdminReportRow> find(UUID id) {
        return jdbc.query("select " + ADMIN_COLUMNS + " from rival_report where id = :id", Map.of("id", id), (rs, i) -> adminRow(rs)).stream().findFirst();
    }

    /** Offene Meldungen je gemeldeter Person (Hinweis „n offene Meldungen zu dieser Person“). */
    public Map<UUID, Long> openCounts(java.util.Collection<UUID> persons) {
        Map<UUID, Long> counts = new java.util.HashMap<>();
        if (persons.isEmpty()) {
            return counts;
        }
        jdbc.query(
            "select reported_id, count(*) as n from rival_report where status = 'open' and reported_id in (:persons) group by reported_id",
            Map.of("persons", persons),
            rs -> {
                counts.put(rs.getObject("reported_id", UUID.class), rs.getLong("n"));
            }
        );
        return counts;
    }

    /** Schließt eine offene Meldung mit Ergebnis; {@code false}, wenn sie nicht (mehr) offen ist. */
    public boolean close(UUID id, String result, Instant now) {
        return (
            jdbc.update(
                "update rival_report set status = 'done', result = :result, resolved_at = :now where id = :id and status = 'open'",
                new MapSqlParameterSource("id", id).addValue("result", result).addValue("now", Timestamp.from(now))
            ) ==
            1
        );
    }

    /** Automatisch erkannte Auffälligkeit ohne meldende Person. */
    public void insertAuto(UUID id, UUID reported, String reason, int count, int limit, int days, Instant now) {
        jdbc.update(
            "insert into rival_report (id, reporter_id, reported_id, reason, source, ended, status, auto_count, auto_limit, auto_days, created_at) " +
            "values (:id, null, :reported, :reason, 'auto', false, 'open', :count, :limit, :days, :now)",
            new MapSqlParameterSource("id", id)
                .addValue("reported", reported)
                .addValue("reason", reason)
                .addValue("count", count)
                .addValue("limit", limit)
                .addValue("days", days)
                .addValue("now", Timestamp.from(now))
        );
    }

    /**
     * Gibt es zu der Person schon eine automatische Meldung dieser Art, die offen ist oder seit {@code since} entstand?
     * Dann entsteht keine zweite für dieselbe Auffälligkeit.
     */
    public boolean autoExists(UUID reported, String reason, Instant since) {
        Long count = jdbc.queryForObject(
            "select count(*) from rival_report where source = 'auto' and reported_id = :reported and reason = :reason and (status = 'open' or created_at >= :since)",
            new MapSqlParameterSource("reported", reported).addValue("reason", reason).addValue("since", Timestamp.from(since)),
            Long.class
        );
        return count != null && count > 0;
    }

    /** Meldungen der Person in den letzten {@code since}: Grenze gegen Massenmeldungen. */
    public int countSince(UUID reporter, Instant since) {
        Integer count = jdbc.queryForObject(
            "select count(*) from rival_report where reporter_id = :reporter and created_at >= :since",
            new MapSqlParameterSource("reporter", reporter).addValue("since", Timestamp.from(since)),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /** Offene Meldungen (Hinweis der Administration). */
    public long countOpen() {
        Long count = jdbc.queryForObject("select count(*) from rival_report where status = 'open'", Map.of(), Long.class);
        return count == null ? 0 : count;
    }

    /** Eigene Meldungen, ältere zuerst (Export). */
    public List<ReportRow> own(UUID reporter) {
        return jdbc.query(
            "select id, reported_id, reason, note, ended, status, created_at from rival_report where reporter_id = :reporter order by created_at, id",
            Map.of("reporter", reporter),
            (rs, i) ->
                new ReportRow(
                    rs.getObject("id", UUID.class),
                    rs.getObject("reported_id", UUID.class),
                    rs.getString("reason"),
                    rs.getString("note"),
                    rs.getBoolean("ended"),
                    rs.getString("status"),
                    rs.getTimestamp("created_at").toInstant()
                )
        );
    }

    public long countOwn(UUID reporter) {
        Long count = jdbc.queryForObject("select count(*) from rival_report where reporter_id = :reporter", Map.of("reporter", reporter), Long.class);
        return count == null ? 0 : count;
    }

    /**
     * Kontolöschung (#122): Meldungen behalten ihr Ergebnis. Offene Meldungen über die Person schließen mit
     * {@code closure = account_deleted}, danach steht die gemeldete Person nicht mehr darin; eigene Meldungen bleiben
     * ohne meldende Person für die Bearbeitung.
     */
    public void erase(UUID person, Instant now) {
        jdbc.update(
            "update rival_report set status = 'done', closure = :closure, resolved_at = :now where reported_id = :person and status = 'open'",
            new MapSqlParameterSource("person", person).addValue("closure", ACCOUNT_DELETED).addValue("now", Timestamp.from(now))
        );
        jdbc.update("update rival_report set reported_id = null where reported_id = :person", Map.of("person", person));
        jdbc.update("update rival_report set reporter_id = null where reporter_id = :person", Map.of("person", person));
    }
}
