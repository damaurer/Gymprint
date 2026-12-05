package app.gymprint.account.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import app.gymprint.account.keycloak.KeycloakAdminClient;
import app.gymprint.account.keycloak.KeycloakUnavailableException;
import app.gymprint.account.repository.UserProfileRepository;
import app.gymprint.account.repository.UserProfileRepository.ProfileSubject;
import app.gymprint.repository.RestoreEventStore;
import app.gymprint.repository.RestoreEventStore.RestoreEvent;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

/** Abgleich nach einer Wiederherstellung (#125): Probelauf, Grenze, Freigabe und unvollständiges Keycloak. */
class RestoreReconciliationTest {

    private static final Instant NOW = Instant.parse("2026-12-02T10:00:00Z");

    private final RestoreEventStore restores = mock(RestoreEventStore.class);
    private final UserProfileRepository profiles = mock(UserProfileRepository.class);
    private final KeycloakAdminClient keycloak = mock(KeycloakAdminClient.class);
    private final AccountDeletionService deletions = mock(AccountDeletionService.class);
    private final RestoreReconciliation reconciliation = new RestoreReconciliation(restores, profiles, keycloak, deletions, Clock.fixed(NOW, ZoneOffset.UTC), 10);

    @Test
    void dryRunOnlyCounts() {
        RestoreEvent event = event(true, null);
        givenProfiles(3, 2);

        assertThat(reconciliation.reconcile(event)).isEqualTo(RestoreReconciliation.DRY_RUN);

        verify(restores).reconciled(event.id(), "dry_run", 2, null, NOW);
        verify(deletions, never()).deleteAccount(any());
    }

    @Test
    void deletesProfilesWithoutKeycloakAccountWithinTheLimit() {
        RestoreEvent event = event(false, null);
        List<UUID> orphaned = givenProfiles(5, 2);

        assertThat(reconciliation.reconcile(event)).isEqualTo(RestoreReconciliation.DONE);

        orphaned.forEach(id -> verify(deletions).deleteAccount(id));
        verify(restores).reconciled(event.id(), "done", 2, 2, NOW);
    }

    @Test
    void stopsAboveTheLimitUntilAllowed() {
        givenProfiles(2, 11);

        assertThat(reconciliation.reconcile(event(false, null))).isEqualTo(RestoreReconciliation.REVIEW);
        verify(deletions, never()).deleteAccount(any());

        assertThat(reconciliation.reconcile(event(false, 10))).isEqualTo(RestoreReconciliation.REVIEW);
        verify(deletions, never()).deleteAccount(any());

        assertThat(reconciliation.reconcile(event(false, 11))).isEqualTo(RestoreReconciliation.DONE);
    }

    @Test
    void incompleteKeycloakDeletesNothingAndTriesAgain() {
        RestoreEvent event = event(false, null);
        givenProfiles(1, 1);
        when(keycloak.allUserIds(anyInt())).thenThrow(new KeycloakUnavailableException(new IllegalStateException("unvollständig")));

        assertThat(reconciliation.reconcile(event)).isEqualTo(RestoreReconciliation.KEYCLOAK_INCOMPLETE);

        verify(restores).reconciled(eq(event.id()), eq("keycloak_incomplete"), eq(0), isNull(), eq(NOW));
        verify(deletions, never()).deleteAccount(any());
        when(restores.openReconciliations()).thenReturn(List.of(event));
        assertThat(reconciliation.reconcileOpen()).isZero();
    }

    private RestoreEvent event(boolean dryRun, Integer allow) {
        return new RestoreEvent(UUID.randomUUID(), NOW.minusSeconds(600), "pending", dryRun, allow, null, null);
    }

    /** {@code known} Profile mit Keycloak-Konto und {@code orphaned} ohne; liefert die IDs der verwaisten. */
    private List<UUID> givenProfiles(int known, int orphaned) {
        List<ProfileSubject> all = new ArrayList<>();
        List<String> subjects = new ArrayList<>();
        List<UUID> missing = new ArrayList<>();
        for (int i = 0; i < known + orphaned; i++) {
            UUID id = UUID.randomUUID();
            String subject = UUID.randomUUID().toString();
            all.add(subject(id, subject));
            if (i < known) {
                subjects.add(subject);
            } else {
                missing.add(id);
            }
        }
        when(profiles.findAllSubjects()).thenReturn(all);
        when(keycloak.allUserIds(anyInt())).thenReturn(Set.copyOf(subjects));
        return missing;
    }

    private static ProfileSubject subject(UUID id, String subject) {
        return new ProfileSubject() {
            @Override
            public UUID getId() {
                return id;
            }

            @Override
            public String getSubject() {
                return subject;
            }
        };
    }
}
