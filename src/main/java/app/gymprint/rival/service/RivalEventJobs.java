package app.gymprint.rival.service;

import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalReactionStore;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Instant;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Regelmäßige Läufe der Mitteilungen (#118, ADR 0091): alle 5 Sekunden fällige Sammlungen veröffentlichen und offene
 * Zustellungen und Reaktionen senden (z. B. nach einem Neustart), nachts Mitteilungen nach der Aufbewahrungsfrist löschen (E-69).
 *
 * <p>Aufbewahrung (#122, docs/02 §3.8a, NFA-14, ADR 0095): Mitteilungen samt Bestleistungen, Zustellungen und Reaktionen
 * nach 90 Tagen, das Zustellprotokoll (Zustand, Zeitpunkte) von Zustellungen und Reaktionen nach 7 Tagen. Metrik
 * {@code gymprint.rival.retention} mit {@code kind} {@code event}, {@code reaction}, {@code protocol}, {@code send}.
 */
@Component
public class RivalEventJobs {

    private static final Logger LOG = LoggerFactory.getLogger(RivalEventJobs.class);

    private final RivalDispatcher dispatcher;
    private final RivalEventStore store;
    private final RivalProperties properties;
    private final Clock clock;

    private final RivalReactionStore reactions;
    private final MeterRegistry meters;

    RivalEventJobs(RivalDispatcher dispatcher, RivalEventStore store, RivalProperties properties, Clock clock, RivalReactionStore reactions, MeterRegistry meters) {
        this.reactions = reactions;
        this.meters = meters;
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
        Instant now = clock.instant();
        Instant expired = now.minus(properties.events().retention());
        // Reaktionen gehen mit ihren Mitteilungen (Kaskade), Zustellungen ebenso
        int reactionsRemoved = reactions.countOnEventsBefore(expired);
        int removed = store.deleteCreatedBefore(expired);
        // Zustellprotokoll nach 7 Tagen: die Zeile bleibt als Verlauf, Zustand und Zeitpunkte des Sendens nicht
        Instant protocol = now.minus(properties.events().deliveryRetention());
        int archived = store.archiveDeliveriesBefore(protocol) + reactions.archiveBefore(protocol);
        // Zeitpunkte für die Grenze je Stunde (#119) und die Erkennung auffällig vieler Reaktionen (#121)
        int sends = reactions.deleteSendsBefore(now.minus(RivalReactionService.SEND_RETENTION));
        count("event", removed);
        count("reaction", reactionsRemoved);
        count("protocol", archived);
        count("send", sends);
        LOG.info("Aufräumen Mitteilungen: {} Mitteilungen, {} Reaktionen entfernt, {} Zustellprotokolle verworfen", removed, reactionsRemoved, archived);
    }

    private void count(String kind, int amount) {
        meters.counter("gymprint.rival.retention", "kind", kind).increment(amount);
    }
}
