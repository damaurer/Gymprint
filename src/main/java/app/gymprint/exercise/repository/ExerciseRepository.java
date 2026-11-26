package app.gymprint.exercise.repository;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseVisibility;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/**
 * Übungen als Entität. Bis eigene Übungen kommen (#56), liest es nur Übungen für alle; mit #56 kommen Methoden mit
 * Eigentümer dazu. Kein {@code findById}: eine fremde eigene Übung darf nie über ihre ID erreichbar sein.
 */
public interface ExerciseRepository extends Repository<Exercise, UUID> {
    Optional<Exercise> findByIdAndVisibility(UUID id, ExerciseVisibility visibility);
}
