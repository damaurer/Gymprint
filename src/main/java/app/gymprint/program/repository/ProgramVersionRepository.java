package app.gymprint.program.repository;

import app.gymprint.program.domain.ProgramVersion;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Programmversionen (#106). */
public interface ProgramVersionRepository extends OwnedRepository<ProgramVersion> {
    List<ProgramVersion> findAllByOwnerIdOrderByValidFromAscNumberAsc(UUID ownerId);

    List<ProgramVersion> findAllByOwnerIdAndProgramIdOrderByNumberAsc(UUID ownerId, UUID programId);
}
