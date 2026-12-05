package app.gymprint.gym.service;

import app.gymprint.exercise.service.ExerciseDeletionListener;
import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.gym.repository.ExecutabilityStore;
import app.gymprint.gym.repository.ExecutabilityStore.OverrideRow;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Anpassungen je Gym als Nutzer von Übungen (#85): Eine ergänzte oder ausgeschlossene Übung gilt als verwendet
 * (Löschschutz, Bereich {@code gyms}, Namen der Gyms) und zählt für die Prüfliste. Beim Zusammenführen (FA-EXER-09)
 * zieht die Anpassung auf das Ziel um (neue abgeleitete ID; die alte meldet sich als gelöscht), beim Löschen einer
 * eigenen Übung mit dem Konto fällt sie weg. Betroffene Gyms werden neu berechnet.
 */
@Component
class ExerciseOverrideUsage implements ExerciseUsage, ExerciseMergeParticipant, ExerciseDeletionListener {

    private final ExecutabilityStore store;
    private final GymExecutability executability;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    ExerciseOverrideUsage(ExecutabilityStore store, GymExecutability executability, SyncChangeRecorder changes, Clock clock) {
        this.store = store;
        this.executability = executability;
        this.changes = changes;
        this.clock = clock;
    }

    @Override
    public List<ExerciseUse> uses(UUID exerciseId, UUID ownerId) {
        List<String> names = store.gymNamesWithOverride(exerciseId);
        return names.isEmpty() ? List.of() : List.of(new ExerciseUse(EquipmentExerciseUsage.AREA, names));
    }

    @Override
    public long countUses(UUID exerciseId) {
        return store.gymNamesWithOverride(exerciseId).size();
    }

    @Override
    public java.util.Map<UUID, Long> countAllUses() {
        return store.countGymsWithOverrideByExercise();
    }

    @Override
    public long reassign(UUID fromExerciseId, UUID toExerciseId) {
        Set<UUID> gyms = new TreeSet<>(store.gymsWithExercise(fromExerciseId));
        Instant now = clock.instant();
        List<OverrideRow> rows = store.overridesOfExercise(fromExerciseId);
        for (OverrideRow row : rows) {
            UUID target = ExerciseOverrideIds.of(row.gymId(), toExerciseId, row.equipmentId());
            Optional<OverrideRow> existing = store.findOverride(target);
            store.deleteOverride(row.id());
            changes.recordScoped(GymService.scope(row.gymId()), GymExerciseOverrideService.ENTITY, row.id(), SyncChangeKind.DELETED, row.version() + 1);
            // Eine Anpassung am Ziel geht vor; fehlt sie (oder ist aufgehoben), übernimmt das Ziel die Art der alten
            if (row.kind() != null && (existing.isEmpty() || existing.get().kind() == null)) {
                long version = store.saveOverride(target, row.gymId(), toExerciseId, row.equipmentId(), row.kind(), null, now);
                changes.recordScoped(GymService.scope(row.gymId()), GymExerciseOverrideService.ENTITY, target, existing.isEmpty() ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, version);
            }
        }
        executability.markDue(gyms);
        return rows.size();
    }

    @Override
    public void beforeDelete(UUID ownerId, UUID exerciseId) {
        Set<UUID> gyms = new TreeSet<>(store.gymsWithExercise(exerciseId));
        for (OverrideRow row : store.overridesOfExercise(exerciseId)) {
            store.deleteOverride(row.id());
            changes.recordScoped(GymService.scope(row.gymId()), GymExerciseOverrideService.ENTITY, row.id(), SyncChangeKind.DELETED, row.version() + 1);
        }
        executability.markDue(gyms);
    }
}
