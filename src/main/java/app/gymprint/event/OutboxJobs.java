package app.gymprint.event;

import java.time.Clock;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Regelmäßige Läufe der Outbox (#64, ADR 0038): fällige Ereignisse nachholen (nach dem Start und danach laufend) und
 * zugestellte nach der Aufbewahrungsfrist löschen.
 */
@Component
class OutboxJobs {

    private static final Logger LOG = LoggerFactory.getLogger(OutboxJobs.class);

    private final OutboxDispatcher dispatcher;
    private final OutboxStore store;
    private final EventProperties properties;
    private final Clock clock;

    OutboxJobs(OutboxDispatcher dispatcher, OutboxStore store, EventProperties properties, Clock clock) {
        this.dispatcher = dispatcher;
        this.store = store;
        this.properties = properties;
        this.clock = clock;
    }

    /** Nach einem Neustart: Ereignisse, die vor dem Ende des Prozesses committet, aber nicht zugestellt wurden. */
    @EventListener(ApplicationReadyEvent.class)
    void afterStart() {
        if (!"-".equals(properties.retryCron())) {
            deliverDue();
        }
    }

    @Scheduled(cron = "${gymprint.events.retry-cron}", zone = "UTC")
    @SchedulerLock(name = "domain-event-retry", lockAtMostFor = "PT5M", lockAtLeastFor = "PT1S")
    void deliverDue() {
        int delivered = dispatcher.deliverDue();
        if (delivered > 0) {
            LOG.info("{} Ereignis(se) nachträglich zugestellt", delivered);
        }
    }

    @Scheduled(cron = "${gymprint.events.cleanup-cron}", zone = "UTC")
    @SchedulerLock(name = "domain-event-cleanup", lockAtMostFor = "PT30M", lockAtLeastFor = "PT1M")
    void removeDelivered() {
        int removed = store.deleteDeliveredBefore(clock.instant().minus(properties.retention()));
        LOG.info("{} zugestellte Ereignisse entfernt", removed);
    }
}
