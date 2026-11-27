package app.gymprint.sync.service;

import app.gymprint.sync.repository.SyncChangeStore;
import java.time.Clock;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/**
 * Schreibt Änderungen in die Änderungsfolge, in derselben Transaktion wie die Änderung selbst (#48, ADR 0023). Jede
 * Änderung an synchronisierten Daten meldet sich hier, auch solche, die nicht über die Warteschlange kommen (Agent,
 * nächtliche Berechnung, Import).
 *
 * <p>Folge-Nummern werden erst unmittelbar vor dem Commit vergeben, unter einer Sperre je Person, die bis zum Commit
 * hält. Damit kann eine kleinere Nummer nicht später sichtbar werden als eine größere: {@code changes} liefert
 * lückenlos, ohne dass ein Gerät Änderungen überspringt.
 */
@Component
public class SyncChangeRecorder {

    private final SyncChangeStore store;
    private final Clock clock;

    public SyncChangeRecorder(SyncChangeStore store, Clock clock) {
        this.store = store;
        this.clock = clock;
    }

    /**
     * Merkt eine Änderung für den Commit der laufenden Transaktion vor.
     *
     * @throws IllegalStateException ohne laufende Transaktion
     */
    public void record(UUID ownerId, String entity, UUID entityId, SyncChangeKind kind, long version) {
        java.util.Objects.requireNonNull(ownerId, "ownerId");
        requireWritingTransaction();
        pending().add(new SyncChangeStore.Pending(ownerId, null, entity, entityId, kind.name(), version, clock.instant()));
    }

    /**
     * Merkt eine Änderung an gemeinsamen Daten vor, die keiner Person gehören (#80, ADR 0053): Sie geht an alle Geräte,
     * die den Bereich {@code scope} spiegeln (z. B. {@code gym:<id>}, {@link SyncScopeProvider}).
     *
     * @throws IllegalStateException ohne laufende Transaktion
     */
    public void recordScoped(String scope, String entity, UUID entityId, SyncChangeKind kind, long version) {
        java.util.Objects.requireNonNull(scope, "scope");
        requireWritingTransaction();
        pending().add(new SyncChangeStore.Pending(null, scope, entity, entityId, kind.name(), version, clock.instant()));
    }

    private static void requireWritingTransaction() {
        if (!TransactionSynchronizationManager.isActualTransactionActive() || TransactionSynchronizationManager.isCurrentTransactionReadOnly()) {
            throw new IllegalStateException("Änderungen an synchronisierten Daten nur in einer schreibenden Transaktion");
        }
    }

    @SuppressWarnings("unchecked")
    private List<SyncChangeStore.Pending> pending() {
        Object existing = TransactionSynchronizationManager.getResource(this);
        if (existing != null) {
            return (List<SyncChangeStore.Pending>) existing;
        }
        List<SyncChangeStore.Pending> rows = new ArrayList<>();
        TransactionSynchronizationManager.bindResource(this, rows);
        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void beforeCommit(boolean readOnly) {
                    writeAll(rows);
                }

                // Eine innere Transaktion (REQUIRES_NEW) setzt die äußere aus; ohne Lösen sammelte sie ihre
                // Änderungen in der Liste der äußeren und schriebe sie erst mit deren Commit (oder nie)
                @Override
                public void suspend() {
                    TransactionSynchronizationManager.unbindResourceIfPossible(SyncChangeRecorder.this);
                }

                @Override
                public void resume() {
                    TransactionSynchronizationManager.bindResource(SyncChangeRecorder.this, rows);
                }

                @Override
                public void afterCompletion(int status) {
                    TransactionSynchronizationManager.unbindResourceIfPossible(SyncChangeRecorder.this);
                }
            }
        );
        return rows;
    }

    private void writeAll(List<SyncChangeStore.Pending> rows) {
        if (rows.isEmpty()) {
            return;
        }
        // Sperren in fester Reihenfolge, damit sich zwei Transaktionen mit mehreren Personen nicht gegenseitig blockieren
        rows.stream().map(SyncChangeStore.Pending::ownerId).filter(java.util.Objects::nonNull).distinct().sorted(Comparator.naturalOrder()).forEach(store::lockOwner);
        // Bereiche immer nach den Personen, mit einer gemeinsamen Sperre
        if (rows.stream().anyMatch(row -> row.scope() != null)) {
            store.lockScopes();
        }
        store.insert(rows);
    }
}
