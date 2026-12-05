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
 * trainierten Plan der erste nach Name. Archivierte und leere Pläne nie. Mit Programm (#106) ist es der Plan des
 * nächsten fälligen Trainingstags (FR-27).
 */
@Service
public class PlanSuggestion {

    private final PlanReferences plans;
    private final WorkoutSessionRepository sessions;
    private final WeeklyPlanSource program;

    PlanSuggestion(PlanReferences plans, WorkoutSessionRepository sessions, @org.springframework.context.annotation.Lazy WeeklyPlanSource program) {
        this.plans = plans;
        this.sessions = sessions;
        this.program = program;
    }

    @Transactional(readOnly = true)
    public Optional<PlanSummary> suggested(UUID ownerId) {
        return suggested(ownerId, null);
    }

    /** Wie {@link #suggested(UUID)}; mit Programm der Plan des fälligen Tags in {@code zone} (sonst Zone des Profils). */
    @Transactional(readOnly = true)
    public Optional<PlanSummary> suggested(UUID ownerId, java.time.ZoneId zone) {
        Optional<WeeklyPlanSource.DueDay> due = program.dueDay(ownerId, zone);
        if (due.isPresent() && due.get().programDayId() != null && due.get().planId() != null) {
            return Optional.of(new PlanSummary(due.get().planId(), due.get().planName()));
        }
        return byLastUse(ownerId);
    }

    private Optional<PlanSummary> byLastUse(UUID ownerId) {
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
