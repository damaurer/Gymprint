package app.gymprint.sync.service;

import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;

/**
 * Anbindung einer Entität an die Synchronisation (#48, ADR 0023). Fachmodule liefern je Entität einen Handler als
 * Bean; die Offline-Logik (Idempotenz, Reihenfolge, Transaktionen, Änderungsfolge, Löschen gewinnt) liegt einmal in
 * {@link SyncService}. Für Entitäten mit Eigentümer gibt es die Vorlage {@link EntitySyncHandler}.
 *
 * <p>Ein Handler arbeitet immer nur mit den Daten von {@code ownerId}. Fremde und unbekannte IDs ergeben
 * {@link app.gymprint.web.rest.errors.NotFoundException}, fachliche Fehler eine
 * {@link app.gymprint.web.rest.errors.GymprintException}. Jede Änderung meldet er über {@link SyncChangeRecorder}.
 */
public interface SyncHandler {
    /** Name in der Warteschlange und in der Änderungsfolge, klein mit Bindestrich, z. B. {@code exercise-setting}. */
    String entity();

    ConflictRule conflictRule();

    /** Wendet die Operation an; läuft in einer eigenen Transaktion. */
    SyncOutcome apply(UUID ownerId, SyncOperation operation);

    /** Aktueller Stand eines Objekts für {@code changes}; leer, wenn es nicht (mehr) existiert. */
    Optional<Map<String, Object>> read(UUID ownerId, UUID id);

    /**
     * Aktueller Stand mehrerer Objekte für eine Seite von {@code changes} (#257); IDs ohne Objekt fehlen im Ergebnis.
     * Standard: einzeln über {@link #read}. Entitäten mit vielen Änderungen je Seite (Einheiten, Wochenwerte) lesen
     * gebündelt, damit die Zahl der Abfragen nicht mit der Zahl der Zeilen wächst.
     */
    default Map<UUID, Map<String, Object>> readAll(UUID ownerId, Collection<UUID> ids) {
        Map<UUID, Map<String, Object>> result = new LinkedHashMap<>();
        for (UUID id : ids) {
            read(ownerId, id).ifPresent(state -> result.put(id, state));
        }
        return result;
    }

    /** Alle Objekte der Person für die Erstbefüllung, eines nach dem anderen. */
    void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink);
}
