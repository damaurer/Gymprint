package app.gymprint.gym.repository;

import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.GymEquipment;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/**
 * Geräte der Gyms (#83). Ob die Person das Gym lesen darf, prüft der Dienst über {@code GymAccessPolicy}, nie das
 * Repository.
 */
public interface GymEquipmentRepository extends Repository<GymEquipment, UUID> {
    GymEquipment saveAndFlush(GymEquipment equipment);

    Optional<GymEquipment> findById(UUID id);

    List<GymEquipment> findAllByGymIdOrderByIdAsc(UUID gymId);

    List<GymEquipment> findAllByGymIdInOrderByIdAsc(java.util.Collection<UUID> gymIds);

    boolean existsByGymIdAndStatusNot(UUID gymId, EquipmentStatus status);
}
