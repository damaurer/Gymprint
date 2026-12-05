package app.gymprint.gym.service;

import app.gymprint.gym.repository.EquipmentCatalogStore;
import java.util.UUID;
import org.springframework.stereotype.Component;

/** Hersteller eines Gyms ziehen beim Zusammenführen mit um (#132, ADR 0104); Ziel behält seine Reihenfolge vorn. */
@Component
class GymManufacturerMerge implements GymMergeParticipant {

    private final EquipmentCatalogStore catalog;

    GymManufacturerMerge(EquipmentCatalogStore catalog) {
        this.catalog = catalog;
    }

    @Override
    public long reassignGym(UUID fromGymId, UUID toGymId) {
        return catalog.reassignGymManufacturers(fromGymId, toGymId);
    }
}
