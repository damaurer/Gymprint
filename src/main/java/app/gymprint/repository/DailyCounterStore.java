package app.gymprint.repository;

import java.sql.Date;
import java.time.LocalDate;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Tageszähler ohne Personenbezug (#103, ADR 0076): je Tag (UTC) und Name eine Summe, z. B. {@code accounts.active},
 * {@code ai.rejected.quota} oder {@code push.delivered}. Quelle der Verläufe auf der Kennzahlenseite der Administration;
 * nie eine Person, nie ein Inhalt. Technisch wie {@link OwnedRepository} kein Fachmodul: jedes Modul zählt hier seine
 * eigenen Namen.
 */
@Repository
public class DailyCounterStore {

    private final JdbcTemplate jdbc;

    public DailyCounterStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Zählt {@code name} am Tag {@code day} um {@code amount} hoch. */
    public void increment(LocalDate day, String name, long amount) {
        jdbc.update(
            "insert into daily_counter (day, name, value) values (?, ?, ?) on conflict (day, name) do update set value = daily_counter.value + excluded.value",
            Date.valueOf(day),
            name,
            amount
        );
    }

    public void increment(LocalDate day, String name) {
        increment(day, name, 1);
    }

    /** Werte je Name und Tag von {@code from} bis {@code to} (beide eingeschlossen); fehlende Tage fehlen. */
    public Map<String, Map<LocalDate, Long>> series(Collection<String> names, LocalDate from, LocalDate to) {
        Map<String, Map<LocalDate, Long>> result = new LinkedHashMap<>();
        names.forEach(name -> result.put(name, new TreeMap<>()));
        if (names.isEmpty()) {
            return result;
        }
        String placeholders = String.join(", ", java.util.Collections.nCopies(names.size(), "?"));
        List<Object> args = new java.util.ArrayList<>(names);
        args.add(Date.valueOf(from));
        args.add(Date.valueOf(to));
        jdbc.query(
            "select name, day, value from daily_counter where name in (" + placeholders + ") and day between ? and ?",
            rs -> {
                result.get(rs.getString(1)).put(rs.getDate(2).toLocalDate(), rs.getLong(3));
            },
            args.toArray()
        );
        return result;
    }

    /** Löscht Tage vor {@code before}. */
    public int deleteOlderThan(LocalDate before, int limit) {
        return jdbc.update("delete from daily_counter where ctid = any(array(select ctid from daily_counter where day < ? limit ?))", Date.valueOf(before), limit);
    }
}
