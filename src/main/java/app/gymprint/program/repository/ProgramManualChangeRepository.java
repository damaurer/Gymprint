package app.gymprint.program.repository;

import app.gymprint.program.domain.ProgramManualChange;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Protokoll manueller Änderungen (#106, FA-PROG-19). */
public interface ProgramManualChangeRepository extends OwnedRepository<ProgramManualChange> {
    List<ProgramManualChange> findAllByOwnerIdOrderByChangedAtAscIdAsc(UUID ownerId);
}
