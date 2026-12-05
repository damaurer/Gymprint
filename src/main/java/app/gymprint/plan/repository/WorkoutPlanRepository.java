package app.gymprint.plan.repository;

import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Pläne einer Person (#58); nur eigentümergebundene Methoden (ADR 0018). */
public interface WorkoutPlanRepository extends OwnedRepository<WorkoutPlan> {
    List<WorkoutPlan> findAllByOwnerIdOrderByIdAsc(UUID ownerId);
}
