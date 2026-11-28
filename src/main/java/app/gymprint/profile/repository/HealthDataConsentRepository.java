package app.gymprint.profile.repository;

import app.gymprint.profile.domain.HealthDataConsent;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Einwilligungen in Gesundheitsangaben (#105); maßgeblich ist die jüngste. */
public interface HealthDataConsentRepository extends OwnedRepository<HealthDataConsent> {
    Optional<HealthDataConsent> findFirstByOwnerIdOrderByGrantedAtDescIdDesc(UUID ownerId);

    List<HealthDataConsent> findAllByOwnerIdOrderByGrantedAtAscIdAsc(UUID ownerId);
}
