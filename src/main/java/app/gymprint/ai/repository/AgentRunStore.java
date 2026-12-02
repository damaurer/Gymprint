package app.gymprint.ai.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen über alle Personen für Betrieb und Aufbewahrung (#98): Läufe, die ein Neustart unterbrochen hat, und das
 * Löschen nach Ablauf der Frist (TNFA-05), dazu technische Angaben und Tagessummen für die Administration (#103). Nie
 * für Anfragen einer Person und nie mit Personen oder Inhalten nach außen.
 */
@Repository
public class AgentRunStore {

    private final JdbcTemplate jdbc;

    public AgentRunStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ein unterbrochener Lauf: Person, Lauf, Assistentennachricht und ob er noch wartete (nicht gestartet). */
    public record Interrupted(UUID ownerId, UUID runId, UUID messageId, boolean queued) {}

    /** Läufe, die beim Start dieser Instanz noch als wartend oder laufend gelten (im MVP gibt es eine Instanz). */
    public List<Interrupted> active() {
        return jdbc.query(
            "select owner_id, id, message_id, status from agent_run where status in ('queued', 'running')",
            (rs, row) -> new Interrupted(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getObject(3, UUID.class), "queued".equals(rs.getString(4)))
        );
    }

    /**
     * Technische Angaben eines Laufs für die KI-Administration (#103): keine Person, keine Nachricht, keine Argumente
     * oder Ergebnisse. {@code tools} in der Reihenfolge der Aufrufe, {@code toolErrors} die festen Fehlercodes
     * fehlgeschlagener Aufrufe (Rohtext des Ergebnisses, den der Dienst auf den Code reduziert).
     */
    public record RunMetadata(
        UUID runId,
        String task,
        String status,
        String errorKey,
        Instant queuedAt,
        Instant startedAt,
        Instant finishedAt,
        Integer firstTokenMs,
        int iterations,
        long promptTokens,
        long completionTokens,
        List<ToolCall> tools
    ) {}

    /** Ein Werkzeugaufruf ohne Argumente; {@code result} nur, um den Fehlercode zu lesen. */
    public record ToolCall(String name, boolean success, String outcome, String result) {}

    /** Die letzten {@code limit} Läufe über alle Personen, neueste zuerst. */
    public List<RunMetadata> recent(int limit) {
        record Row(UUID messageId, RunMetadata run) {}
        List<Row> rows = jdbc.query(
            """
            select id, message_id, task, status, error_key, queued_at, started_at, finished_at, first_token_ms, iterations,
                   prompt_tokens, completion_tokens
            from agent_run order by queued_at desc, id desc limit ?
            """,
            (rs, row) ->
                new Row(
                    rs.getObject("message_id", UUID.class),
                    new RunMetadata(
                        rs.getObject("id", UUID.class),
                        rs.getString("task"),
                        rs.getString("status"),
                        rs.getString("error_key"),
                        instant(rs.getTimestamp("queued_at")),
                        instant(rs.getTimestamp("started_at")),
                        instant(rs.getTimestamp("finished_at")),
                        (Integer) rs.getObject("first_token_ms"),
                        rs.getInt("iterations"),
                        rs.getLong("prompt_tokens"),
                        rs.getLong("completion_tokens"),
                        List.of()
                    )
                ),
            limit
        );
        if (rows.isEmpty()) {
            return List.of();
        }
        Map<UUID, List<ToolCall>> byMessage = new HashMap<>();
        List<UUID> messageIds = rows.stream().map(Row::messageId).toList();
        String placeholders = String.join(", ", Collections.nCopies(messageIds.size(), "?"));
        jdbc.query(
            "select message_id, tool_name, success, outcome, result from tool_invocation where message_id in (" + placeholders + ") order by created_at, id",
            rs -> {
                boolean success = rs.getBoolean(3);
                byMessage.computeIfAbsent(rs.getObject(1, UUID.class), key -> new ArrayList<>()).add(new ToolCall(rs.getString(2), success, rs.getString(4), success ? null : rs.getString(5)));
            },
            messageIds.toArray()
        );
        return rows
            .stream()
            .map(row -> {
                RunMetadata run = row.run();
                return new RunMetadata(
                    run.runId(),
                    run.task(),
                    run.status(),
                    run.errorKey(),
                    run.queuedAt(),
                    run.startedAt(),
                    run.finishedAt(),
                    run.firstTokenMs(),
                    run.iterations(),
                    run.promptTokens(),
                    run.completionTokens(),
                    List.copyOf(byMessage.getOrDefault(row.messageId(), List.of()))
                );
            })
            .toList();
    }

    /** Summen der Läufe je Tag (UTC) ab {@code from}: Anzahl, Fehler, mittlere Wartezeit und Zeit bis zum ersten Zeichen. */
    public record DailyRuns(java.time.LocalDate day, long runs, long errors, Double avgQueueWaitMs, Double avgFirstTokenMs) {}

    public List<DailyRuns> daily(java.time.LocalDate from) {
        return jdbc.query(
            """
            select (queued_at at time zone 'UTC')::date as day, count(*) as runs,
                   count(*) filter (where status = 'error') as errors,
                   avg(extract(epoch from (started_at - queued_at)) * 1000) filter (where started_at is not null) as queue_wait,
                   avg(first_token_ms) as first_token
            from agent_run where queued_at >= ? group by 1 order by 1
            """,
            (rs, row) ->
                new DailyRuns(rs.getDate("day").toLocalDate(), rs.getLong("runs"), rs.getLong("errors"), nullableDouble(rs, "queue_wait"), nullableDouble(rs, "first_token")),
            Timestamp.from(from.atStartOfDay(java.time.ZoneOffset.UTC).toInstant())
        );
    }

    private static Double nullableDouble(java.sql.ResultSet rs, String column) throws java.sql.SQLException {
        double value = rs.getDouble(column);
        return rs.wasNull() ? null : value;
    }

    private static Instant instant(Timestamp timestamp) {
        return timestamp == null ? null : timestamp.toInstant();
    }

    /** Läufe älter als {@code before}, ohne aktive; höchstens {@code limit} Zeilen (Aufbewahrung in Stapeln, #125). */
    public int deleteRunsOlderThan(Instant before, int limit) {
        return jdbc.update(
            "delete from agent_run where ctid = any(array(select ctid from agent_run where created_at < ? and status not in ('queued', 'running') limit ?))",
            Timestamp.from(before),
            limit
        );
    }

    /** Werkzeugaufrufe älter als {@code before}; höchstens {@code limit} Zeilen. */
    public int deleteToolInvocationsOlderThan(Instant before, int limit) {
        return jdbc.update("delete from tool_invocation where ctid = any(array(select ctid from tool_invocation where created_at < ? limit ?))", Timestamp.from(before), limit);
    }
}
