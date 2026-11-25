package app.gymprint.sync.service;

import java.util.List;
import java.util.Map;

/**
 * Was ein {@link SyncHandler} mit einer Operation gemacht hat; {@link SyncService} ergänzt Schlüssel, Entität und ID.
 *
 * @param status {@link SyncStatus#APPLIED}, {@link SyncStatus#CONFLICT} oder {@link SyncStatus#DISCARDED}
 * @param version Version nach der Operation, bei Löschen leer
 * @param server Stand auf dem Server nach der Operation (bei Konflikt der unveränderte Stand), bei Löschen leer
 * @param discardedFields Felder, die wegen eines jüngeren Stands auf dem Server nicht übernommen wurden
 */
public record SyncOutcome(SyncStatus status, Long version, Map<String, Object> server, List<String> discardedFields) {
    public static SyncOutcome applied(long version, Map<String, Object> server, List<String> discardedFields) {
        return new SyncOutcome(SyncStatus.APPLIED, version, server, List.copyOf(discardedFields));
    }

    public static SyncOutcome deleted() {
        return new SyncOutcome(SyncStatus.APPLIED, null, null, List.of());
    }

    public static SyncOutcome conflict(long version, Map<String, Object> server) {
        return new SyncOutcome(SyncStatus.CONFLICT, version, server, List.of());
    }
}
