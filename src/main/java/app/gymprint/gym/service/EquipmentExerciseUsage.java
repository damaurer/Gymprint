package app.gymprint.gym.service;

import app.gymprint.exercise.service.ExerciseDeletionListener;
import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Geräte als Nutzer von Übungen (#83): Eine Übung an einem gemeinsamen Gerätedatensatz gilt als verwendet (Löschschutz,
 * FA-EXER-06; Bereich {@code gyms}, Namen der Geräte), zählt für die Reihenfolge der Prüfliste (#57) und wird beim
 * Zusammenführen (FA-EXER-09) in allen Datensätzen umgehängt. Die Gym-Geräte der geänderten Datensätze bekommen eine
 * neue Version und eine Meldung in der Änderungsfolge ihres Gyms.
 *
 * <p>Gelöscht wird eine eigene Übung trotz Verwendung nur mit dem Konto: Nach einer Ablehnung (#57) ist ein Vorschlag
 * wieder privat, steht aber noch an Datensätzen. Vor dem Löschen fällt der Verweis dort weg (für andere war die Übung
 * ohnehin unsichtbar), sonst bräche der Fremdschlüssel die Kontolöschung.
 */
@Component
class EquipmentExerciseUsage implements ExerciseUsage, ExerciseMergeParticipant, ExerciseDeletionListener {

    static final String AREA = "gyms";

    private final EquipmentStore store;
    private final SyncChangeRecorder changes;
    private final GymChangeService history;
    private final GymExecutability executability;
    private final Clock clock;

    EquipmentExerciseUsage(EquipmentStore store, SyncChangeRecorder changes, GymChangeService history, GymExecutability executability, Clock clock) {
        this.store = store;
        this.changes = changes;
        this.history = history;
        this.executability = executability;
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
    public java.util.Map<UUID, Long> countAllUses() {
        return store.countModelsByExercise();
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        List<UUID> models = store.reassignExercise(fromExerciseId, toExerciseId, clock.instant());
        touch(models);
        return models.size();
    }

    @Override
    public void beforeDelete(UUID ownerId, UUID exerciseId) {
        List<UUID> models = store.removeExercise(exerciseId, clock.instant());
        for (UUID model : models) {
            // Ohne Person: Die Übung verschwindet mit dem Konto, nicht durch eine Änderung am Gerät
            history.record(null, new GymChangeService.Change(null, model, null, GymChangeService.MODEL_EXERCISES_REMOVED, Map.of("exerciseIds", List.of(exerciseId)), null));
        }
        touch(models);
    }

    private void touch(List<UUID> models) {
        List<EquipmentStore.TouchedEquipment> all = store.touch(models, clock.instant());
        executability.markDue(all.stream().map(EquipmentStore.TouchedEquipment::gymId).distinct().toList());
        for (EquipmentStore.TouchedEquipment touched : all) {
            changes.recordScoped(GymService.scope(touched.gymId()), GymEquipmentService.ENTITY, touched.id(), SyncChangeKind.UPDATED, touched.version());
        }
    }
}
