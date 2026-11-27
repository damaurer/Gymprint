package app.gymprint.workout.service;

import app.gymprint.workout.repository.WorkoutStore;
import java.util.List;
import java.util.UUID;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Hintergrundjob der Wochenwerte (#77, ADR 0050): baut die Wochen von Personen neu auf, deren Werte fehlen (Einheiten
 * von vor #77) oder nach einer älteren {@link StatisticsRules#RULES_VERSION} gerechnet sind. Je Person eine eigene
 * Transaktion, je Lauf höchstens {@code gymprint.statistics.rebuild-batch-size} Personen. Protokolliert nur Zahlen.
 */
@Component
public class WeeklyStatsJobs {

    private static final Logger LOG = LoggerFactory.getLogger(WeeklyStatsJobs.class);

    private final WorkoutStore store;
    private final WeeklyStatsService weeklyStats;
    private final TransactionTemplate transaction;
    private final int batchSize;

    WeeklyStatsJobs(
        WorkoutStore store,
        WeeklyStatsService weeklyStats,
        PlatformTransactionManager transactions,
        @Value("${gymprint.statistics.rebuild-batch-size:50}") int batchSize
    ) {
        this.store = store;
        this.weeklyStats = weeklyStats;
        this.transaction = new TransactionTemplate(transactions);
        this.batchSize = batchSize;
    }

    @Scheduled(cron = "${gymprint.statistics.rebuild-cron}", zone = "UTC")
    @SchedulerLock(name = "weekly-stats-rebuild", lockAtMostFor = "PT30M", lockAtLeastFor = "PT10S")
    void rebuildOutdated() {
        int rebuilt = rebuildOutdated(batchSize);
        if (rebuilt > 0) {
            LOG.info("Wochenwerte von {} Person(en) neu aufgebaut", rebuilt);
        }
    }

    /** Baut höchstens {@code limit} Personen neu auf; liefert ihre Zahl. */
    public int rebuildOutdated(int limit) {
        List<UUID> owners = store.ownersWithOutdatedWeeklyStats(StatisticsRules.RULES_VERSION, limit);
        owners.forEach(owner -> transaction.executeWithoutResult(status -> weeklyStats.rebuild(owner)));
        return owners.size();
    }
}
