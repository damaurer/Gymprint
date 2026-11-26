package app.gymprint.account.repository;

import app.gymprint.account.domain.AccountDeletion;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Limit;
import org.springframework.data.repository.Repository;

/** Outbox der Kontolöschung (#52); nur für den Löschablauf und die Administration (Zähler). */
public interface AccountDeletionRepository extends Repository<AccountDeletion, UUID> {
    AccountDeletion saveAndFlush(AccountDeletion deletion);

    Optional<AccountDeletion> findById(UUID id);

    /** Fällige Einträge, älteste zuerst. */
    List<AccountDeletion> findAllByNextAttemptAtLessThanEqualOrderByNextAttemptAtAsc(Instant now, Limit limit);

    boolean existsByKeycloakUserId(String keycloakUserId);

    /** Einträge mit mindestens einem gescheiterten Versuch; die Administration sieht sie als offene Punkte. */
    long countByAttemptsGreaterThan(int attempts);

    void delete(AccountDeletion deletion);
}
