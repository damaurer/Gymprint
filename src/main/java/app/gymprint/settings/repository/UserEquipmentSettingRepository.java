package app.gymprint.settings.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.settings.domain.UserEquipmentSetting;
import java.util.List;
import java.util.UUID;

/** Geräteeinstellungen (#71); je Person, Übung und Gym höchstens ein Datensatz. */
public interface UserEquipmentSettingRepository extends OwnedRepository<UserEquipmentSetting> {
    List<UserEquipmentSetting> findAllByOwnerIdOrderByIdAsc(UUID ownerId);

    List<UserEquipmentSetting> findAllByOwnerIdAndExerciseId(UUID ownerId, UUID exerciseId);
}
