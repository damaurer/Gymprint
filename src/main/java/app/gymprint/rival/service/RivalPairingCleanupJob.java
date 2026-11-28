package app.gymprint.rival.service;

import app.gymprint.rival.repository.RivalPairingStore;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Stündliches Aufräumen der Kopplung (#116, docs/02 §3.8a „Aufbewahrung“): abgelaufene und verbrauchte Token, Vorgänge
 * nach der Frist, Anzeigen älter als eine Stunde (zählen bis dahin für die Ratenbegrenzung) und alte Fehlversuche.
 */
@Component
class RivalPairingCleanupJob {

    private static final Logger LOG = LoggerFactory.getLogger(RivalPairingCleanupJob.class);

    private final RivalPairingStore pairings;
    private final RivalProperties properties;
    private final Clock clock;

    RivalPairingCleanupJob(RivalPairingStore pairings, RivalProperties properties, Clock clock) {
        this.pairings = pairings;
        this.properties = properties;
        this.clock = clock;
    }

    @Scheduled(cron = "${gymprint.rival.pairing.cleanup-cron}", zone = "UTC")
    @SchedulerLock(name = "rival-pairing-cleanup", lockAtMostFor = "PT10M", lockAtLeastFor = "PT30S")
    @Transactional
    public void purge() {
        Instant now = clock.instant();
        int removed = pairings.purge(now, now.minus(Duration.ofHours(1)), now.minus(properties.pairing().codeFailureWindow()));
        LOG.info("Aufräumen Kopplung: {} Einträge entfernt", removed);
    }
}
