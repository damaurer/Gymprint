package app.gymprint.rival.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Werte des Kontrahenten-Modus aus der Administration (#121), genau eine Zeile {@code rival_setting}. Leere Werte stehen
 * für den Standard aus {@code gymprint.rival}.
 */
@Repository
public class RivalSettingStore {

    private final NamedParameterJdbcTemplate jdbc;

    public RivalSettingStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Gespeicherte Höchstzahl ({@code null} = Standard) und Stand. */
    public record SettingRow(Integer maxRivals, long version, Instant updatedAt) {}

    public SettingRow get() {
        return jdbc.queryForObject("select max_rivals, version, updated_at from rival_setting where id = 1", Map.of(), (rs, i) ->
            new SettingRow((Integer) rs.getObject("max_rivals"), rs.getLong("version"), rs.getTimestamp("updated_at").toInstant())
        );
    }

    /** Ändert die Höchstzahl, nur wenn {@code version} noch gilt; {@code false} bei einem anderen Stand. */
    public boolean changeMaxRivals(Integer maxRivals, long version, Instant now) {
        return (
            jdbc.update(
                "update rival_setting set max_rivals = :max, version = version + 1, updated_at = :now where id = 1 and version = :version",
                new MapSqlParameterSource("max", maxRivals).addValue("version", version).addValue("now", Timestamp.from(now))
            ) ==
            1
        );
    }
}
