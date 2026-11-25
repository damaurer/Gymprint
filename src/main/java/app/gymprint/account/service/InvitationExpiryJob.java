package app.gymprint.account.service;

import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Räumt abgelaufene Einladungen täglich auf (#46). ShedLock sorgt dafür, dass bei mehreren Instanzen nur eine läuft
 * (ADR 0021). Ohne Lauf zeigt die Liste abgelaufene Einladungen trotzdem richtig an; nur der Benutzer in Keycloak
 * bleibt bis zum nächsten Lauf.
 */
@Component
class InvitationExpiryJob {

    private static final Logger LOG = LoggerFactory.getLogger(InvitationExpiryJob.class);

    private final InvitationService invitations;

    InvitationExpiryJob(InvitationService invitations) {
        this.invitations = invitations;
    }

    @Scheduled(cron = "${gymprint.invitations.cleanup-cron}", zone = "UTC")
    @SchedulerLock(name = "invitation-expiry", lockAtMostFor = "PT30M", lockAtLeastFor = "PT1M")
    void expireOverdue() {
        int expired = invitations.expireOverdue();
        LOG.info("{} Einladungen abgelaufen", expired);
    }
}
