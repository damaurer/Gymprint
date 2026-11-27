package app.gymprint.gym.repository;

import app.gymprint.gym.domain.GymMember;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Eigene Mitnutzungen von Homegyms (#89); nur eigentümergebundene Methoden. Mitglieder eines Gyms: {@link HomegymStore}. */
public interface GymMemberRepository extends OwnedRepository<GymMember> {
    List<GymMember> findAllByOwnerIdOrderByIdAsc(UUID ownerId);

    Optional<GymMember> findByOwnerIdAndGymId(UUID ownerId, UUID gymId);
}
