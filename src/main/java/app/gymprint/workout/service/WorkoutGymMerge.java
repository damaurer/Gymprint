package app.gymprint.workout.service;

import app.gymprint.gym.service.GymMergeParticipant;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.workout.domain.ActiveWorkout;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.ActiveWorkoutRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import app.gymprint.workout.repository.WorkoutStore;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Einheiten und aktives Training beim Zusammenführen zweier Gyms (#90): das Gym wird ersetzt, sonst nichts; Kennzahlen
 * und Bestleistungen bleiben, weil sie nicht vom Gym abhängen. Jede Änderung geht in die Änderungsfolge der Person.
 */
@Component
class WorkoutGymMerge implements GymMergeParticipant {

    private final WorkoutStore store;
    private final WorkoutSessionRepository sessions;
    private final ActiveWorkoutRepository workouts;
    private final SyncChangeRecorder changes;

    WorkoutGymMerge(WorkoutStore store, WorkoutSessionRepository sessions, ActiveWorkoutRepository workouts, SyncChangeRecorder changes) {
        this.store = store;
        this.sessions = sessions;
        this.workouts = workouts;
        this.changes = changes;
    }

    @Override
    public long reassignGym(UUID fromGymId, UUID toGymId) {
        long changed = 0;
        for (WorkoutStore.Ref ref : store.sessionsAtGym(fromGymId)) {
            WorkoutSession session = sessions.requireOwned(ref.id(), ref.ownerId());
            session.changeGymId(toGymId);
            WorkoutSession saved = sessions.saveAndFlush(session);
            changes.record(saved.getOwnerId(), WorkoutSessionSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            changed++;
        }
        for (WorkoutStore.Ref ref : store.activeWorkoutsAtGym(fromGymId)) {
            ActiveWorkout workout = workouts.requireOwned(ref.id(), ref.ownerId());
            workout.changeGymId(toGymId);
            ActiveWorkout saved = workouts.saveAndFlush(workout);
            changes.record(saved.getOwnerId(), ActiveWorkoutSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            changed++;
        }
        return changed;
    }
}
