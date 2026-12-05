package app.gymprint.gym.service;

import app.gymprint.gym.service.GymExerciseOverrideService.OverrideDto;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Anpassungen je Gym in der Synchronisation (#85, ADR 0058): gemeinsame Daten im Bereich {@code gym:<id>}, gespiegelt
 * für die Gyms aus {@link GymMirror}. Aus der Warteschlange nur {@code op: community} mit {@code gymId},
 * {@code exerciseId}, optional {@code equipmentId} und {@code kind} (leer = aufheben); die ID ist abgeleitet
 * ({@link ExerciseOverrideIds}).
 */
@Component
public class GymExerciseOverrideSyncHandler implements SyncHandler {

    private final GymExerciseOverrideService service;

    public GymExerciseOverrideSyncHandler(GymExerciseOverrideService service) {
        this.service = service;
    }

    @Override
    public String entity() {
        return GymExerciseOverrideService.ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.COMMUNITY;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() != SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        OverrideDto applied = service.apply(ownerId, null, operation.id(), operation.patchOrEmpty());
        return SyncOutcome.applied(applied.version(), applied.state(), List.of());
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return service.readable(ownerId, id).map(OverrideDto::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        service.snapshot(ownerId, sink);
    }
}
