package app.gymprint.ai.repository;

import java.sql.Date;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Tageszähler je Person (#98, docs/02 §3.3 AiUsage): Läufe und Tokens je Kalendertag in der Zeitzone der Person, für
 * das Tageskontingent. Zählen ist ein einziges {@code insert … on conflict}, damit gleichzeitige Anfragen das
 * Kontingent nicht überschreiten.
 */
@Repository
public class AiUsageStore {

    private final JdbcTemplate jdbc;

    public AiUsageStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ein Tag. */
    public record Day(LocalDate date, int runs, long promptTokens, long completionTokens) {}

    /**
     * Zählt einen Lauf, wenn der Tag danach höchstens {@code quota} Läufe hat; sonst nichts.
     *
     * @return {@code true}, wenn gezählt
     */
    public boolean reserve(UUID ownerId, LocalDate date, int quota, Instant now) {
        if (quota <= 0) {
            return false;
        }
        return (
            jdbc.update(
                """
                insert into ai_usage_day (owner_id, usage_date, runs, prompt_tokens, completion_tokens, updated_at) values (?, ?, 1, 0, 0, ?)
                on conflict (owner_id, usage_date) do update set runs = ai_usage_day.runs + 1, updated_at = excluded.updated_at
                where ai_usage_day.runs < ?
                """,
                ownerId,
                Date.valueOf(date),
                Timestamp.from(now),
                quota
            ) ==
            1
        );
    }

    /** Gibt einen gezählten Lauf zurück, der nichts beim Anbieter verbraucht hat (z. B. Ausfallschutz offen). */
    public void release(UUID ownerId, LocalDate date, Instant now) {
        jdbc.update("update ai_usage_day set runs = greatest(runs - 1, 0), updated_at = ? where owner_id = ? and usage_date = ?", Timestamp.from(now), ownerId, Date.valueOf(date));
    }

    public void addTokens(UUID ownerId, LocalDate date, long promptTokens, long completionTokens, Instant now) {
        jdbc.update(
            """
            insert into ai_usage_day (owner_id, usage_date, runs, prompt_tokens, completion_tokens, updated_at) values (?, ?, 0, ?, ?, ?)
            on conflict (owner_id, usage_date) do update set prompt_tokens = ai_usage_day.prompt_tokens + excluded.prompt_tokens,
              completion_tokens = ai_usage_day.completion_tokens + excluded.completion_tokens, updated_at = excluded.updated_at
            """,
            ownerId,
            Date.valueOf(date),
            promptTokens,
            completionTokens,
            Timestamp.from(now)
        );
    }

    public int runs(UUID ownerId, LocalDate date) {
        List<Integer> runs = jdbc.query("select runs from ai_usage_day where owner_id = ? and usage_date = ?", (rs, row) -> rs.getInt(1), ownerId, Date.valueOf(date));
        return runs.isEmpty() ? 0 : runs.getFirst();
    }

    public void days(UUID ownerId, Consumer<Day> sink) {
        jdbc.query(
            "select usage_date, runs, prompt_tokens, completion_tokens from ai_usage_day where owner_id = ? order by usage_date",
            rs -> {
                sink.accept(new Day(rs.getDate(1).toLocalDate(), rs.getInt(2), rs.getLong(3), rs.getLong(4)));
            },
            ownerId
        );
    }

    public long count(UUID ownerId) {
        Long count = jdbc.queryForObject("select count(*) from ai_usage_day where owner_id = ?", Long.class, ownerId);
        return count == null ? 0 : count;
    }

    public void deleteAll(UUID ownerId) {
        jdbc.update("delete from ai_usage_day where owner_id = ?", ownerId);
    }

    /** Tage vor {@code before} (Aufbewahrung wie Läufe). */
    public int deleteOlderThan(LocalDate before, int limit) {
        return jdbc.update("delete from ai_usage_day where ctid = any(array(select ctid from ai_usage_day where usage_date < ? limit ?))", Date.valueOf(before), limit);
    }
}
