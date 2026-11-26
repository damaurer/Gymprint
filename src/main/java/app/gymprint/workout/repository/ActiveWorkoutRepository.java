package app.gymprint.workout.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.workout.domain.ActiveWorkout;
import java.util.Optional;
import java.util.UUID;

/** Aktives Training einer Person (#64); höchstens eines (FR-01). */
public interface ActiveWorkoutRepository extends OwnedRepository<ActiveWorkout> {
    Optional<ActiveWorkout> findByOwnerId(UUID ownerId);
}
