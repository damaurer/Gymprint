package app.gymprint.workout.service;

import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import app.gymprint.workout.repository.WorkoutStore;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Trainings als Nutzer von Übungen (#64): Löschschutz (FA-EXER-06) für Einheiten und das aktive Training,
 * Reihenfolge der Prüfliste und Umhängen beim Zusammenführen (FA-EXER-09). Jede geänderte Einheit und jedes
 * geänderte aktive Training bekommt eine neue Version und eine Meldung in der Änderungsfolge seiner Person.
 */
@Component
class WorkoutExerciseUsage implements ExerciseUsage, ExerciseMergeParticipant {

    static final String AREA = "workouts";

    private final WorkoutStore store;
    private final WorkoutSessionRepository sessions;
    private final WorkoutSessionSyncHandler sessionHandler;
    private final ActiveWorkoutSyncHandler activeHandler;

    WorkoutExerciseUsage(WorkoutStore store, WorkoutSessionRepository sessions, WorkoutSessionSyncHandler sessionHandler, ActiveWorkoutSyncHandler activeHandler) {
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
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        long changed = 0;
        for (WorkoutStore.Ref ref : store.sessionsUsing(fromExerciseId)) {
            WorkoutSession session = sessions.findByIdAndOwnerId(ref.id(), ref.ownerId()).orElseThrow();
            for (SessionExercise exercise : session.getExercises()) {
                if (exercise.getExerciseId().equals(fromExerciseId)) {
                    exercise.changeExerciseId(toExerciseId);
                    changed++;
                }
            }
            sessionHandler.persist(session, SyncChangeKind.UPDATED);
        }
        for (WorkoutStore.Ref ref : store.activeWorkoutsMentioning(fromExerciseId)) {
            if (activeHandler.reassign(ref.ownerId(), ref.id(), fromExerciseId, toExerciseId)) {
                changed++;
            }
        }
        return changed;
    }
}
