package app.gymprint.workout;

import app.gymprint.event.DomainEvent;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import org.springframework.context.ApplicationEvent;
import org.springframework.context.ApplicationListener;
import org.springframework.context.PayloadApplicationEvent;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/**
 * Zählt zugestellte Domänenereignisse einer Person wie ein echter Listener mit Datenbankwirkung: Ein Ereignis zählt
 * erst, wenn die Transaktion der Zustellung committet. Wird zur Laufzeit am Kontext angemeldet, damit die Tests den
 * gemeinsamen Spring-Kontext behalten.
 */
final class EventRecorder implements ApplicationListener<ApplicationEvent> {

    private final UUID ownerId;
    private final List<DomainEvent> delivered = new CopyOnWriteArrayList<>();
    private volatile Class<?> failOnce;

    EventRecorder(UUID ownerId) {
        this.ownerId = ownerId;
    }

    /** Die nächste Zustellung dieses Typs scheitert (Listener wirft), danach wieder normal. */
    void failOnce(Class<? extends DomainEvent> type) {
        this.failOnce = type;
    }

    @Override
    public void onApplicationEvent(ApplicationEvent event) {
        if (!(event instanceof PayloadApplicationEvent<?> wrapped) || !(wrapped.getPayload() instanceof DomainEvent payload)) {
            return;
        }
        if (!ownerId.equals(payload.ownerId())) {
            return;
        }
        if (payload.getClass().equals(failOnce)) {
            failOnce = null;
            throw new IllegalStateException("Listener gescheitert (Test)");
        }
        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    delivered.add(payload);
                }
            }
        );
    }

    @SuppressWarnings("unchecked")
    <T extends DomainEvent> List<T> of(Class<T> type) {
        return delivered.stream().filter(type::isInstance).map(event -> (T) event).toList();
    }

    List<DomainEvent> all() {
        return List.copyOf(delivered);
    }
}
