package app.gymprint.profile.repository;

import app.gymprint.profile.domain.BodyMeasurement;
import app.gymprint.repository.OwnedRepository;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Körpermessungen (#105); Gesundheitsangaben, nur das Modul {@code profile} greift zu (ArchUnit). */
public interface BodyMeasurementRepository extends OwnedRepository<BodyMeasurement> {
    List<BodyMeasurement> findAllByOwnerIdOrderByMeasuredOnAsc(UUID ownerId);

    Optional<BodyMeasurement> findByOwnerIdAndMeasuredOn(UUID ownerId, LocalDate measuredOn);
}
