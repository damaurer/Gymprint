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
    private final PlanCodec codec;

    PlanReferences(WorkoutPlanRepository plans, PlanCodec codec) {
        this.plans = plans;
        this.codec = codec;
    }

    /**
     * Inhalt eines Plans der Person (#106): Programmtage zeigen Übungsanzahl und Dauer, das kurze Training für heute
     * kürzt daraus. Leer für fremde und unbekannte IDs.
     */
    public record PlanContent(UUID id, String name, int estimatedDurationSeconds, boolean archived, List<PlanExerciseData> exercises) {}

    @Transactional(readOnly = true)
    public java.util.Optional<PlanContent> content(UUID ownerId, UUID planId) {
        if (planId == null) {
            return java.util.Optional.empty();
        }
        return plans
            .findByIdAndOwnerId(planId, ownerId)
            .map(plan ->
                new PlanContent(plan.getId(), plan.getName(), plan.getEstimatedDurationSeconds(), plan.isArchived(), PlanCodec.exerciseList(codec.state(plan).get("exercises")))
            );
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
