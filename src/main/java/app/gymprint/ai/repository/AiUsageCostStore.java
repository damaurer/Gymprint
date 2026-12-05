package app.gymprint.ai.repository;

import java.sql.Date;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * KI-Kosten je Person (#254, ADR 0110, docs/02 §3.3 AiUsage): je Person, Kalendertag in der Zeitzone der Person, Art
 * ({@code AiUsageKind}) und Modell die Aufrufe, die vier Token-Arten und die Kosten in Millionstel der Währung, mit dem
 * beim Erfassen gültigen Preis. Zählen ist ein einziges {@code insert … on conflict}. Keine Inhalte.
 */
@Repository
public class AiUsageCostStore {

    private final JdbcTemplate jdbc;

    public AiUsageCostStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Tokens nach Art. */
    public record Tokens(long input, long cacheWrite, long cacheRead, long output) {}

    /** Ein Eintrag (Person, Tag, Art, Modell). */
    public record Row(LocalDate date, String kind, String model, int calls, Tokens tokens, long costMicros, int unpricedCalls, String currency) {}

    /** Summe eines Zeitraums oder einer Gruppe. */
    public record Sum(String key, int calls, Tokens tokens, long costMicros, int unpricedCalls) {}

    /** Summe einer Person im Zeitraum, für die Administration (Name und E-Mail aus dem Konto). */
    public record PersonSum(String displayName, String email, int calls, Tokens tokens, long costMicros, int unpricedCalls) {}

    /**
     * Zählt einen Aufruf.
     *
     * @param costMicros Kosten in Millionstel der Währung; {@code null} = ohne Preis (Kosten unbekannt)
     */
    public void add(UUID ownerId, LocalDate date, String kind, String model, Tokens tokens, Long costMicros, String currency, Instant now) {
        jdbc.update(
            """
            insert into ai_usage_cost (owner_id, usage_date, kind, model, calls, input_tokens, cache_write_tokens, cache_read_tokens, output_tokens,
              cost_micros, unpriced_calls, currency, updated_at)
            values (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)
            on conflict (owner_id, usage_date, kind, model) do update set calls = ai_usage_cost.calls + 1,
              input_tokens = ai_usage_cost.input_tokens + excluded.input_tokens,
              cache_write_tokens = ai_usage_cost.cache_write_tokens + excluded.cache_write_tokens,
              cache_read_tokens = ai_usage_cost.cache_read_tokens + excluded.cache_read_tokens,
              output_tokens = ai_usage_cost.output_tokens + excluded.output_tokens,
              cost_micros = ai_usage_cost.cost_micros + excluded.cost_micros,
              unpriced_calls = ai_usage_cost.unpriced_calls + excluded.unpriced_calls,
              updated_at = excluded.updated_at
            """,
            ownerId,
            Date.valueOf(date),
            kind,
            model,
            tokens.input(),
            tokens.cacheWrite(),
            tokens.cacheRead(),
            tokens.output(),
            costMicros == null ? 0 : costMicros,
            costMicros == null ? 1 : 0,
            currency,
            Timestamp.from(now)
        );
    }

    /** Summen je Monat ({@code key} = {@code YYYY-MM}) von {@code from} bis vor {@code until}. */
    public List<Sum> monthly(UUID ownerId, LocalDate from, LocalDate until) {
        return jdbc.query(
            """
            select to_char(usage_date, 'YYYY-MM') as k, """ + SUMS + """
             from ai_usage_cost where owner_id = ? and usage_date >= ? and usage_date < ? group by k order by k
            """,
            (rs, row) -> sum(rs),
            ownerId,
            Date.valueOf(from),
            Date.valueOf(until)
        );
    }

    /** Summen je Art ({@code key} = Art) von {@code from} bis vor {@code until}. */
    public List<Sum> byKind(UUID ownerId, LocalDate from, LocalDate until) {
        return jdbc.query(
            """
            select kind as k, """ + SUMS + """
             from ai_usage_cost where owner_id = ? and usage_date >= ? and usage_date < ? group by kind order by kind
            """,
            (rs, row) -> sum(rs),
            ownerId,
            Date.valueOf(from),
            Date.valueOf(until)
        );
    }

    /** Summen je Person von {@code from} bis vor {@code until}, teuerste zuerst; nur Personen mit Verbrauch. */
    public List<PersonSum> byPerson(LocalDate from, LocalDate until) {
        return jdbc.query(
            """
            select p.display_name, p.email, sum(c.calls) as calls, sum(c.input_tokens) as input_tokens, sum(c.cache_write_tokens) as cache_write_tokens,
              sum(c.cache_read_tokens) as cache_read_tokens, sum(c.output_tokens) as output_tokens, sum(c.cost_micros) as cost_micros,
              sum(c.unpriced_calls) as unpriced_calls
            from ai_usage_cost c join user_profile p on p.id = c.owner_id
            where c.usage_date >= ? and c.usage_date < ?
            group by p.id, p.display_name, p.email
            order by cost_micros desc, p.display_name
            """,
            (rs, row) ->
                new PersonSum(rs.getString(1), rs.getString(2), rs.getInt("calls"), tokens(rs), rs.getLong("cost_micros"), rs.getInt("unpriced_calls")),
            Date.valueOf(from),
            Date.valueOf(until)
        );
    }

    /** Kosten eines Tages in einer Währung (Abrechnung #255). */
    public record DayCost(LocalDate date, String currency, long costMicros, int unpricedCalls) {}

    /** Kosten je Tag und Währung von {@code from} bis vor {@code until}, älteste zuerst (Abrechnung #255). */
    public List<DayCost> daily(UUID ownerId, LocalDate from, LocalDate until) {
        return jdbc.query(
            """
            select usage_date, currency, sum(cost_micros) as cost_micros, sum(unpriced_calls) as unpriced_calls
            from ai_usage_cost where owner_id = ? and usage_date >= ? and usage_date < ?
            group by usage_date, currency order by usage_date, currency
            """,
            (rs, row) -> new DayCost(rs.getDate(1).toLocalDate(), rs.getString(2), rs.getLong(3), rs.getInt(4)),
            ownerId,
            Date.valueOf(from),
            Date.valueOf(until)
        );
    }

    /** Alle Einträge einer Person (Datenexport). */
    public void rows(UUID ownerId, Consumer<Row> sink) {
        jdbc.query(
            """
            select usage_date, kind, model, calls, input_tokens, cache_write_tokens, cache_read_tokens, output_tokens, cost_micros, unpriced_calls, currency
            from ai_usage_cost where owner_id = ? order by usage_date, kind, model
            """,
            rs -> {
                sink.accept(
                    new Row(
                        rs.getDate(1).toLocalDate(),
                        rs.getString(2),
                        rs.getString(3),
                        rs.getInt(4),
                        tokens(rs),
                        rs.getLong("cost_micros"),
                        rs.getInt("unpriced_calls"),
                        rs.getString("currency")
                    )
                );
            },
            ownerId
        );
    }

    public long count(UUID ownerId) {
        Long count = jdbc.queryForObject("select count(*) from ai_usage_cost where owner_id = ?", Long.class, ownerId);
        return count == null ? 0 : count;
    }

    public void deleteAll(UUID ownerId) {
        jdbc.update("delete from ai_usage_cost where owner_id = ?", ownerId);
    }

    /** Einträge vor {@code before} (Aufbewahrung). */
    public int deleteOlderThan(LocalDate before, int limit) {
        return jdbc.update("delete from ai_usage_cost where ctid = any(array(select ctid from ai_usage_cost where usage_date < ? limit ?))", Date.valueOf(before), limit);
    }

    private static final String SUMS =
        "sum(calls) as calls, sum(input_tokens) as input_tokens, sum(cache_write_tokens) as cache_write_tokens, " +
        "sum(cache_read_tokens) as cache_read_tokens, sum(output_tokens) as output_tokens, sum(cost_micros) as cost_micros, " +
        "sum(unpriced_calls) as unpriced_calls";

    private static Sum sum(ResultSet rs) throws SQLException {
        return new Sum(rs.getString("k"), rs.getInt("calls"), tokens(rs), rs.getLong("cost_micros"), rs.getInt("unpriced_calls"));
    }

    private static Tokens tokens(ResultSet rs) throws SQLException {
        return new Tokens(rs.getLong("input_tokens"), rs.getLong("cache_write_tokens"), rs.getLong("cache_read_tokens"), rs.getLong("output_tokens"));
    }
}
