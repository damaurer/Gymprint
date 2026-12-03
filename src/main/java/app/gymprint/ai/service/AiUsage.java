package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.AiUsageKind;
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
import org.springframework.stereotype.Component;

/**
 * Zähler der Modellaufrufe (#96): Micrometer-Metriken {@code gymprint.ai.calls} (Dauer, Tags {@code purpose},
 * {@code outcome}) und {@code gymprint.ai.tokens} ({@code purpose}, {@code type}) sowie die Tageswerte für „Auslastung
 * heute“ in der Administration (je Instanz, Tag in Europe/Berlin). Nie Inhalte, nie Personen.
 *
 * <p>Kosten (#124, #254): {@code gymprint.ai.cost} in der Währung der Preise ({@code purpose}, {@code kind},
 * {@code model}) aus den vier Token-Arten mal Preis des Modells ({@link AiCostProperties}), Tokens eines Modells ohne
 * Preis als {@code gymprint.ai.tokens.unpriced}; das Monatsbudget als Messwert {@code gymprint.ai.budget.monthly} (Alarm
 * „Kosten über Monatsbudget“, docs/03 B6). Die Kosten je Person schreibt {@link AiCostRecorder}.
 */
@Component
public class AiUsage {

    static final ZoneId ZONE = ZoneId.of("Europe/Berlin");

    private final ObjectProvider<MeterRegistry> meters;
    private final Clock clock;
    private final Map<AiPurpose, Day> days = new EnumMap<>(AiPurpose.class);
    private final AiCostProperties costs;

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
                .baseUnit(costs.currency().toLowerCase(java.util.Locale.ROOT))
                .register(registry);
        }
    }

    void record(AiPurpose purpose, Outcome outcome, Duration duration, long promptTokens, long completionTokens) {
        record(purpose, null, null, outcome, duration, new AiTokens(promptTokens, 0, 0, completionTokens));
    }

    void record(AiPurpose purpose, String model, Outcome outcome, Duration duration, long promptTokens, long completionTokens) {
        record(purpose, null, model, outcome, duration, new AiTokens(promptTokens, 0, 0, completionTokens));
    }

    /**
     * Ein Aufruf mit Zweck der Konfiguration, Art des Verbrauchs ({@code kind}, #254; leer = ohne Tag-Wert „none“),
     * Modell und Tokens nach Art.
     */
    void record(AiPurpose purpose, AiUsageKind kind, String model, Outcome outcome, Duration duration, AiTokens tokens) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            String kindTag = kind == null ? "none" : kind.wire();
            cost(registry, purpose, kindTag, model, tokens);
            Timer.builder("gymprint.ai.calls")
                .description("Aufrufe beim KI-Anbieter")
                .tag("purpose", purpose.wire())
                .tag("outcome", outcome.wire())
                .register(registry)
                .record(duration);
            count(registry, purpose, "input", tokens.input());
            count(registry, purpose, "cache_write", tokens.cacheWrite());
            count(registry, purpose, "cache_read", tokens.cacheRead());
            count(registry, purpose, "output", tokens.output());
        }
        days.get(purpose).add(LocalDate.now(clock.withZone(ZONE)), outcome);
    }

    private static void count(MeterRegistry registry, AiPurpose purpose, String type, long tokens) {
        if (tokens > 0) {
            registry.counter("gymprint.ai.tokens", "purpose", purpose.wire(), "type", type).increment(tokens);
        }
    }

    private void cost(MeterRegistry registry, AiPurpose purpose, String kind, String model, AiTokens tokens) {
        if (model == null || tokens.isEmpty()) {
            return;
        }
        costs
            .price(model, LocalDate.now(clock.withZone(java.time.ZoneOffset.UTC)))
            .ifPresentOrElse(
                price -> Counter.builder("gymprint.ai.cost")
                    .description("Kosten der Modellaufrufe (Tokens mal Preis)")
                    .baseUnit(unit())
                    .tag("purpose", purpose.wire())
                    .tag("kind", kind)
                    .tag("model", model)
                    .register(registry)
                    .increment(price.costMicros(tokens) / 1_000_000d),
                () -> Counter.builder("gymprint.ai.tokens.unpriced")
                    .description("Tokens eines Modells ohne Preis in gymprint.ai.costs.prices")
                    .tag("model", model)
                    .register(registry)
                    .increment(tokens.prompt() + tokens.output())
            );
    }

    /** Einheit der Kosten im Metriknamen, z. B. {@code gymprint_ai_cost_usd_total}. */
    private String unit() {
        return costs.currency().toLowerCase(java.util.Locale.ROOT);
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
