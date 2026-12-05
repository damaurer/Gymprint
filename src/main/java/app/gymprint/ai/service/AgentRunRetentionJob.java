package app.gymprint.ai.service;

import app.gymprint.ai.repository.AgentRunStore;
import app.gymprint.ai.repository.AiUsageStore;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Aufbewahrung (#98, TNFA-05): Läufe samt Debug-Daten, Werkzeugaufrufe und Tageszähler älter als
 * {@code gymprint.ai.runs.retention} (90 Tage) werden täglich gelöscht. Konversationen bleiben bis „Verlauf leeren“.
 */
@Component
class AgentRunRetentionJob {

    private static final Logger LOG = LoggerFactory.getLogger(AgentRunRetentionJob.class);

    private final AgentRunStore runs;
    private final AiUsageStore usage;
    private final AgentRunProperties properties;
    private final Clock clock;

    AgentRunRetentionJob(AgentRunStore runs, AiUsageStore usage, AgentRunProperties properties, Clock clock) {
        this.runs = runs;
        this.usage = usage;
        this.properties = properties;
        this.clock = clock;
    }

    @Scheduled(cron = "${gymprint.ai.runs.cleanup-cron}", zone = "UTC")
    @SchedulerLock(name = "agent-run-retention", lockAtMostFor = "PT30M", lockAtLeastFor = "PT1M")
    void purge() {
        Instant before = clock.instant().minus(properties.retention());
        int removedRuns = runs.deleteRunsOlderThan(before);
        int removedTools = runs.deleteToolInvocationsOlderThan(before);
        int removedDays = usage.deleteOlderThan(LocalDate.ofInstant(before, ZoneOffset.UTC));
        LOG.info("Aufbewahrung KI: {} Läufe, {} Werkzeugaufrufe, {} Tageszähler entfernt", removedRuns, removedTools, removedDays);
    }
}
