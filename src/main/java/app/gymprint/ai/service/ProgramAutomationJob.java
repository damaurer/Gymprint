package app.gymprint.ai.service;

import app.gymprint.program.service.ProgramProposalService;
import java.util.List;
import java.util.UUID;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Geplante Läufe der Programm-Aktualisierung (#109, ADR 0082), je mit ShedLock: der Takt für Nacht und vorgemerkte
 * Ereignisse ({@link ProgramAutomation#tick}) und der Ablauf offener Vorschläge mit Erinnerung zwei Tage vorher
 * (FA-PROG-15). Die Erinnerung ist vor dem Versand als verschickt markiert, kommt also genau einmal.
 */
@Component
class ProgramAutomationJob {

    private static final Logger LOG = LoggerFactory.getLogger(ProgramAutomationJob.class);

    private final ProgramAutomation automation;
    private final ProgramProposalService proposals;
    private final ProgramProposals notifications;

    ProgramAutomationJob(ProgramAutomation automation, ProgramProposalService proposals, ProgramProposals notifications) {
        this.automation = automation;
        this.proposals = proposals;
        this.notifications = notifications;
    }

    @Scheduled(cron = "${gymprint.program.automation.cron:0 */10 * * * *}", zone = "UTC")
    @SchedulerLock(name = "program-automation", lockAtMostFor = "PT9M", lockAtLeastFor = "PT30S")
    void tick() {
        automation.tick();
    }

    @Scheduled(cron = "${gymprint.program.automation.expiry-cron:0 15 * * * *}", zone = "UTC")
    @SchedulerLock(name = "program-proposal-expiry", lockAtMostFor = "PT10M", lockAtLeastFor = "PT1M")
    void expire() {
        expireAndRemind();
    }

    /** Ablauf und Erinnerung; liefert die Zahl der Erinnerungen (Tests). */
    int expireAndRemind() {
        int expired = proposals.expireDue();
        List<UUID> reminders = proposals.claimReminders();
        reminders.forEach(notifications::notifyExpiring);
        if (expired > 0 || !reminders.isEmpty()) {
            LOG.info("Planvorschläge: {} abgelaufen, {} erinnert", expired, reminders.size());
        }
        return reminders.size();
    }
}
