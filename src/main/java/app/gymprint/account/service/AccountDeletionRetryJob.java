package app.gymprint.account.service;

import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Holt das Löschen von Keycloak-Konten nach, wenn Keycloak bei der Kontolöschung nicht erreichbar war (#52). Läuft
 * häufig, versucht aber jeden Eintrag erst nach seinem wachsenden Abstand ({@link AccountDeletionProperties}).
 */
@Component
class AccountDeletionRetryJob {

    private static final Logger LOG = LoggerFactory.getLogger(AccountDeletionRetryJob.class);

    private final AccountDeletionService deletions;

    AccountDeletionRetryJob(AccountDeletionService deletions) {
        this.deletions = deletions;
    }

    @Scheduled(cron = "${gymprint.account-deletion.retry-cron}", zone = "UTC")
    @SchedulerLock(name = "account-deletion-retry", lockAtMostFor = "PT10M", lockAtLeastFor = "PT30S")
    void retryDue() {
        int done = deletions.retryDue();
        if (done > 0) {
            LOG.info("{} Keycloak-Konto(en) nachträglich gelöscht", done);
        }
    }
}
