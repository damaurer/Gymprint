package app.gymprint.rival.service;

import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncStatus;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Stummschalten über die Warteschlange (#120, FA-RIVAL-17): ID ist die andere Person, das einzige Feld {@code muted}.
 * {@code CREATE} (Gerät ohne Eintrag im Spiegel) und {@code UPDATE} setzen sie; die Einträge entstehen und verschwinden
 * mit der Verbindung. Die neueste Operation gewinnt. Ist die
 * Verbindung inzwischen beendet oder blockiert, wird die Operation verworfen, statt die Warteschlange zu blockieren.
 */
@Component
public class RivalMuteSyncHandler implements SyncHandler {

    private final RivalContactService contacts;

    RivalMuteSyncHandler(RivalContactService contacts) {
        this.contacts = contacts;
    }

    @Override
    public String entity() {
        return RivalContactService.MUTE_ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() != SyncOperationType.UPDATE && operation.op() != SyncOperationType.CREATE) {
            throw SyncErrors.operationNotAllowed();
        }
        Map<String, Object> patch = operation.patchOrEmpty();
        if (!patch.keySet().equals(Set.of("muted")) || !(patch.get("muted") instanceof Boolean muted)) {
            throw SyncErrors.unknownField();
        }
        if (!contacts.connected(ownerId, operation.id())) {
            // Vorher prüfen statt 404 zu fangen: eine Ausnahme aus dem Dienst setzte die Transaktion auf Rollback
            return new SyncOutcome(SyncStatus.DISCARDED, null, null, List.of());
        }
        Map<String, Object> state = contacts.mute(ownerId, operation.id(), muted);
        return SyncOutcome.applied(((Number) state.get("version")).longValue(), state, List.of());
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return contacts.muteState(ownerId, id);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        contacts.muteStates(ownerId).forEach(sink);
    }
}
