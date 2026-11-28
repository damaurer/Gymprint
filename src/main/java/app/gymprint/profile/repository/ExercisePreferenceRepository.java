package app.gymprint.profile.repository;

import app.gymprint.profile.domain.ExercisePreference;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Übungsvorlieben (#105). */
public interface ExercisePreferenceRepository extends OwnedRepository<ExercisePreference> {
    List<ExercisePreference> findAllByOwnerIdOrderByCreatedAtAscIdAsc(UUID ownerId);

    List<ExercisePreference> findAllByOwnerIdAndExerciseId(UUID ownerId, UUID exerciseId);

    List<ExercisePreference> findAllByOwnerIdAndKind(UUID ownerId, String kind);

}
