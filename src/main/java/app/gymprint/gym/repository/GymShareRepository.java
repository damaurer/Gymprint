package app.gymprint.gym.repository;

import app.gymprint.gym.domain.GymShare;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Eigene Teilen-Links der Homegyms (#89); nur eigentümergebundene Methoden (ADR 0018). Fremde Tokens: {@link HomegymStore}. */
public interface GymShareRepository extends OwnedRepository<GymShare> {
    List<GymShare> findAllByOwnerIdOrderByIdAsc(UUID ownerId);

    List<GymShare> findAllByOwnerIdAndGymIdOrderByIdAsc(UUID ownerId, UUID gymId);
}
