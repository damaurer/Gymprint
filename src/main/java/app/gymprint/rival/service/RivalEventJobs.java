package app.gymprint.rival.service;

import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Regelmäßige Läufe der Mitteilungen (#118, ADR 0091): alle 5 Sekunden fällige Sammlungen veröffentlichen und offene
 * Zustellungen und Reaktionen senden (z. B. nach einem Neustart). Die Aufbewahrung (E-69, #122) steht in
 * {@link RivalRetention}.
 */
@Component
public class RivalEventJobs {

    private final RivalDispatcher dispatcher;

    RivalEventJobs(RivalDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @Scheduled(cron = "${gymprint.rival.events.dispatch-cron}", zone = "UTC")
    @SchedulerLock(name = "rival-events-dispatch", lockAtMostFor = "PT2M", lockAtLeastFor = "PT1S")
    void dispatch() {
        dispatcher.dispatch();
    }
}
