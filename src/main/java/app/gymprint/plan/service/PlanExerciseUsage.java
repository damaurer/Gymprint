package app.gymprint.plan.service;

import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.plan.domain.PlanExercise;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.PlanStore;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.sync.service.SyncChangeKind;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Pläne als Nutzer von Übungen (#58): Löschschutz (FA-EXER-06), Reihenfolge der Prüfliste (#57) und Umhängen beim
 * Zusammenführen (FA-EXER-09). Jeder geänderte Plan bekommt eine neue Version und eine Meldung in der Änderungsfolge
 * seiner Person, damit alle Geräte den neuen Verweis erhalten.
 */
@Component
class PlanExerciseUsage implements ExerciseUsage, ExerciseMergeParticipant {

    static final String AREA = "plans";

    private final PlanStore store;
    private final WorkoutPlanRepository plans;
    private final PlanSyncHandler handler;

    PlanExerciseUsage(PlanStore store, WorkoutPlanRepository plans, PlanSyncHandler handler) {
        this.store = store;
        this.plans = plans;
        this.handler = handler;
    }

    @Override
    public List<ExerciseUse> uses(UUID exerciseId, UUID ownerId) {
        List<String> names = store.planNamesUsing(exerciseId, ownerId);
        return names.isEmpty() ? List.of() : List.of(new ExerciseUse(AREA, names));
    }

    @Override
    public long countUses(UUID exerciseId) {
        return store.countPlansUsing(exerciseId);
    }

    @Override
    public java.util.Map<UUID, Long> countAllUses() {
        return store.countPlansByExercise();
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        long changed = 0;
        for (PlanStore.PlanRef ref : store.plansUsing(fromExerciseId)) {
            WorkoutPlan plan = plans.findByIdAndOwnerId(ref.planId(), ref.ownerId()).orElseThrow();
            for (PlanExercise exercise : plan.getExercises()) {
                if (exercise.getExerciseId().equals(fromExerciseId)) {
                    exercise.changeExerciseId(toExerciseId);
                    changed++;
                }
            }
            handler.persist(plan, SyncChangeKind.UPDATED);
        }
        return changed;
    }
}
