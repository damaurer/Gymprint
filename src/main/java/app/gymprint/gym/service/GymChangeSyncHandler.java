package app.gymprint.gym.service;

import app.gymprint.gym.service.GymChangeService.GymChangeDto;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Änderungsverlauf in der Synchronisation (#88, ADR 0061): Einträge der Gyms im Bereich {@code gym:<id>}, gespiegelt für
 * die Gyms aus {@link GymMirror} (die jüngsten {@link GymChangeService#MIRROR_PER_GYM} je Gym), damit der Verlauf
 * offline lesbar ist. Aus der Warteschlange kommt nur das Rückgängig als {@code op: community} mit
 * {@code action: revert} (ID = Eintrag), in Eingangsreihenfolge. Hat sich der Wert seither geändert, ist das ein
 * {@code CONFLICT}: {@code server} ist der Eintrag mit {@code later} (Änderungen dazwischen); „trotzdem“ sendet
 * {@code force: true}. Schon zurückgenommen gilt als erledigt.
 */
@Component
public class GymChangeSyncHandler implements SyncHandler {

    static final Set<String> FIELDS = Set.of("action", "force");

    private final GymChangeService history;
    private final GymChangeReverts reverts;

    public GymChangeSyncHandler(GymChangeService history, GymChangeReverts reverts) {
        this.history = history;
        this.reverts = reverts;
    }

    @Override
    public String entity() {
        return GymChangeService.ENTITY;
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
        Map<String, Object> patch = operation.patchOrEmpty();
        for (String field : patch.keySet()) {
            if (!FIELDS.contains(field)) {
                throw SyncErrors.unknownField();
            }
        }
        if (!"revert".equals(patch.get("action"))) {
            throw GymErrors.invalid();
        }
        GymChangeDto current = history.readable(ownerId, operation.id()).orElseThrow(NotFoundException::new);
        if (current.undone()) {
            // Jemand war schneller (oder die Quittung ging verloren): der alte Wert steht schon
            return SyncOutcome.applied(current.version(), current.state(), List.of());
        }
        GymChangeReverts.Outcome outcome = reverts.revert(ownerId, operation.id(), Boolean.TRUE.equals(patch.get("force")));
        if (outcome.conflict()) {
            Map<String, Object> server = new LinkedHashMap<>(outcome.change().state());
            server.put("later", outcome.later().stream().map(GymChangeDto::state).toList());
            return SyncOutcome.conflict(outcome.change().version(), server);
        }
        return SyncOutcome.applied(outcome.change().version(), outcome.change().state(), List.of());
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return history.readable(ownerId, id).map(GymChangeDto::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        history.snapshot(ownerId, sink);
    }
}
