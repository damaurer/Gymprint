package app.gymprint.ai.service;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import app.gymprint.repository.DailyCounterStore;
import java.time.Clock;
import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.springframework.stereotype.Component;

/**
 * Kennzahlen der Agentenläufe (#98, TNFA-06, NFA-03): {@code gymprint.ai.run.first-token} (Zeit vom Absenden bis zum
 * ersten Zeichen, Ziel unter 3 Sekunden), {@code gymprint.ai.run.duration} (Tag {@code outcome}),
 * {@code gymprint.ai.run.queue.wait}, {@code gymprint.ai.run.iterations}, {@code gymprint.ai.run.tokens} (Tag
 * {@code type}), {@code gymprint.ai.run.errors} (Tag {@code reason}), {@code gymprint.ai.run.rejected} (Tag
 * {@code reason}: busy, quota, unavailable) sowie die Messwerte {@code gymprint.ai.run.queue.size} und
 * {@code gymprint.ai.run.active}. Nie Inhalte, nie Personen.
 */
@Component
class AgentRunMetrics {

    /** Präfix der Tageszähler für Ablehnungen (#103), z. B. {@code ai.rejected.quota}. */
    static final String REJECTED_COUNTER = "ai.rejected.";

    private final MeterRegistry meters;
    private final DailyCounterStore counters;
    private final Clock clock;

    AgentRunMetrics(MeterRegistry meters, AgentRunQueue queue, DailyCounterStore counters, Clock clock) {
        this.meters = meters;
        this.counters = counters;
        this.clock = clock;
        Gauge.builder("gymprint.ai.run.queue.size", queue, AgentRunQueue::waitingCount).description("Wartende Agentenläufe").register(meters);
        Gauge.builder("gymprint.ai.run.active", queue, AgentRunQueue::runningCount).description("Laufende Agentenläufe").register(meters);
    }

    void firstToken(Duration sinceQueued) {
        Timer.builder("gymprint.ai.run.first-token").description("Zeit bis zum ersten Zeichen einer Antwort").publishPercentileHistogram().register(meters).record(sinceQueued);
    }

    void queueWait(Duration wait) {
        Timer.builder("gymprint.ai.run.queue.wait").description("Wartezeit eines Laufs in der Warteschlange").register(meters).record(wait);
    }

    void finished(String outcome, String reason, Duration duration, int iterations, long promptTokens, long completionTokens) {
        Timer.builder("gymprint.ai.run.duration").description("Dauer eines Agentenlaufs").tag("outcome", outcome).register(meters).record(duration);
        DistributionSummary.builder("gymprint.ai.run.iterations").description("Iterationen je Lauf").register(meters).record(iterations);
        if (promptTokens > 0) {
            DistributionSummary.builder("gymprint.ai.run.tokens").tag("type", "prompt").register(meters).record(promptTokens);
        }
        if (completionTokens > 0) {
            DistributionSummary.builder("gymprint.ai.run.tokens").tag("type", "completion").register(meters).record(completionTokens);
        }
        if (reason != null) {
            meters.counter("gymprint.ai.run.errors", "reason", reason).increment();
        }
    }

    /** Abgelehnte Nachricht; zählt zusätzlich den Tageszähler für die Kennzahlenseite (#103). */
    void rejected(String reason) {
        meters.counter("gymprint.ai.run.rejected", "reason", reason).increment();
        try {
            counters.increment(LocalDate.ofInstant(clock.instant(), ZoneOffset.UTC), REJECTED_COUNTER + reason);
        } catch (RuntimeException e) {
            // Kennzahl verloren, die Ablehnung gilt trotzdem
        }
    }
}
