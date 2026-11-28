package app.gymprint.program.repository;

import app.gymprint.program.domain.PlanProposal;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Planvorschläge (#107). */
public interface PlanProposalRepository extends OwnedRepository<PlanProposal> {
    List<PlanProposal> findAllByOwnerIdOrderByStartedAtAscIdAsc(UUID ownerId);

    Optional<PlanProposal> findFirstByOwnerIdAndStatus(UUID ownerId, String status);

    Optional<PlanProposal> findFirstByOwnerIdOrderByStartedAtDescIdDesc(UUID ownerId);

    /** Die letzten Vorschläge mit Entscheidung (Momentaufnahme: Entscheidungen zu früheren Vorschlägen). */
    List<PlanProposal> findTop3ByOwnerIdAndStatusNotInOrderByStartedAtDescIdDesc(UUID ownerId, List<String> statuses);
}
