package app.gymprint.notification.repository;

import app.gymprint.notification.domain.PushSubscription;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Push-Abonnements einer Person (#91); Abfragen über alle Personen nur in {@link PushSubscriptionStore}. */
public interface PushSubscriptionRepository extends OwnedRepository<PushSubscription> {
    List<PushSubscription> findAllByOwnerIdOrderByCreatedAtAscIdAsc(UUID ownerId);

    Optional<PushSubscription> findByOwnerIdAndEndpoint(UUID ownerId, String endpoint);
}
