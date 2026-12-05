package app.gymprint.gym.repository;

import app.gymprint.gym.domain.EquipmentModel;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/**
 * Gerätedatensätze als Entität (#83). Sie sind gemeinsame Daten aller Angemeldeten, daher {@link #findById}; Suche und
 * Verbreitung liegen in {@link EquipmentStore}.
 */
public interface EquipmentModelRepository extends Repository<EquipmentModel, UUID> {
    EquipmentModel saveAndFlush(EquipmentModel model);

    Optional<EquipmentModel> findById(UUID id);

    List<EquipmentModel> findAllByIdIn(java.util.Collection<UUID> ids);

    /** Für die Datenauskunft: von der Person erfasste Gerätedatensätze. */
    List<EquipmentModel> findAllByCreatedByOrderByIdAsc(UUID createdBy);
}
