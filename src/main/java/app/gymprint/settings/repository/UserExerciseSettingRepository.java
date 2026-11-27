package app.gymprint.settings.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.settings.domain.UserExerciseSetting;
import java.util.List;
import java.util.UUID;

/** Übungseinstellungen (#71); je Person und Übung höchstens ein Datensatz. */
public interface UserExerciseSettingRepository extends OwnedRepository<UserExerciseSetting> {
    List<UserExerciseSetting> findAllByOwnerIdOrderByIdAsc(UUID ownerId);

    List<UserExerciseSetting> findAllByOwnerIdAndExerciseId(UUID ownerId, UUID exerciseId);
}
