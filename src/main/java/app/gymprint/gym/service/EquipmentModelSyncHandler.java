package app.gymprint.gym.service;

import app.gymprint.gym.service.EquipmentDtos.ModelChangeDto;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Gerätedatensätze in der Warteschlange (#83, ADR 0056): Erfassen offline mit der vom Gerät vergebenen ID und Ergänzen,
 * beides als Gemeinschaftsoperation ({@code op: community}, Felder wie {@code POST /api/equipment-models}). Gespiegelt
 * werden Datensätze nicht eigens: Ihr Stand steckt in jedem Gym-Gerät ({@code gym-equipment}); die Erstbefüllung ist
 * deshalb leer.
 */
@Component
public class EquipmentModelSyncHandler implements SyncHandler {

    private final EquipmentModelService service;

    public EquipmentModelSyncHandler(EquipmentModelService service) {
        this.service = service;
    }

    @Override
    public String entity() {
        return EquipmentModelService.ENTITY;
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
        ModelChangeDto changed = service.apply(ownerId, operation.id(), operation.patchOrEmpty());
        Map<String, Object> state = changed.model().state();
        state.put("proposedExerciseIds", changed.proposedExerciseIds());
        return SyncOutcome.applied(changed.model().version(), state, List.of());
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        try {
            return Optional.of(service.get(id).state());
        } catch (NotFoundException missing) {
            return Optional.empty();
        }
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        // Datensätze stecken im Stand der Gym-Geräte
    }
}
