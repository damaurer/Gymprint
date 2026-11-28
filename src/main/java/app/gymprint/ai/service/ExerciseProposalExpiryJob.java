package app.gymprint.ai.service;

import app.gymprint.ai.repository.ExerciseProposalStore;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Ablauf der Vorschauen (#102): Offene Vorschauen älter als sieben Tage werden stündlich {@code expired} und an die
 * Änderungsfolge gemeldet, damit „Aktion nötig“ auf allen Geräten verschwindet. Den Ablauf rechnen Spiegel und
 * „Übernehmen“ ohnehin schon ein; der Lauf hält nur die Datenbank nach.
 */
@Component
class ExerciseProposalExpiryJob {

    private static final Logger LOG = LoggerFactory.getLogger(ExerciseProposalExpiryJob.class);

    private final ExerciseProposalStore store;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    ExerciseProposalExpiryJob(ExerciseProposalStore store, SyncChangeRecorder changes, Clock clock) {
        this.store = store;
        this.changes = changes;
        this.clock = clock;
    }

    @Transactional
    @Scheduled(cron = "${gymprint.ai.exercise-proposals.expiry-cron}", zone = "UTC")
    @SchedulerLock(name = "exercise-proposal-expiry", lockAtMostFor = "PT10M", lockAtLeastFor = "PT1M")
    public void expire() {
        var expired = store.expire(clock.instant());
        expired.forEach(proposal -> changes.record(proposal.ownerId(), ExerciseProposalSyncHandler.ENTITY, proposal.id(), SyncChangeKind.UPDATED, proposal.version()));
        if (!expired.isEmpty()) {
            LOG.info("Vorschauen des Trainers: {} abgelaufen", expired.size());
        }
    }
}
