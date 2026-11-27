package app.gymprint.settings.service;

import app.gymprint.settings.domain.UserEquipmentSetting;
import app.gymprint.settings.repository.UserEquipmentSettingRepository;
import java.util.Collection;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Zuletzt genutztes Gerät je Übung und Gym aus den Geräteeinstellungen (#87, {@code gym_equipment_id}). Andere Module
 * (Training) lesen es hier, nicht über das Repository.
 */
@Service
public class EquipmentSettingLinks {

    private final UserEquipmentSettingRepository settings;

    public EquipmentSettingLinks(UserEquipmentSettingRepository settings) {
        this.settings = settings;
    }

    /** Übung → verknüpftes Gerät im Gym; Übungen ohne Verknüpfung fehlen. */
    @Transactional(readOnly = true)
    public Map<UUID, UUID> linked(UUID ownerId, UUID gymId, Collection<UUID> exerciseIds) {
        Map<UUID, UUID> linked = new HashMap<>();
        if (gymId == null || exerciseIds.isEmpty()) {
            return linked;
        }
        for (UserEquipmentSetting setting : settings.findAllByOwnerIdAndGymIdAndExerciseIdIn(ownerId, gymId, exerciseIds)) {
            if (setting.getGymEquipmentId() != null) {
                linked.put(setting.getExerciseId(), setting.getGymEquipmentId());
            }
        }
        return linked;
    }
}
