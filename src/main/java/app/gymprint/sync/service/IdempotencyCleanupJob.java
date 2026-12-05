package app.gymprint.sync.service;

import app.gymprint.sync.repository.IdempotencyStore;
import java.time.Clock;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Entfernt Idempotenzschlüssel nach der Aufbewahrungsfrist (30 Tage, docs/02 §3.3), täglich (ADR 0021, 0023). */
@Component
class IdempotencyCleanupJob {

    private static final Logger LOG = LoggerFactory.getLogger(IdempotencyCleanupJob.class);

    private final IdempotencyStore idempotency;
    private final SyncProperties properties;
    private final Clock clock;

    IdempotencyCleanupJob(IdempotencyStore idempotency, SyncProperties properties, Clock clock) {
        this.idempotency = idempotency;
        this.properties = properties;
        this.clock = clock;
    }

    @Scheduled(cron = "${gymprint.sync.cleanup-cron}", zone = "UTC")
    @SchedulerLock(name = "idempotency-cleanup", lockAtMostFor = "PT30M", lockAtLeastFor = "PT1M")
    void removeExpired() {
        int removed = idempotency.deleteOlderThan(clock.instant().minus(properties.idempotencyRetention()));
        LOG.info("{} Idempotenzschlüssel entfernt", removed);
    }
}
