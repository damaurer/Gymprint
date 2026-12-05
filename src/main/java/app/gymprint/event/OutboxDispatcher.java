package app.gymprint.event;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.json.JsonMapper;

/**
 * Stellt Ereignisse aus der Outbox an die Spring-Listener zu (#64, ADR 0038).
 *
 * <ul>
 *   <li>Jedes Ereignis in einer eigenen Transaktion: Zeile sperren ({@code for update skip locked}), Ereignis
 *       synchron an alle {@code @EventListener} geben, als zugestellt markieren, Commit. Listener schreiben in
 *       derselben Transaktion; scheitert einer, rollt alles zurück und das Ereignis kommt später erneut. So wirkt
 *       jedes Ereignis genau einmal, auch bei mehreren Instanzen oder einem Neustart zwischen Commit und Zustellung.
 *   <li>Nach einem Fehlschlag wächst der Abstand ({@link EventProperties#initialRetryDelay()} verdoppelt bis
 *       {@link EventProperties#maxRetryDelay()}); nach {@link EventProperties#maxAttempts()} bleibt es liegen.
 *   <li>Listener dürfen nichts außerhalb der Datenbank auslösen (Push, E-Mail); dafür legen sie eigene Aufträge an.
 * </ul>
 *
 * Protokoll und Metriken enthalten nur IDs und Klassennamen, nie Inhalte (TNFA-05).
 */
@Component
public class OutboxDispatcher {

    private static final Logger LOG = LoggerFactory.getLogger(OutboxDispatcher.class);

    private final OutboxStore store;
    private final ApplicationEventPublisher publisher;
    private final JsonMapper json;
    private final Clock clock;
    private final EventProperties properties;
    private final TransactionTemplate perEvent;
    private final MeterRegistry meters;

    OutboxDispatcher(
        OutboxStore store,
        ApplicationEventPublisher publisher,
        JsonMapper json,
        Clock clock,
        EventProperties properties,
        PlatformTransactionManager transactions,
        MeterRegistry meters
    ) {
        this.store = store;
        this.publisher = publisher;
        this.json = json;
        this.clock = clock;
        this.properties = properties;
        this.perEvent = new TransactionTemplate(transactions);
        this.perEvent.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.meters = meters;
        // Rückstau der Outbox (#124, docs/03 B6): Alter des ältesten offenen Ereignisses und aufgegebene Ereignisse
        io.micrometer.core.instrument.Gauge.builder("gymprint.events.outbox.oldest", this, OutboxDispatcher::oldestPendingSeconds)
            .description("Alter des ältesten nicht zugestellten Domänenereignisses")
            .baseUnit("seconds")
            .register(meters);
        io.micrometer.core.instrument.Gauge.builder("gymprint.events.outbox.failed", store, OutboxStore::countFailed)
            .description("Aufgegebene Domänenereignisse")
            .register(meters);
    }

    private double oldestPendingSeconds() {
        return store.oldestPending().map(oldest -> (double) Math.max(0, Duration.between(oldest, clock.instant()).toSeconds())).orElse(0d);
    }

    /** Stellt alle fälligen Ereignisse zu, z. B. nach einem Neustart; Zahl der zugestellten. */
    public int deliverDue() {
        int delivered = 0;
        List<UUID> due;
        do {
            due = store.findDue(clock.instant(), properties.batchSize());
            int before = delivered;
            for (UUID id : due) {
                if (deliver(id)) {
                    delivered++;
                }
            }
            if (delivered == before) {
                // Nichts zugestellt (alle gescheitert oder bei einem anderen Lauf): nicht im Kreis drehen
                break;
            }
        } while (due.size() == properties.batchSize());
        return delivered;
    }

    void deliverAll(List<UUID> ids) {
        ids.forEach(this::deliver);
    }

    /** Ein Ereignis; {@code true}, wenn es jetzt zugestellt wurde. Wirft nie. */
    boolean deliver(UUID id) {
        String type = "unknown";
        try {
            Boolean done = perEvent.execute(status -> {
                OutboxStore.Row row = store.lockPending(id).orElse(null);
                if (row == null) {
                    return false;
                }
                DomainEvent event = read(row);
                publisher.publishEvent(event);
                store.markDelivered(id, clock.instant());
                return true;
            });
            if (Boolean.TRUE.equals(done)) {
                count("delivered");
            }
            return Boolean.TRUE.equals(done);
        } catch (RuntimeException failed) {
            failed(id, failed);
            return false;
        }
    }

    private DomainEvent read(OutboxStore.Row row) {
        Class<?> type;
        try {
            type = Class.forName(row.type());
        } catch (ClassNotFoundException e) {
            throw new IllegalStateException("Unbekannter Ereignistyp", e);
        }
        if (!DomainEvent.class.isAssignableFrom(type)) {
            throw new IllegalStateException("Kein Domänenereignis");
        }
        return (DomainEvent) json.readValue(row.payload(), type);
    }

    private void failed(UUID id, RuntimeException failure) {
        try {
            perEvent.executeWithoutResult(status -> {
                int attempts = store.attempts(id) + 1;
                Instant now = clock.instant();
                Duration delay = properties.initialRetryDelay().multipliedBy(1L << Math.min(attempts - 1, 20));
                if (delay.compareTo(properties.maxRetryDelay()) > 0) {
                    delay = properties.maxRetryDelay();
                }
                boolean giveUp = attempts >= properties.maxAttempts();
                store.markAttemptFailed(id, now.plus(delay), giveUp ? now : null);
                if (giveUp) {
                    LOG.error("Ereignis {} nach {} Versuchen nicht zugestellt: {}", id, attempts, failure.getClass().getSimpleName());
                    count("failed");
                } else {
                    LOG.warn("Ereignis {} nicht zugestellt (Versuch {}): {}", id, attempts, failure.getClass().getSimpleName());
                    count("retry");
                }
            });
        } catch (RuntimeException e) {
            // Auch das Merken scheiterte (z. B. Datenbank weg): Der regelmäßige Lauf versucht es erneut
            LOG.warn("Fehlschlag für Ereignis {} nicht gespeichert: {}", id, e.getClass().getSimpleName());
        }
    }

    private void count(String result) {
        Counter.builder("gymprint.events.delivery").tag("result", result).register(meters).increment();
    }
}
