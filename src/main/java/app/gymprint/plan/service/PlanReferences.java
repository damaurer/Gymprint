package app.gymprint.plan.service;

import app.gymprint.plan.repository.WorkoutPlanRepository;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Verweise anderer Module auf Pläne (#64): Training und Einheiten fragen hier, ob ein Plan der Person gehört, statt
 * das Repository des Moduls zu lesen.
 */
@Component
public class PlanReferences {

    private final WorkoutPlanRepository plans;

    PlanReferences(WorkoutPlanRepository plans) {
        this.plans = plans;
    }

    /** Gibt es den Plan bei der Person? Fremde und unbekannte IDs sehen gleich aus. */
    @Transactional(readOnly = true)
    public boolean exists(UUID ownerId, UUID planId) {
        return planId != null && plans.existsByIdAndOwnerId(planId, ownerId);
    }
}
