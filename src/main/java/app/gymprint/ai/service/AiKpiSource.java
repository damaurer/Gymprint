package app.gymprint.ai.service;

import app.gymprint.admin.service.KpiSource;
import app.gymprint.ai.repository.AgentRunStore;
import app.gymprint.repository.DailyCounterStore;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;

/**
 * KI auf der Kennzahlenseite (#103, FA-ADM-05, docs/07 12.6): Anfragen (Agentenläufe) je Tag, Fehlerquote, Warteschlange
 * und Wartezeit, Zeit bis zum ersten Zeichen (Ziel unter 3 Sekunden, NFA-03) und Ablehnungen wegen des Kontingents. Quelle
 * sind {@code agent_run} (90 Tage aufbewahrt) und die Tageszähler aus {@link AgentRunMetrics#rejected}.
 */
@Component
class AiKpiSource implements KpiSource {

    static final String QUOTA = AgentRunMetrics.REJECTED_COUNTER + "quota";

    private final AgentRunStore runs;
    private final DailyCounterStore counters;
    private final AgentRunQueue queue;

    AiKpiSource(AgentRunStore runs, DailyCounterStore counters, AgentRunQueue queue) {
        this.runs = runs;
        this.counters = counters;
        this.queue = queue;
    }

    @Override
    public int order() {
        return 20;
    }

    @Override
    public Section section(LocalDate from, LocalDate to) {
        Map<LocalDate, AgentRunStore.DailyRuns> daily = runs.daily(from).stream().collect(Collectors.toMap(AgentRunStore.DailyRuns::day, Function.identity()));
        Map<LocalDate, Long> quota = counters.series(List.of(QUOTA), from, to).get(QUOTA);
        long total = daily.values().stream().mapToLong(AgentRunStore.DailyRuns::runs).sum();
        long errors = daily.values().stream().mapToLong(AgentRunStore.DailyRuns::errors).sum();
        AgentRunStore.DailyRuns today = daily.get(to);
        return new Section(
            "ai",
            List.of(
                new Tile("requests_today", today == null ? 0.0 : today.runs(), Unit.COUNT),
                new Tile("error_rate_30d", KpiSource.percent(errors, total), Unit.PERCENT),
                new Tile("queue_size", (double) queue.waitingCount(), Unit.COUNT),
                new Tile("first_token_7d", weighted(daily, to.minusDays(6), AgentRunStore.DailyRuns::avgFirstTokenMs), Unit.MILLISECONDS),
                new Tile("quota_rejections_30d", (double) quota.values().stream().mapToLong(Long::longValue).sum(), Unit.COUNT)
            ),
            List.of(
                Series.daily("requests", Unit.COUNT, from, to, day -> daily.containsKey(day) ? (double) daily.get(day).runs() : 0.0),
                Series.daily("error_rate", Unit.PERCENT, from, to, day -> daily.containsKey(day) ? KpiSource.percent(daily.get(day).errors(), daily.get(day).runs()) : null),
                Series.daily("first_token", Unit.MILLISECONDS, from, to, day -> daily.containsKey(day) ? round(daily.get(day).avgFirstTokenMs()) : null),
                Series.daily("queue_wait", Unit.MILLISECONDS, from, to, day -> daily.containsKey(day) ? round(daily.get(day).avgQueueWaitMs()) : null),
                Series.daily("quota_rejections", Unit.COUNT, from, to, day -> (double) quota.getOrDefault(day, 0L))
            )
        );
    }

    /** Mittel über die Tage ab {@code since}, gewichtet mit der Zahl der Läufe. */
    private static Double weighted(Map<LocalDate, AgentRunStore.DailyRuns> daily, LocalDate since, Function<AgentRunStore.DailyRuns, Double> value) {
        double sum = 0;
        long weight = 0;
        for (AgentRunStore.DailyRuns day : daily.values()) {
            Double average = value.apply(day);
            if (!day.day().isBefore(since) && average != null) {
                sum += average * day.runs();
                weight += day.runs();
            }
        }
        return weight == 0 ? null : round(sum / weight);
    }

    private static Double round(Double value) {
        return value == null ? null : (double) Math.round(value);
    }
}
