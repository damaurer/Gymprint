package app.gymprint.event;

import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Regelmäßige Läufe der Outbox (#64, ADR 0038): fällige Ereignisse nachholen (nach dem Start und danach laufend).
 * Zugestellte löscht die Regel {@code domain-events} nach der Aufbewahrungsfrist ({@link EventRetention}, #125).
 */
@Component
class OutboxJobs {

    private static final Logger LOG = LoggerFactory.getLogger(OutboxJobs.class);

    private final OutboxDispatcher dispatcher;
    private final EventProperties properties;

    OutboxJobs(OutboxDispatcher dispatcher, EventProperties properties) {
        this.dispatcher = dispatcher;
        this.properties = properties;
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
}
