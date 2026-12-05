package app.gymprint.program.repository;

import app.gymprint.program.domain.ProposalChange;
import app.gymprint.repository.OwnedRepository;
import java.util.Collection;
import java.util.List;
import java.util.UUID;

/** Änderungen der Planvorschläge (#107). */
public interface ProposalChangeRepository extends OwnedRepository<ProposalChange> {
    List<ProposalChange> findAllByOwnerIdOrderByProposalIdAscPositionAsc(UUID ownerId);

    List<ProposalChange> findAllByOwnerIdAndProposalIdOrderByPositionAsc(UUID ownerId, UUID proposalId);

    List<ProposalChange> findAllByOwnerIdAndProposalIdIn(UUID ownerId, Collection<UUID> proposalIds);
}
