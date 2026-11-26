package app.gymprint.event;

import java.time.Clock;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import tools.jackson.databind.json.JsonMapper;

/**
 * Meldet Domänenereignisse (#64, ADR 0038). Das Ereignis wird in derselben Transaktion wie die Änderung in die
 * Outbox geschrieben: Rollt sie zurück, gibt es das Ereignis nicht. Nach dem Commit stellt {@link OutboxDispatcher}
 * es sofort zu; scheitert das oder endet der Prozess vorher, holt der regelmäßige Lauf es nach.
 */
@Component
public class DomainEvents {

    private final OutboxStore store;
    private final OutboxDispatcher dispatcher;
    private final JsonMapper json;
    private final Clock clock;

    DomainEvents(OutboxStore store, OutboxDispatcher dispatcher, JsonMapper json, Clock clock) {
        this.store = store;
        this.dispatcher = dispatcher;
        this.json = json;
        this.clock = clock;
    }

    /**
     * Schreibt das Ereignis in die Outbox der laufenden Transaktion.
     *
     * @throws IllegalStateException ohne schreibende Transaktion
     */
    public void publish(DomainEvent event) {
        if (!TransactionSynchronizationManager.isActualTransactionActive() || TransactionSynchronizationManager.isCurrentTransactionReadOnly()) {
            throw new IllegalStateException("Domänenereignisse nur in einer schreibenden Transaktion");
        }
        UUID id = UUID.randomUUID();
        store.insert(id, event.ownerId(), event.getClass().getName(), json.writeValueAsString(event), clock.instant());
        pending().add(id);
    }

    @SuppressWarnings("unchecked")
    private List<UUID> pending() {
        Object existing = TransactionSynchronizationManager.getResource(this);
        if (existing != null) {
            return (List<UUID>) existing;
        }
        List<UUID> ids = new ArrayList<>();
        TransactionSynchronizationManager.bindResource(this, ids);
        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    // Nach dem Commit, in eigenen Transaktionen; Fehler fängt der Dispatcher selbst
                    dispatcher.deliverAll(List.copyOf(ids));
                }

                // Wie SyncChangeRecorder: Eine innere Transaktion (REQUIRES_NEW) sammelt ihre Ereignisse getrennt
                @Override
                public void suspend() {
                    TransactionSynchronizationManager.unbindResourceIfPossible(DomainEvents.this);
                }

                @Override
                public void resume() {
                    TransactionSynchronizationManager.bindResource(DomainEvents.this, ids);
                }

                @Override
                public void afterCompletion(int status) {
                    TransactionSynchronizationManager.unbindResourceIfPossible(DomainEvents.this);
                }
            }
        );
        return ids;
    }
}
