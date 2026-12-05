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

    private final NamedParameterJdbcTemplate jdbc;

    public RivalReportStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine eigene Meldung (Export): wer, warum, wann und Stand der Bearbeitung. */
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
     * Kontolöschung: Meldungen über die Person verschwinden, eigene Meldungen bleiben ohne meldende Person für die
     * Bearbeitung.
     */
    public void erase(UUID person) {
        jdbc.update("delete from rival_report where reported_id = :person", Map.of("person", person));
        jdbc.update("update rival_report set reporter_id = null where reporter_id = :person", Map.of("person", person));
    }
}
