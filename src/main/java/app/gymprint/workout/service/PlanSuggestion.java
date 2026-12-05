package app.gymprint.workout.service;

import app.gymprint.plan.service.PlanReferences;
import app.gymprint.plan.service.PlanReferences.PlanSummary;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Vorgeschlagener Plan für den Schnellstart auf dem Server (#92, FA-DASH-04), gleiche Regel wie
 * {@code suggestedPlan} im Client: von den schon trainierten Plänen der, der am längsten nicht dran war; ohne
 * trainierten Plan der erste nach Name. Archivierte und leere Pläne nie. Ab #106 kommt der Programmtag dazu.
 */
@Service
public class PlanSuggestion {

    private final PlanReferences plans;
    private final WorkoutSessionRepository sessions;

    PlanSuggestion(PlanReferences plans, WorkoutSessionRepository sessions) {
        this.plans = plans;
        this.sessions = sessions;
    }

    @Transactional(readOnly = true)
    public Optional<PlanSummary> suggested(UUID ownerId) {
        List<PlanSummary> usable = plans.trainable(ownerId);
        if (usable.isEmpty()) {
            return Optional.empty();
        }
        Map<UUID, Instant> lastStart = new HashMap<>();
        for (Object[] row : sessions.findLastStartPerPlan(ownerId)) {
            lastStart.put((UUID) row[0], (Instant) row[1]);
        }
        PlanSummary best = null;
        for (PlanSummary plan : usable) {
            Instant at = lastStart.get(plan.id());
            if (at != null && (best == null || at.isBefore(lastStart.get(best.id())))) {
                best = plan;
            }
        }
        return Optional.of(best != null ? best : usable.getFirst());
    }
}
