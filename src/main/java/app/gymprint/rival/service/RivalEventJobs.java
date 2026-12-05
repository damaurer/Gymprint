package app.gymprint.rival.service;

import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalReactionStore;
import java.time.Clock;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Regelmäßige Läufe der Mitteilungen (#118, ADR 0091): alle 5 Sekunden fällige Sammlungen veröffentlichen und offene
 * Zustellungen und Reaktionen senden (z. B. nach einem Neustart), nachts Mitteilungen nach der Aufbewahrungsfrist löschen (E-69).
 */
@Component
class RivalEventJobs {

    private static final Logger LOG = LoggerFactory.getLogger(RivalEventJobs.class);

    private final RivalDispatcher dispatcher;
    private final RivalEventStore store;
    private final RivalProperties properties;
    private final Clock clock;

    private final RivalReactionStore reactions;

    RivalEventJobs(RivalDispatcher dispatcher, RivalEventStore store, RivalProperties properties, Clock clock, RivalReactionStore reactions) {
        this.reactions = reactions;
        this.dispatcher = dispatcher;
        this.store = store;
        this.properties = properties;
        this.clock = clock;
    }

    @Scheduled(cron = "${gymprint.rival.events.dispatch-cron}", zone = "UTC")
    @SchedulerLock(name = "rival-events-dispatch", lockAtMostFor = "PT2M", lockAtLeastFor = "PT1S")
    void dispatch() {
        dispatcher.dispatch();
    }

    @Scheduled(cron = "${gymprint.rival.events.cleanup-cron}", zone = "UTC")
    @SchedulerLock(name = "rival-events-cleanup", lockAtMostFor = "PT30M", lockAtLeastFor = "PT1M")
    @Transactional
    public void purge() {
        int removed = store.deleteCreatedBefore(clock.instant().minus(properties.events().retention()));
        // Zeitpunkte für die Grenze je Stunde (#119) und die Erkennung auffällig vieler Reaktionen (#121); Reaktionen
        // gehen mit ihren Mitteilungen
        reactions.deleteSendsBefore(clock.instant().minus(RivalReactionService.SEND_RETENTION));
        LOG.info("Aufräumen Mitteilungen: {} entfernt", removed);
    }
}
