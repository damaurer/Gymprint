package app.gymprint.event;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Ereignisse der Person in der Outbox (#64): technische Daten ohne eigenen Inhalt, weder exportiert noch importiert,
 * aber mit dem Konto gelöscht, auch noch nicht zugestellte.
 */
@Component
class EventDataContributor implements UserDataContributor {

    private final OutboxStore store;

    EventDataContributor(OutboxStore store) {
        this.store = store;
    }

    @Override
    public int getOrder() {
        return UserDataOrder.EVENTS;
    }

    @Override
    public String section() {
        return "events";
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of();
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        // Nur Verweise; die Daten selbst exportieren ihre Module
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        return ImportResult.empty(section());
    }

    @Override
    public void deleteAll(UUID ownerId) {
        store.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return 0;
    }
}
