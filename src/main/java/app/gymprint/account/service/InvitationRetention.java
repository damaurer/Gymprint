package app.gymprint.account.service;

import app.gymprint.account.repository.InvitationRepository;
import app.gymprint.retention.RetentionBatches;
import app.gymprint.retention.RetentionPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Aufbewahrung der Einladungen (#125, docs/03 B8): abgelaufene und widerrufene Einladungen enthalten die E-Mail einer
 * dritten Person und gehen {@code gymprint.invitations.retention} (90 Tage) nach dem Schließen. Angenommene bleiben,
 * solange das Konto besteht (Kontingent, Herkunft); die Kontolöschung entfernt sie.
 */
@Configuration(proxyBeanMethods = false)
class InvitationRetention {

    @Bean
    RetentionPolicy invitationsRetention(InvitationRepository invitations, InvitationProperties properties) {
        return RetentionPolicy.daily("invitations", properties.retention(), (before, now) ->
            RetentionBatches.repeat(limit -> invitations.deleteClosedBefore(before, limit))
        );
    }
}
