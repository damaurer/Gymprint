package app.gymprint.gym.service;

import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.GymEquipmentRepository;
import app.gymprint.gym.repository.UserGymPreferenceRepository;
import app.gymprint.gym.repository.GymStore;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Verweise anderer Module auf Gyms (#86, ADR 0059): Training, Einheiten und Geräteeinstellungen fragen hier, ob eine
 * Person ein Gym lesen darf, statt Tabellen des Moduls zu lesen. Leseregel ist {@link GymAccessPolicy}.
 */
@Component
public class GymReferences {

    private static final int MAX_MERGE_HOPS = 5;

    private final GymStore store;
    private final GymAccessPolicy policy;

    private final GymEquipmentRepository equipment;
    private final UserGymPreferenceRepository preferences;

    GymReferences(GymStore store, GymAccessPolicy policy, GymEquipmentRepository equipment, UserGymPreferenceRepository preferences) {
        this.store = store;
        this.policy = policy;
        this.equipment = equipment;
        this.preferences = preferences;
    }

    /**
     * Festes Gym der Person (#99, Werkzeug {@code get_gym_equipment}), bei einem zusammengeführten sein Ziel; leer ohne
     * festes Gym oder wenn sie es nicht mehr lesen darf. Das aktuelle Gym kennt nur das Gerät (ADR 0059).
     */
    @Transactional(readOnly = true)
    public Optional<UUID> fixedGym(UUID viewer) {
        return preferences.findByIdAndOwnerId(viewer, viewer).map(preference -> preference.getHomeGymId()).flatMap(id -> target(viewer, id));
    }

    /**
     * Das Gym, auf das ein Verweis zeigen soll: das lesbare Gym selbst, bei einem zusammengeführten sein Ziel. Leer,
     * wenn es das Gym nicht gibt oder die Person es nicht lesen darf (fremde und unbekannte IDs sehen gleich aus).
     */
    @Transactional(readOnly = true)
    public Optional<UUID> target(UUID viewer, UUID gymId) {
        if (gymId == null) {
            return Optional.empty();
        }
        Optional<GymStore.GymRow> row = store.find(policy.visibleTo(viewer), gymId);
        for (int hop = 0; row.isPresent() && GymStatus.MERGED.wire().equals(row.get().status()) && hop < MAX_MERGE_HOPS; hop++) {
            UUID next = row.get().mergedIntoId();
            row = next == null ? Optional.empty() : store.find(policy.visibleTo(viewer), next);
        }
        return row.filter(found -> !GymStatus.MERGED.wire().equals(found.status())).map(GymStore.GymRow::id);
    }

    /** Gehört das Gerät zu diesem Gym, und darf die Person das Gym lesen (#87, zuletzt genutztes Gerät)? */
    @Transactional(readOnly = true)
    public boolean equipmentIn(UUID viewer, UUID gymId, UUID equipmentId) {
        return readable(viewer, gymId) && equipment.findById(equipmentId).map(item -> item.getGymId().equals(gymId)).orElse(false);
    }

    /** Darf die Person das Gym genau unter dieser ID lesen (ohne Umleitung)? */
    @Transactional(readOnly = true)
    public boolean readable(UUID viewer, UUID gymId) {
        return gymId != null && store.find(policy.visibleTo(viewer), gymId).isPresent();
    }
}
