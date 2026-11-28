package app.gymprint.workout.service;

import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import app.gymprint.workout.repository.WorkoutStore;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Trainings als Nutzer von Übungen (#64): Löschschutz (FA-EXER-06) für Einheiten und das aktive Training,
 * Reihenfolge der Prüfliste und Umhängen beim Zusammenführen (FA-EXER-09). Jede geänderte Einheit und jedes
 * geänderte aktive Training bekommt eine neue Version und eine Meldung in der Änderungsfolge seiner Person; danach
 * rechnet {@link WorkoutRecalculation} Bestleistungen und Bestwerte der betroffenen Personen einmal neu.
 */
@Component
class WorkoutExerciseUsage implements ExerciseUsage, ExerciseMergeParticipant {

    static final String AREA = "workouts";

    private final WorkoutStore store;
    private final WorkoutSessionRepository sessions;
    private final WorkoutSessionSyncHandler sessionHandler;
    private final ActiveWorkoutSyncHandler activeHandler;
    private final WorkoutRecalculation recalculation;

    WorkoutExerciseUsage(
        WorkoutStore store,
        WorkoutSessionRepository sessions,
        WorkoutSessionSyncHandler sessionHandler,
        ActiveWorkoutSyncHandler activeHandler,
        WorkoutRecalculation recalculation
    ) {
        this.recalculation = recalculation;
        this.store = store;
        this.sessions = sessions;
        this.sessionHandler = sessionHandler;
        this.activeHandler = activeHandler;
    }

    @Override
    public List<ExerciseUse> uses(UUID exerciseId, UUID ownerId) {
        List<String> names = new ArrayList<>(store.sessionLabelsUsing(exerciseId, ownerId));
        store.activeWorkoutLabelUsing(exerciseId, ownerId).ifPresent(names::add);
        return names.isEmpty() ? List.of() : List.of(new ExerciseUse(AREA, names));
    }

    @Override
    public long countUses(UUID exerciseId) {
        return store.countSessionsUsing(exerciseId);
    }

    @Override
    public java.util.Map<UUID, Long> countAllUses() {
        return store.countSessionsByExercise();
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        long changed = 0;
        Set<UUID> owners = new LinkedHashSet<>();
        for (WorkoutStore.Ref ref : store.sessionsUsing(fromExerciseId)) {
            owners.add(ref.ownerId());
            WorkoutSession session = sessions.findByIdAndOwnerId(ref.id(), ref.ownerId()).orElseThrow();
            for (SessionExercise exercise : session.getExercises()) {
                if (exercise.getExerciseId().equals(fromExerciseId)) {
                    exercise.changeExerciseId(toExerciseId);
                    changed++;
                }
                if (fromExerciseId.equals(exercise.getReplacedExerciseId())) {
                    exercise.changeReplacedExerciseId(toExerciseId);
                }
            }
            sessionHandler.persist(session, SyncChangeKind.UPDATED);
        }
        // Ohne Ereignis: Bestleistungen und Bestwerte der betroffenen Personen einmal neu (ADR 0040)
        owners.forEach(recalculation::recalculate);
        for (WorkoutStore.Ref ref : store.activeWorkoutsMentioning(fromExerciseId)) {
            if (activeHandler.reassign(ref.ownerId(), ref.id(), fromExerciseId, toExerciseId)) {
                changed++;
            }
        }
        return changed;
    }
}
