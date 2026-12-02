package app.gymprint.retention;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Nachweis der Aufbewahrung (#125) in {@code retention_run}: je Regel der letzte erfolgreiche Lauf und wie viele Zeilen
 * er entfernt hat. Übersteht Neustarts, damit der Alarm „48 Stunden ohne Erfolg“ nicht nach jedem Start neu zählt.
 */
@Repository
class RetentionRunStore {

    private final JdbcTemplate jdbc;

    RetentionRunStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void success(String rule, Instant at, long removed) {
        jdbc.update(
            "insert into retention_run (rule, last_success_at, last_removed) values (?, ?, ?) " +
            "on conflict (rule) do update set last_success_at = excluded.last_success_at, last_removed = excluded.last_removed",
            rule,
            Timestamp.from(at),
            removed
        );
    }

    Map<String, Instant> lastSuccess() {
        Map<String, Instant> result = new HashMap<>();
        jdbc.query("select rule, last_success_at from retention_run", rs -> {
            result.put(rs.getString(1), rs.getTimestamp(2).toInstant());
        });
        return result;
    }
}
