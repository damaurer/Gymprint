package app.gymprint.plan.service;

import app.gymprint.plan.repository.WorkoutPlanRepository;
import java.text.Collator;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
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

    /**
     * Pläne, die sich trainieren lassen (nicht archiviert, mit mindestens einer Übung), nach Name wie in der App; für
     * den vorgeschlagenen Plan in der Erinnerung (#92).
     */
    @Transactional(readOnly = true)
    public List<PlanSummary> trainable(UUID ownerId) {
        Collator collator = Collator.getInstance(Locale.GERMAN);
        return plans
            .findAllByOwnerIdOrderByIdAsc(ownerId)
            .stream()
            .filter(plan -> !plan.isArchived() && !plan.getExercises().isEmpty())
            .map(plan -> new PlanSummary(plan.getId(), plan.getName()))
            .sorted(Comparator.comparing(PlanSummary::name, collator).thenComparing(PlanSummary::id))
            .toList();
    }

    /** ID und Name eines Plans. */
    public record PlanSummary(UUID id, String name) {}

    /** Gibt es den Plan bei der Person? Fremde und unbekannte IDs sehen gleich aus. */
    @Transactional(readOnly = true)
    public boolean exists(UUID ownerId, UUID planId) {
        return planId != null && plans.existsByIdAndOwnerId(planId, ownerId);
    }
}
