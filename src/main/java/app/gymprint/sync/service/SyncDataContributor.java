package app.gymprint.sync.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.sync.repository.IdempotencyStore;
import app.gymprint.sync.repository.SyncChangeStore;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Technische Daten der Synchronisation im Datenvertrag (#48): Änderungsfolge und Idempotenzschlüssel. Sie enthalten
 * keine Inhalte und werden weder exportiert noch importiert, aber mit dem Konto gelöscht.
 */
@Component
class SyncDataContributor implements UserDataContributor {

    private final SyncChangeStore changes;
    private final IdempotencyStore idempotency;

    SyncDataContributor(SyncChangeStore changes, IdempotencyStore idempotency) {
        this.changes = changes;
        this.idempotency = idempotency;
    }

    @Override
    public int getOrder() {
        return UserDataOrder.SYNC;
    }

    @Override
    public String section() {
        return "sync";
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of();
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        // Nur Protokoll ohne Inhalte; die Daten selbst exportieren ihre Module
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        return new ImportResult(section(), 0, 0, 0);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        idempotency.deleteAllByOwnerId(ownerId);
        changes.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return 0;
    }
}
