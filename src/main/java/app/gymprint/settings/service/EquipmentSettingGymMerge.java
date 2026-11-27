package app.gymprint.settings.service;

import app.gymprint.gym.service.GymMergeParticipant;
import app.gymprint.settings.domain.UserEquipmentSetting;
import app.gymprint.settings.repository.ExerciseSettingStore;
import app.gymprint.settings.repository.UserEquipmentSettingRepository;
import app.gymprint.sync.service.FieldClocks;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Geräteeinstellungen beim Zusammenführen zweier Gyms (#90). Die ID hängt am Gym (ADR 0044): Die Einstellung wird
 * unter der neuen ID im Ziel angelegt (mit verknüpftem Gerät) und die alte gelöscht, beides in der Änderungsfolge. Hat
 * die Person für die Übung im Ziel schon eine Einstellung, bleibt diese.
 */
@Component
class EquipmentSettingGymMerge implements GymMergeParticipant {

    private final ExerciseSettingStore store;
    private final UserEquipmentSettingRepository settings;
    private final EquipmentSettingSyncHandler handler;

    EquipmentSettingGymMerge(ExerciseSettingStore store, UserEquipmentSettingRepository settings, EquipmentSettingSyncHandler handler) {
        this.store = store;
        this.settings = settings;
        this.handler = handler;
    }

    @Override
    public long reassignGym(UUID fromGymId, UUID toGymId) {
        long changed = 0;
        for (UUID ownerId : store.ownersAtGym(fromGymId)) {
            Set<UUID> inTarget = new HashSet<>();
            settings.findAllByOwnerIdAndGymId(ownerId, toGymId).forEach(setting -> inTarget.add(setting.getExerciseId()));
            for (UserEquipmentSetting setting : settings.findAllByOwnerIdAndGymId(ownerId, fromGymId)) {
                if (inTarget.add(setting.getExerciseId())) {
                    UserEquipmentSetting created = handler.create(ownerId, setting.getExerciseId(), toGymId, handler.fieldsOfSetting(setting), FieldClocks.parse(setting.getFieldClock()));
                    if (setting.getGymEquipmentId() != null) {
                        handler.linkEquipment(created, setting.getGymEquipmentId());
                    }
                }
                handler.remove(setting);
                changed++;
            }
        }
        return changed;
    }
}
