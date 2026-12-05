package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiPurpose;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Clock;
import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/**
 * Zähler der Modellaufrufe (#96): Micrometer-Metriken {@code gymprint.ai.calls} (Dauer, Tags {@code purpose},
 * {@code outcome}) und {@code gymprint.ai.tokens} ({@code purpose}, {@code type}) sowie die Tageswerte für „Auslastung
 * heute“ in der Administration (je Instanz, Tag in Europe/Berlin). Nie Inhalte, nie Personen.
 */
@Component
public class AiUsage {

    static final ZoneId ZONE = ZoneId.of("Europe/Berlin");

    private final ObjectProvider<MeterRegistry> meters;
    private final Clock clock;
    private final Map<AiPurpose, Day> days = new EnumMap<>(AiPurpose.class);

    public AiUsage(ObjectProvider<MeterRegistry> meters, Clock clock) {
        this.meters = meters;
        this.clock = clock;
        for (AiPurpose purpose : AiPurpose.values()) {
            days.put(purpose, new Day());
        }
    }

    void record(AiPurpose purpose, Outcome outcome, Duration duration, long promptTokens, long completionTokens) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Timer.builder("gymprint.ai.calls")
                .description("Aufrufe beim KI-Anbieter")
                .tag("purpose", purpose.wire())
                .tag("outcome", outcome.wire())
                .register(registry)
                .record(duration);
            if (promptTokens > 0) {
                registry.counter("gymprint.ai.tokens", "purpose", purpose.wire(), "type", "prompt").increment(promptTokens);
            }
            if (completionTokens > 0) {
                registry.counter("gymprint.ai.tokens", "purpose", purpose.wire(), "type", "completion").increment(completionTokens);
            }
        }
        days.get(purpose).add(LocalDate.now(clock.withZone(ZONE)), outcome);
    }

    /** Aufrufe und Fehler heute auf dieser Instanz. */
    public Today today(AiPurpose purpose) {
        return days.get(purpose).today(LocalDate.now(clock.withZone(ZONE)));
    }

    public record Today(long calls, long failures) {}

    /** Ausgang eines Aufrufs. */
    public enum Outcome implements app.gymprint.exercise.domain.WireValue {
        SUCCESS,
        FAILURE,
        /** Vom Ausfallschutz abgelehnt, nichts gesendet. */
        REJECTED,
    }

    private static final class Day {

        private LocalDate date;
        private final AtomicLong calls = new AtomicLong();
        private final AtomicLong failures = new AtomicLong();

        synchronized void add(LocalDate today, Outcome outcome) {
            roll(today);
            calls.incrementAndGet();
            if (outcome != Outcome.SUCCESS) {
                failures.incrementAndGet();
            }
        }

        synchronized Today today(LocalDate today) {
            roll(today);
            return new Today(calls.get(), failures.get());
        }

        private void roll(LocalDate today) {
            if (!today.equals(date)) {
                date = today;
                calls.set(0);
                failures.set(0);
            }
        }
    }
}
