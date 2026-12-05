package app.gymprint.program.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Summen über alle Personen für die Kennzahlen „Programme“ (#110, FA-ADM-05, docs/03 A13): nur Zählungen je Auslöser,
 * Ausgang, Grund oder Tag, nie eine Person, ein Inhalt oder eine ID.
 */
@Repository
public class ProgramKpiStore {

    private final JdbcTemplate jdbc;

    public ProgramKpiStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Vorschläge je Auslöser, begonnen ab {@code since}. */
    public Map<String, Long> proposalsByTrigger(Instant since) {
        return grouped("select trigger_kind, count(*) from plan_proposal where started_at >= ? group by trigger_kind", since);
    }

    /** Entschiedene, abgelaufene und fehlgeschlagene Vorschläge je Status ab {@code since} (Entscheidung bzw. Ende). */
    public Map<String, Long> outcomes(Instant since) {
        return grouped(
            "select status, count(*) from plan_proposal where coalesce(decided_at, finished_at) >= ? " +
            "and status in ('accepted', 'partially_accepted', 'rejected', 'expired', 'failed') group by status",
            since
        );
    }

    /** Austauschgründe (FR-15) aller Vorschläge, fertig ab {@code since}, häufigste zuerst. */
    public Map<String, Long> exchangeReasons(Instant since) {
        return grouped(
            "select c.reason, count(*) from proposal_change c join plan_proposal p on p.id = c.proposal_id " +
            "where p.finished_at >= ? and c.kind = 'exchange' and c.reason is not null group by c.reason order by count(*) desc, c.reason",
            since
        );
    }

    /** Rückkehren zu früheren Versionen ab {@code since} (FA-PROG-18). */
    public long reverts(Instant since) {
        Long count = jdbc.queryForObject("select count(*) from program_version where origin = 'reverted' and created_at >= ?", Long.class, Timestamp.from(since));
        return count == null ? 0 : count;
    }

    /** Begonnene Vorschläge je UTC-Tag ab {@code since}. */
    public Map<LocalDate, Long> proposalsPerDay(Instant since) {
        Map<LocalDate, Long> result = new LinkedHashMap<>();
        jdbc.query(
            "select cast(started_at at time zone 'UTC' as date), count(*) from plan_proposal where started_at >= ? group by 1",
            rs -> {
                result.put(rs.getDate(1).toLocalDate(), rs.getLong(2));
            },
            Timestamp.from(since)
        );
        return result;
    }

    private Map<String, Long> grouped(String sql, Instant since) {
        Map<String, Long> result = new LinkedHashMap<>();
        jdbc.query(
            sql,
            rs -> {
                result.put(rs.getString(1), rs.getLong(2));
            },
            Timestamp.from(since)
        );
        return result;
    }
}
