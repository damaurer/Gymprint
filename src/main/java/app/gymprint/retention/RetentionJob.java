package app.gymprint.retention;

import app.gymprint.retention.RetentionPolicy.Cadence;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Führt alle Aufbewahrungsregeln aus (#125, docs/03 B8, ADR 0098): täglich in der Nacht und stündlich, jeweils mit
 * ShedLock. Eine fehlschlagende Regel hält die anderen nicht auf. Metriken je Regel: {@code gymprint.retention.deleted}
 * (entfernte Zeilen) und {@code gymprint.retention.last-success} (Zeitpunkt des letzten Erfolgs in Sekunden, aus
 * {@code retention_run}; Alarm {@code RetentionStale} nach 48 Stunden). Protokolliert werden nur Namen und Zahlen.
 */
@Component
public class RetentionJob {

    private static final Logger LOG = LoggerFactory.getLogger(RetentionJob.class);

    private final List<RetentionPolicy> policies;
    private final RetentionRunStore runs;
    private final MeterRegistry meters;
    private final Clock clock;
    private final Map<String, AtomicLong> lastSuccess = new ConcurrentHashMap<>();

    RetentionJob(List<RetentionPolicy> policies, RetentionRunStore runs, MeterRegistry meters, Clock clock) {
        this.policies = List.copyOf(policies);
        this.runs = runs;
        this.meters = meters;
        this.clock = clock;
        Map<String, Instant> known = runs.lastSuccess();
        // Ohne bisherigen Lauf zählt der Start: Sonst meldete der Alarm nach dem ersten Ausrollen sofort
        long started = clock.instant().getEpochSecond();
        for (RetentionPolicy policy : this.policies) {
            AtomicLong value = new AtomicLong(known.containsKey(policy.name()) ? known.get(policy.name()).getEpochSecond() : started);
            lastSuccess.put(policy.name(), value);
            Gauge.builder("gymprint.retention.last-success", value, AtomicLong::get)
                .description("Letzter erfolgreicher Lauf der Aufbewahrungsregel (Unix-Zeit)")
                .baseUnit("seconds")
                .tag("rule", policy.name())
                .register(meters);
        }
    }

    /** Alle Regeln, z. B. für den Abgleich mit der Tabelle in docs/03 B8. */
    public List<RetentionPolicy> policies() {
        return policies;
    }

    @Scheduled(cron = "${gymprint.retention.daily-cron:0 30 3 * * *}", zone = "UTC")
    @SchedulerLock(name = "retention-daily", lockAtMostFor = "PT2H", lockAtLeastFor = "PT1M")
    void daily() {
        run(Cadence.DAILY);
    }

    @Scheduled(cron = "${gymprint.retention.hourly-cron:0 5 * * * *}", zone = "UTC")
    @SchedulerLock(name = "retention-hourly", lockAtMostFor = "PT30M", lockAtLeastFor = "PT30S")
    void hourly() {
        run(Cadence.HOURLY);
    }

    /** Führt alle Regeln eines Laufs aus; liefert je Regel die Zahl der entfernten Zeilen (fehlgeschlagene fehlen). */
    public Map<String, Long> run(Cadence cadence) {
        Map<String, Long> result = new LinkedHashMap<>();
        for (RetentionPolicy policy : policies) {
            if (policy.cadence() != cadence) {
                continue;
            }
            Instant now = clock.instant();
            try {
                long removed = policy.purge(now.minus(policy.period()), now);
                meters.counter("gymprint.retention.deleted", "rule", policy.name()).increment(removed);
                runs.success(policy.name(), now, removed);
                lastSuccess.get(policy.name()).set(now.getEpochSecond());
                result.put(policy.name(), removed);
                LOG.info("Aufbewahrung {}: {} Zeilen entfernt", policy.name(), removed);
            } catch (RuntimeException e) {
                meters.counter("gymprint.retention.failures", "rule", policy.name()).increment();
                LOG.warn("Aufbewahrung {} fehlgeschlagen ({})", policy.name(), e.getClass().getSimpleName());
            }
        }
        return result;
    }
}
