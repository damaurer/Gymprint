package app.gymprint.ai.repository;

import app.gymprint.ai.domain.ExerciseProposal;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Vorschauen des Trainers (#102), nur eigentümergebunden. */
public interface ExerciseProposalRepository extends OwnedRepository<ExerciseProposal> {
    List<ExerciseProposal> findAllByOwnerIdOrderByCreatedAtAscIdAsc(UUID ownerId);

    List<ExerciseProposal> findAllByOwnerIdAndMessageIdIn(UUID ownerId, java.util.Collection<UUID> messageIds);
}
