package app.gymprint.gym.service;

import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Geräte als Nutzer von Übungen (#83): Eine Übung an einem gemeinsamen Gerätedatensatz gilt als verwendet (Löschschutz,
 * FA-EXER-06; Bereich {@code gyms}, Namen der Geräte), zählt für die Reihenfolge der Prüfliste (#57) und wird beim
 * Zusammenführen (FA-EXER-09) in allen Datensätzen umgehängt. Die Gym-Geräte der geänderten Datensätze bekommen eine
 * neue Version und eine Meldung in der Änderungsfolge ihres Gyms.
 */
@Component
class EquipmentExerciseUsage implements ExerciseUsage, ExerciseMergeParticipant {

    static final String AREA = "gyms";

    private final EquipmentStore store;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    EquipmentExerciseUsage(EquipmentStore store, SyncChangeRecorder changes, Clock clock) {
        this.store = store;
        this.changes = changes;
        this.clock = clock;
    }

    @Override
    public List<ExerciseUse> uses(UUID exerciseId, UUID ownerId) {
        List<String> names = store.modelNamesUsing(exerciseId);
        return names.isEmpty() ? List.of() : List.of(new ExerciseUse(AREA, names));
    }

    @Override
    public long countUses(UUID exerciseId) {
        return store.countModelsUsing(exerciseId);
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        List<UUID> models = store.reassignExercise(fromExerciseId, toExerciseId, clock.instant());
        for (EquipmentStore.TouchedEquipment touched : store.touch(models, clock.instant())) {
            changes.recordScoped(GymService.scope(touched.gymId()), GymEquipmentService.ENTITY, touched.id(), SyncChangeKind.UPDATED, touched.version());
        }
        return models.size();
    }
}
