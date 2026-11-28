package app.gymprint.program.repository;

import app.gymprint.program.domain.ProgramDay;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Trainingstage (#106). */
public interface ProgramDayRepository extends OwnedRepository<ProgramDay> {
    List<ProgramDay> findAllByOwnerIdAndVersionIdOrderByPositionAsc(UUID ownerId, UUID versionId);

    List<ProgramDay> findAllByOwnerIdOrderByVersionIdAscPositionAsc(UUID ownerId);

    Optional<ProgramDay> findFirstByOwnerIdAndPlanId(UUID ownerId, UUID planId);
}
