package app.gymprint.notification.service;

import java.time.Clock;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Versand der Trainingserinnerungen jede Minute (#92, docs/02 §3.8). ShedLock sorgt dafür, dass bei mehreren
 * Instanzen nur eine läuft (ADR 0021); läuft doch einmal ein zweiter Lauf, verhindert der Schlüssel im Protokoll den
 * Doppelversand.
 */
@Component
class ReminderJob {

    private static final Logger LOG = LoggerFactory.getLogger(ReminderJob.class);

    private final ReminderService reminders;
    private final Clock clock;

    ReminderJob(ReminderService reminders, Clock clock) {
        this.reminders = reminders;
        this.clock = clock;
    }

    @Scheduled(cron = "${gymprint.reminders.cron:0 * * * * *}", zone = "UTC")
    @SchedulerLock(name = "reminder-dispatch", lockAtMostFor = "PT5M", lockAtLeastFor = "PT10S")
    void dispatch() {
        reminders.dispatchDue(clock.instant());
    }

    @Scheduled(cron = "${gymprint.reminders.purge-cron:0 40 3 * * *}", zone = "UTC")
    @SchedulerLock(name = "reminder-purge", lockAtMostFor = "PT30M", lockAtLeastFor = "PT1M")
    void purge() {
        LOG.info("{} Einträge im Erinnerungsprotokoll gelöscht", reminders.purge(clock.instant()));
    }
}
