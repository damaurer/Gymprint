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
 * Reaktionen über die Warteschlange (#119, docs/02 §3.6, §3.8a): offline gewählt im Reaktionsblatt oder aus der
 * Benachrichtigung (Service Worker). Die ID ist die der Mitteilung, je Person gibt es höchstens eine Reaktion darauf.
 * {@code CREATE} und {@code UPDATE} setzen die Reaktion ({@code templateId}), {@code DELETE} nimmt sie zurück; die
 * neueste Operation gewinnt, eine Basisversion braucht es nicht.
 *
 * <p>Ist die Mitteilung nicht mehr lesbar (Verbindung beendet, gelöscht, nie zugestellt), wird die Operation verworfen,
 * statt die Warteschlange zu blockieren; die Grenze je Stunde lehnt ab, der Client sendet später erneut.
 */
@Component
public class RivalReactionSyncHandler implements SyncHandler {

    private final RivalReactionService reactions;

    RivalReactionSyncHandler(RivalReactionService reactions) {
        this.reactions = reactions;
    }

    @Override
    public String entity() {
        return RivalReactionService.ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() != SyncOperationType.CREATE && operation.op() != SyncOperationType.UPDATE && operation.op() != SyncOperationType.DELETE) {
            throw SyncErrors.operationNotAllowed();
        }
        if (!reactions.reactable(ownerId, operation.id())) {
            // Vorher prüfen statt 404 zu fangen: eine Ausnahme aus dem Dienst setzte die Transaktion auf Rollback
            return new SyncOutcome(SyncStatus.DISCARDED, null, null, List.of());
        }
        if (operation.op() == SyncOperationType.DELETE) {
            reactions.withdraw(ownerId, operation.id());
            return SyncOutcome.deleted();
        }
        Map<String, Object> patch = operation.patchOrEmpty();
        if (!patch.keySet().equals(Set.of("templateId"))) {
            throw SyncErrors.unknownField();
        }
        RivalReactionService.ReactionDto saved = reactions.react(ownerId, operation.id(), uuid(patch.get("templateId")));
        return SyncOutcome.applied(saved.version(), RivalReactionService.state(saved), List.of());
    }

    private static UUID uuid(Object value) {
        try {
            return value instanceof String text ? UUID.fromString(text) : null;
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return reactions.own(ownerId, id).map(RivalReactionService::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        reactions.own(ownerId).forEach(reaction -> sink.accept(RivalReactionService.state(reaction)));
    }
}
