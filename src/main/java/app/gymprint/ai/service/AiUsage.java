package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiPurpose;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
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
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

/**
 * Zähler der Modellaufrufe (#96): Micrometer-Metriken {@code gymprint.ai.calls} (Dauer, Tags {@code purpose},
 * {@code outcome}) und {@code gymprint.ai.tokens} ({@code purpose}, {@code type}) sowie die Tageswerte für „Auslastung
 * heute“ in der Administration (je Instanz, Tag in Europe/Berlin). Nie Inhalte, nie Personen.
 *
 * <p>Kosten (#124): {@code gymprint.ai.cost} in Euro ({@code purpose}, {@code model}) aus Tokens mal Preis des Modells
 * ({@link AiCostProperties}), Tokens eines Modells ohne Preis als {@code gymprint.ai.tokens.unpriced}; das Monatsbudget
 * als Messwert {@code gymprint.ai.budget.monthly} (Alarm „Kosten über Monatsbudget“, docs/03 B6).
 */
@Component
public class AiUsage {

    static final ZoneId ZONE = ZoneId.of("Europe/Berlin");

    private final ObjectProvider<MeterRegistry> meters;
    private final Clock clock;
    private final Map<AiPurpose, Day> days = new EnumMap<>(AiPurpose.class);
    private final AiCostProperties costs;

    public AiUsage(ObjectProvider<MeterRegistry> meters, Clock clock) {
        this(meters, clock, AiCostProperties.none());
    }

    @Autowired
    public AiUsage(ObjectProvider<MeterRegistry> meters, Clock clock, AiCostProperties costs) {
        this.meters = meters;
        this.clock = clock;
        this.costs = costs;
        for (AiPurpose purpose : AiPurpose.values()) {
            days.put(purpose, new Day());
        }
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null && costs.monthlyBudget() != null) {
            Gauge.builder("gymprint.ai.budget.monthly", costs, c -> c.monthlyBudget().doubleValue())
                .description("Monatsbudget für Modellaufrufe")
                .baseUnit("euros")
                .register(registry);
        }
    }

    void record(AiPurpose purpose, Outcome outcome, Duration duration, long promptTokens, long completionTokens) {
        record(purpose, null, outcome, duration, promptTokens, completionTokens);
    }

    void record(AiPurpose purpose, String model, Outcome outcome, Duration duration, long promptTokens, long completionTokens) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            cost(registry, purpose, model, promptTokens, completionTokens);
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

    private void cost(MeterRegistry registry, AiPurpose purpose, String model, long promptTokens, long completionTokens) {
        if (model == null || (promptTokens <= 0 && completionTokens <= 0)) {
            return;
        }
        costs
            .price(model)
            .ifPresentOrElse(
                price -> Counter.builder("gymprint.ai.cost")
                    .description("Kosten der Modellaufrufe (Tokens mal Preis)")
                    .baseUnit("euros")
                    .tag("purpose", purpose.wire())
                    .tag("model", model)
                    .register(registry)
                    .increment(price.cost(Math.max(0, promptTokens), Math.max(0, completionTokens))),
                () -> Counter.builder("gymprint.ai.tokens.unpriced")
                    .description("Tokens eines Modells ohne Preis in gymprint.ai.costs.prices")
                    .tag("model", model)
                    .register(registry)
                    .increment(Math.max(0, promptTokens) + Math.max(0, completionTokens))
            );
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
