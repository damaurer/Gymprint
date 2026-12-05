package app.gymprint.workout.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.workout.domain.WorkoutSession;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Abgeschlossene Einheiten einer Person (#64); nur eigentümergebundene Methoden (ADR 0018). */
public interface WorkoutSessionRepository extends OwnedRepository<WorkoutSession> {
    List<WorkoutSession> findAllByOwnerIdOrderByStartedAtAscIdAsc(UUID ownerId);

    /** Einheit, zu der eine Übung der Einheit gehört. */
    @Query("select s from WorkoutSession s join s.exercises e where e.id = :exerciseId and s.ownerId = :ownerId")
    Optional<WorkoutSession> findByExercise(@Param("exerciseId") UUID exerciseId, @Param("ownerId") UUID ownerId);
}
