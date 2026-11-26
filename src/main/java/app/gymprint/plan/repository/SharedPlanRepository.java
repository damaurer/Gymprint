package app.gymprint.plan.repository;

import app.gymprint.plan.domain.SharedPlan;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Eigene Links auf geteilte Pläne (#62); nur eigentümergebundene Methoden (ADR 0018). Fremde Tokens: {@link PlanStore}. */
public interface SharedPlanRepository extends OwnedRepository<SharedPlan> {
    List<SharedPlan> findAllByOwnerIdOrderByIdAsc(UUID ownerId);

    List<SharedPlan> findAllByOwnerIdAndPlanIdOrderByIdAsc(UUID ownerId, UUID planId);
}
