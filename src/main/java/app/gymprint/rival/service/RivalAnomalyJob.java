package app.gymprint.rival.service;

import app.gymprint.rival.repository.RivalAdminStore;
import app.gymprint.rival.repository.RivalReactionStore;
import app.gymprint.rival.repository.RivalReportStore;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Nächtliche Erkennung auffälliger Muster im Kontrahenten-Modus (#121, FA-RIVAL-22, docs/07 12.5): auffällig viele neue
 * Verbindungen („96 von 100 in 2 Tagen“) und viele Reaktionen in kurzer Zeit nahe der Grenze je Stunde. Jede
 * Auffälligkeit wird eine automatische Meldung ohne meldende Person; solange eine offen ist (oder eine im selben Zeitraum
 * entstand), kommt keine zweite derselben Art dazu. Schwellen unter {@code gymprint.rival.anomalies}.
 */
@Component
public class RivalAnomalyJob {

    private static final Logger LOG = LoggerFactory.getLogger(RivalAnomalyJob.class);

    private final RivalAdminStore store;
    private final RivalReactionStore reactions;
    private final RivalReportStore reports;
    private final RivalProperties properties;
    private final RivalSettingsService settings;
    private final Clock clock;

    RivalAnomalyJob(RivalAdminStore store, RivalReactionStore reactions, RivalReportStore reports, RivalProperties properties, RivalSettingsService settings, Clock clock) {
        this.store = store;
        this.reactions = reactions;
        this.reports = reports;
        this.properties = properties;
        this.settings = settings;
        this.clock = clock;
    }

    @Scheduled(cron = "${gymprint.rival.anomalies.cron}", zone = "UTC")
    @SchedulerLock(name = "rival-anomalies", lockAtMostFor = "PT10M", lockAtLeastFor = "PT30S")
    void scheduled() {
        detect();
    }

    /** Ein Lauf; Rückgabe: neue Meldungen. */
    @Transactional
    public int detect() {
        Instant now = clock.instant();
        RivalProperties.Anomalies limits = properties.anomalies();
        Duration window = limits.connectionWindow();
        int days = (int) Math.max(1, window.toDays());
        int max = settings.maxRivals();
        int created = 0;
        for (Map.Entry<UUID, Integer> entry : store.manyConnections(now.minus(window), limits.connections()).entrySet()) {
            if (!reports.autoExists(entry.getKey(), RivalReportStore.MANY_CONNECTIONS, now.minus(window))) {
                reports.insertAuto(UUID.randomUUID(), entry.getKey(), RivalReportStore.MANY_CONNECTIONS, entry.getValue(), max, days, now);
                created++;
            }
        }
        Duration day = RivalReactionService.SEND_RETENTION;
        for (Map.Entry<UUID, Integer> entry : reactions.heavySenders(now.minus(day), limits.reactions()).entrySet()) {
            if (!reports.autoExists(entry.getKey(), RivalReportStore.MANY_REACTIONS, now.minus(day))) {
                reports.insertAuto(UUID.randomUUID(), entry.getKey(), RivalReportStore.MANY_REACTIONS, entry.getValue(), properties.reactions().perHour(), 1, now);
                created++;
            }
        }
        LOG.info("Auffälligkeiten im Kontrahenten-Modus: {} neue Meldungen", created);
        return created;
    }
}
