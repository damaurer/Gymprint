package app.gymprint.account.service;

import app.gymprint.account.keycloak.KeycloakAdminClient;
import app.gymprint.account.keycloak.KeycloakUnavailableException;
import app.gymprint.account.repository.UserProfileRepository;
import app.gymprint.account.repository.UserProfileRepository.ProfileSubject;
import app.gymprint.repository.RestoreEventStore;
import app.gymprint.repository.RestoreEventStore.RestoreEvent;
import java.time.Clock;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

/**
 * Abgleich der Profile mit Keycloak nach einer Wiederherstellung (#125, docs/03 B7, ADR 0098). Die zurückgespielte
 * Datenbank kennt Personen, die ihr Konto nach der Sicherung gelöscht haben; Keycloak kennt sie nicht mehr. Ihre Daten
 * löscht dieser Abgleich erneut über {@link AccountDeletionService#deleteAccount}.
 *
 * <p>Sicherungen gegen Fehlbedienung: Standard ist der Probelauf ({@code reconcile_dry_run}), der nur zählt
 * ({@code dry_run}). Ist die Liste aus Keycloak unvollständig oder nicht abrufbar, wird nichts gelöscht
 * ({@code keycloak_incomplete}, nächster Lauf versucht es wieder). Sind es mehr als die Grenze
 * ({@code gymprint.restore.reconcile-limit}, ohne Freigabe 10) oder mehr als freigegeben ({@code reconcile_allow}), stoppt
 * der Abgleich ({@code review}); freigeben über {@code gymprint-backup reconcile --apply --allow N}. Logs und Tabelle
 * enthalten nur Zahlen (TNFA-05).
 */
@Service
public class RestoreReconciliation {

    static final String DRY_RUN = "dry_run";
    static final String REVIEW = "review";
    static final String KEYCLOAK_INCOMPLETE = "keycloak_incomplete";
    static final String DONE = "done";

    private static final Logger LOG = LoggerFactory.getLogger(RestoreReconciliation.class);
    private static final int PAGE_SIZE = 200;

    private final RestoreEventStore restores;
    private final UserProfileRepository profiles;
    private final KeycloakAdminClient keycloak;
    private final AccountDeletionService deletions;
    private final Clock clock;
    private final int limit;

    public RestoreReconciliation(
        RestoreEventStore restores,
        UserProfileRepository profiles,
        KeycloakAdminClient keycloak,
        AccountDeletionService deletions,
        Clock clock,
        @Value("${gymprint.restore.reconcile-limit:10}") int limit
    ) {
        this.restores = restores;
        this.profiles = profiles;
        this.keycloak = keycloak;
        this.deletions = deletions;
        this.clock = clock;
        this.limit = limit;
    }

    @Scheduled(cron = "${gymprint.restore.reconcile-cron:0 */5 * * * *}", zone = "UTC")
    @SchedulerLock(name = "restore-reconciliation", lockAtMostFor = "PT30M", lockAtLeastFor = "PT30S")
    void scheduled() {
        reconcileOpen();
    }

    /** Gleicht alle offenen Wiederherstellungen ab; liefert die Zahl der abgeschlossenen. */
    public int reconcileOpen() {
        int handled = 0;
        for (RestoreEvent event : restores.openReconciliations()) {
            String status = reconcile(event);
            if (!KEYCLOAK_INCOMPLETE.equals(status)) {
                handled++;
            }
        }
        return handled;
    }

    String reconcile(RestoreEvent event) {
        Set<String> known;
        try {
            known = keycloak.allUserIds(PAGE_SIZE);
        } catch (KeycloakUnavailableException e) {
            LOG.warn("Abgleich nach Wiederherstellung {}: Keycloak nicht vollständig abrufbar, nichts gelöscht", event.id());
            restores.reconciled(event.id(), KEYCLOAK_INCOMPLETE, 0, null, clock.instant());
            return KEYCLOAK_INCOMPLETE;
        }
        List<UUID> orphaned = profiles
            .findAllSubjects()
            .stream()
            .filter(profile -> !known.contains(profile.getSubject()))
            .map(ProfileSubject::getId)
            .toList();
        int found = orphaned.size();
        if (event.dryRun()) {
            LOG.info("Abgleich nach Wiederherstellung {} (Probelauf): {} Profil(e) ohne Keycloak-Konto", event.id(), found);
            restores.reconciled(event.id(), DRY_RUN, found, null, clock.instant());
            return DRY_RUN;
        }
        int allowed = event.allow() != null ? event.allow() : limit;
        if (found > allowed) {
            LOG.warn("Abgleich nach Wiederherstellung {} gestoppt: {} Profil(e) ohne Keycloak-Konto, erlaubt {}", event.id(), found, allowed);
            restores.reconciled(event.id(), REVIEW, found, null, clock.instant());
            return REVIEW;
        }
        int deleted = 0;
        for (UUID ownerId : orphaned) {
            deletions.deleteAccount(ownerId);
            deleted++;
        }
        LOG.info("Abgleich nach Wiederherstellung {}: {} Profil(e) ohne Keycloak-Konto gelöscht", event.id(), deleted);
        restores.reconciled(event.id(), DONE, found, deleted, clock.instant());
        return DONE;
    }
}
