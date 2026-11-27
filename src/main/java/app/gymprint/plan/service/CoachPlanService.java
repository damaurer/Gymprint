package app.gymprint.plan.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.plan.domain.PlanExercise;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.sync.service.SyncChangeKind;
import java.text.Collator;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Planzugriff für die Werkzeuge des KI-Trainers (#99, docs/02 §3.7.5): vorhandene Pläne lesen und einem Plan genau eine
 * Übung anhängen. Geschrieben wird wie bei Import und Zusammenführung über {@link PlanSyncHandler} (Prüfung der
 * Übung, Fassung, Dauer) mit Meldung an die Änderungsfolge; ein Gerät mit älterem Stand führt beim nächsten Abgleich
 * zusammen. Löschen gibt es hier bewusst nicht (docs/02 §3.7.8).
 */
@Service
public class CoachPlanService {

    private final WorkoutPlanRepository plans;
    private final PlanSyncHandler handler;
    private final PlanCodec codec;
    private final ExerciseService exerciseService;

    CoachPlanService(WorkoutPlanRepository plans, PlanSyncHandler handler, PlanCodec codec, ExerciseService exerciseService) {
        this.exerciseService = exerciseService;
        this.plans = plans;
        this.handler = handler;
        this.codec = codec;
    }

    /** Ein Plan der Person mit den Übungs-IDs in Reihenfolge. */
    public record PlanOverview(UUID id, String name, String description, boolean archived, String origin, List<UUID> exerciseIds) {}

    /** Alle Pläne der Person, archivierte zuletzt, sonst nach Name wie in der App. */
    @Transactional(readOnly = true)
    public List<PlanOverview> overview(UUID ownerId) {
        Collator collator = Collator.getInstance(Locale.GERMAN);
        return plans
            .findAllByOwnerIdOrderByIdAsc(ownerId)
            .stream()
            .map(plan ->
                new PlanOverview(
                    plan.getId(),
                    plan.getName(),
                    plan.getDescription(),
                    plan.isArchived(),
                    plan.getOrigin().wire(),
                    plan.getExercises().stream().map(PlanExercise::getExerciseId).toList()
                )
            )
            .sorted(Comparator.comparing(PlanOverview::archived).thenComparing(PlanOverview::name, collator).thenComparing(PlanOverview::id))
            .toList();
    }

    /** Eine Satzvorlage für {@link #addExercise}; leere Angaben entfallen. */
    public record SetInput(java.math.BigDecimal weightKg, Integer reps, Integer durationSeconds, Integer restSeconds) {}

    /** Ergebnis von {@link #addExercise}. */
    public record AddedExercise(UUID planId, String planName, UUID exerciseId, int exerciseCount) {}

    /** Warum eine Übung nicht angehängt wurde. */
    public enum Refusal {
        /** Plan unbekannt oder fremd (sieht gleich aus). */
        PLAN_NOT_FOUND,
        /** Plan hat schon {@link WorkoutPlan#MAX_EXERCISES} Übungen. */
        PLAN_FULL,
        /** Übung ist für die Person nicht verwendbar. */
        EXERCISE_UNAVAILABLE,
    }

    /** Ergebnis oder Ablehnung. */
    public record AddResult(Optional<AddedExercise> added, Refusal refusal) {
        static AddResult refused(Refusal refusal) {
            return new AddResult(Optional.empty(), refusal);
        }
    }

    /**
     * Hängt genau eine Übung mit den Sätzen ans Ende eines eigenen Plans. Eine zusammengeführte Übung wird durch ihr
     * Ziel ersetzt (wie im Abgleich); ungültige Satzwerte ergeben {@code error.validation}.
     *
     * @param trackingType Erfassungsart der Planübung im Wire-Format, {@code null} für die Standardart der Übung
     */
    @Transactional
    public AddResult addExercise(UUID ownerId, UUID planId, UUID exerciseId, String trackingType, List<SetInput> sets) {
        WorkoutPlan plan = planId == null ? null : plans.findByIdAndOwnerId(planId, ownerId).orElse(null);
        if (plan == null) {
            return AddResult.refused(Refusal.PLAN_NOT_FOUND);
        }
        if (plan.getExercises().size() >= WorkoutPlan.MAX_EXERCISES) {
            return AddResult.refused(Refusal.PLAN_FULL);
        }
        if (exerciseId == null || exerciseService.referenceable(ownerId, exerciseId).isEmpty()) {
            return AddResult.refused(Refusal.EXERCISE_UNAVAILABLE);
        }
        @SuppressWarnings("unchecked")
        List<Object> exercises = new ArrayList<>((List<Object>) codec.toWire(codec.state(plan)).get("exercises"));
        Map<String, Object> added = new LinkedHashMap<>();
        added.put("id", UUID.randomUUID().toString());
        added.put("exerciseId", exerciseId.toString());
        if (trackingType != null) {
            added.put("trackingType", trackingType);
        }
        List<Map<String, Object>> wireSets = new ArrayList<>();
        for (SetInput set : sets) {
            Map<String, Object> wire = new LinkedHashMap<>();
            putIfPresent(wire, "weightKg", set.weightKg());
            putIfPresent(wire, "reps", set.reps());
            putIfPresent(wire, "durationSeconds", set.durationSeconds());
            putIfPresent(wire, "restSeconds", set.restSeconds());
            wireSets.add(wire);
        }
        added.put("sets", wireSets);
        exercises.add(added);
        handler.apply(plan, "exercises", PlanCodec.exerciseList(codec.parse("exercises", exercises)));
        WorkoutPlan saved = handler.persist(plan, SyncChangeKind.UPDATED);
        UUID stored = saved.getExercises().getLast().getExerciseId();
        return new AddResult(Optional.of(new AddedExercise(saved.getId(), saved.getName(), stored, saved.getExercises().size())), null);
    }

    private static void putIfPresent(Map<String, Object> map, String key, Object value) {
        if (value != null) {
            map.put(key, value);
        }
    }
}
