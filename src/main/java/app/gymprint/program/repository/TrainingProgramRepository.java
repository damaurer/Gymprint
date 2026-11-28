package app.gymprint.program.repository;

import app.gymprint.program.domain.TrainingProgram;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Programme (#106). */
public interface TrainingProgramRepository extends OwnedRepository<TrainingProgram> {
    Optional<TrainingProgram> findFirstByOwnerIdAndStatus(UUID ownerId, String status);

    List<TrainingProgram> findAllByOwnerIdOrderByCreatedAtAscIdAsc(UUID ownerId);
}
