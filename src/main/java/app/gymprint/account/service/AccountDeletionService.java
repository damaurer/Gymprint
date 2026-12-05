package app.gymprint.account.service;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.domain.AccountDeletion;
import app.gymprint.account.domain.UserProfile;
import app.gymprint.account.keycloak.KeycloakAdminClient;
import app.gymprint.account.keycloak.KeycloakUnavailableException;
import app.gymprint.account.repository.AccountDeletionRepository;
import app.gymprint.account.repository.UserProfileRepository;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.domain.Limit;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Kontolöschung (#52, FA-AUTH-08, docs/02 §3.5). Ablauf:
 *
 * <ol>
 *   <li>In einer Transaktion: alle {@code UserDataContributor} in fester Reihenfolge ({@link UserDataRegistry#deleteAll})
 *       und ein Eintrag in der Outbox {@code account_deletion} mit der Keycloak-ID.
 *   <li>Alle Sitzungen der Person in Spring Session löschen (alle Geräte).
 *   <li>Keycloak-Benutzer über {@code gymprint-admin-client} löschen; danach verschwindet der Outbox-Eintrag. Ist
 *       Keycloak nicht erreichbar, holt {@link AccountDeletionRetryJob} es mit wachsendem Abstand nach, und die
 *       Administration sieht den Eintrag als offenen Punkt.
 * </ol>
 *
 * Solange der Eintrag besteht, lehnt die Anmeldung die Person ab ({@link #isPending}), damit eine noch gültige
 * SSO-Sitzung kein neues Profil anlegt. Logs nennen nur die ID des Outbox-Eintrags (TNFA-05).
 */
@Service
public class AccountDeletionService {

    private static final Logger LOG = LoggerFactory.getLogger(AccountDeletionService.class);

    private final UserDataRegistry registry;
    private final UserProfileRepository profiles;
    private final AccountDeletionRepository deletions;
    private final KeycloakAdminClient keycloak;
    private final FindByIndexNameSessionRepository<? extends Session> sessions;
    private final TransactionTemplate tx;
    private final Clock clock;
    private final AccountDeletionProperties properties;

    public AccountDeletionService(
        UserDataRegistry registry,
        UserProfileRepository profiles,
        AccountDeletionRepository deletions,
        KeycloakAdminClient keycloak,
        FindByIndexNameSessionRepository<? extends Session> sessions,
        TransactionTemplate tx,
        Clock clock,
        AccountDeletionProperties properties
    ) {
        this.registry = registry;
        this.profiles = profiles;
        this.deletions = deletions;
        this.keycloak = keycloak;
        this.sessions = sessions;
        this.tx = tx;
        this.clock = clock;
        this.properties = properties;
    }

    /**
     * Löscht alle Daten der Person, beendet ihre Sitzungen und löscht das Keycloak-Konto.
     *
     * @return {@code true}, wenn auch Keycloak sofort gelöscht hat; sonst folgt es automatisch
     */
    public boolean deleteAccount(UUID ownerId) {
        AccountDeletion deletion = tx.execute(status -> {
            UserProfile profile = profiles.findById(ownerId).orElseThrow(NotFoundException::new);
            String subject = profile.getKeycloakSubject();
            registry.deleteAll(ownerId);
            return deletions.saveAndFlush(new AccountDeletion(UUID.randomUUID(), subject, clock.instant()));
        });
        int ended = endSessions(deletion.getKeycloakUserId());
        LOG.info("Konto gelöscht (Löschung {}), {} Sitzung(en) beendet", deletion.getId(), ended);
        return attempt(deletion);
    }

    /** Holt fällige Löschungen in Keycloak nach; liefert die Zahl der erfolgreichen. */
    public int retryDue() {
        int done = 0;
        for (AccountDeletion deletion : deletions.findAllByNextAttemptAtLessThanEqualOrderByNextAttemptAtAsc(clock.instant(), Limit.of(properties.batchSize()))) {
            if (attempt(deletion)) {
                done++;
            }
        }
        return done;
    }

    /** Das Konto dieses Keycloak-Subjects wird gerade gelöscht; eine Anmeldung ist nicht mehr möglich. */
    public boolean isPending(String keycloakSubject) {
        return deletions.existsByKeycloakUserId(keycloakSubject);
    }

    /** Löschungen, bei denen Keycloak mindestens einmal nicht erreichbar war (offene Punkte der Administration). */
    public long failedDeletions() {
        return deletions.countByAttemptsGreaterThan(0);
    }

    private boolean attempt(AccountDeletion deletion) {
        try {
            keycloak.deleteUser(deletion.getKeycloakUserId());
        } catch (KeycloakUnavailableException failed) {
            int attempt = deletion.getAttempts() + 1;
            var delay = properties.delayAfter(attempt);
            tx.executeWithoutResult(status ->
                deletions
                    .findById(deletion.getId())
                    .ifPresent(current -> {
                        current.failed(failed.getCause() == null ? failed.getClass().getSimpleName() : failed.getCause().getClass().getSimpleName(), clock.instant(), delay);
                        deletions.saveAndFlush(current);
                    })
            );
            LOG.warn("Keycloak-Konto der Löschung {} nicht gelöscht (Versuch {}), nächster Versuch in {}", deletion.getId(), attempt, delay);
            return false;
        }
        tx.executeWithoutResult(status -> deletions.findById(deletion.getId()).ifPresent(deletions::delete));
        // Eine Sitzung, die zwischen Datenlöschung und Keycloak noch entstanden wäre, endet spätestens hier
        endSessions(deletion.getKeycloakUserId());
        LOG.info("Keycloak-Konto der Löschung {} gelöscht", deletion.getId());
        return true;
    }

    private int endSessions(String subject) {
        var found = sessions.findByPrincipalName(subject);
        found.keySet().forEach(sessions::deleteById);
        return found.size();
    }
}
