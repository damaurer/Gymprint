package app.gymprint.settings.service;

import app.gymprint.exercise.service.ExerciseDeletionListener;
import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.settings.domain.UserEquipmentSetting;
import app.gymprint.settings.domain.UserExerciseSetting;
import app.gymprint.settings.repository.ExerciseSettingStore;
import app.gymprint.settings.repository.UserEquipmentSettingRepository;
import app.gymprint.settings.repository.UserExerciseSettingRepository;
import app.gymprint.sync.service.FieldClocks;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Übungseinstellungen beim Löschen und Zusammenführen von Übungen (#71). Einstellungen verhindern das Löschen einer
 * eigenen Übung nicht, sie verschwinden mit ihr. Beim Zusammenführen (FA-EXER-09) ändert sich mit der Übung die
 * abgeleitete ID: Der Datensatz wird unter der neuen ID angelegt und der alte gelöscht, beides in der Änderungsfolge.
 * Hat die Person für die Zielübung schon Einstellungen, bleiben diese, die der alten Übung entfallen.
 */
@Component
class ExerciseSettingUsage implements ExerciseMergeParticipant, ExerciseDeletionListener {

    private final ExerciseSettingStore store;
    private final UserExerciseSettingRepository exerciseSettings;
    private final UserEquipmentSettingRepository equipmentSettings;
    private final ExerciseSettingSyncHandler exerciseHandler;
    private final EquipmentSettingSyncHandler equipmentHandler;

    ExerciseSettingUsage(
        ExerciseSettingStore store,
        UserExerciseSettingRepository exerciseSettings,
        UserEquipmentSettingRepository equipmentSettings,
        ExerciseSettingSyncHandler exerciseHandler,
        EquipmentSettingSyncHandler equipmentHandler
    ) {
        this.store = store;
        this.exerciseSettings = exerciseSettings;
        this.equipmentSettings = equipmentSettings;
        this.exerciseHandler = exerciseHandler;
        this.equipmentHandler = equipmentHandler;
    }

    @Override
    public void beforeDelete(UUID ownerId, UUID exerciseId) {
        exerciseSettings.findAllByOwnerIdAndExerciseId(ownerId, exerciseId).forEach(exerciseHandler::remove);
        equipmentSettings.findAllByOwnerIdAndExerciseId(ownerId, exerciseId).forEach(equipmentHandler::remove);
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        long changed = 0;
        for (UUID ownerId : store.ownersUsing(fromExerciseId)) {
            boolean targetHasSetting = !exerciseSettings.findAllByOwnerIdAndExerciseId(ownerId, toExerciseId).isEmpty();
            for (UserExerciseSetting setting : exerciseSettings.findAllByOwnerIdAndExerciseId(ownerId, fromExerciseId)) {
                if (!targetHasSetting) {
                    exerciseHandler.create(ownerId, toExerciseId, exerciseHandler.fieldsOfSetting(setting), FieldClocks.parse(setting.getFieldClock()));
                }
                exerciseHandler.remove(setting);
                changed++;
            }
            // Je Gym (#86): Die Einstellung zieht um, wenn das Ziel für dieses Gym noch keine hat
            java.util.Set<UUID> targetGyms = new java.util.HashSet<>();
            equipmentSettings.findAllByOwnerIdAndExerciseId(ownerId, toExerciseId).forEach(setting -> targetGyms.add(setting.getGymId()));
            for (UserEquipmentSetting setting : equipmentSettings.findAllByOwnerIdAndExerciseId(ownerId, fromExerciseId)) {
                if (targetGyms.add(setting.getGymId())) {
                    equipmentHandler.create(ownerId, toExerciseId, setting.getGymId(), equipmentHandler.fieldsOfSetting(setting), FieldClocks.parse(setting.getFieldClock()));
                }
                equipmentHandler.remove(setting);
                changed++;
            }
        }
        return changed;
    }
}
