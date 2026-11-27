package app.gymprint.account.data;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Ersetzte IDs eines Imports (#94, docs/02 §3.9): Gehört eine UUID aus der Datei schon einer anderen Person oder ist
 * der Datensatz bei der Person unter einer anderen ID vorhanden (Dublette), meldet der Beitrag die neue ID hier.
 * Spätere Beiträge (Übungen vor Plänen vor Einheiten) lösen ihre Verweise darüber auf, damit ein importierter Plan auf
 * die importierte Übung zeigt und nie auf die einer anderen Person. Gilt für einen Importlauf.
 */
public final class ImportIds {

    private final Map<UUID, UUID> replaced = new HashMap<>();

    /**
     * Ersatz-ID für eine anderweitig vergebene ID aus der Datei: aus Person und ursprünglicher ID abgeleitet (UUID
     * Version 3), damit ein zweiter Import derselben Datei denselben Ersatz findet und nichts doppelt anlegt.
     */
    public static UUID replacement(UUID ownerId, UUID original) {
        return UUID.nameUUIDFromBytes(("gymprint/import/" + ownerId + "/" + original).getBytes(StandardCharsets.UTF_8));
    }

    /** {@code original} aus der Datei heißt bei der Person {@code actual}; gleiche IDs werden nicht vermerkt. */
    public void map(UUID original, UUID actual) {
        if (original != null && actual != null && !original.equals(actual)) {
            replaced.put(original, actual);
        }
    }

    /** ID bei der Person für einen Verweis aus der Datei; ohne Ersatz die ID selbst, {@code null} bleibt leer. */
    public UUID resolve(UUID original) {
        return original == null ? null : replaced.getOrDefault(original, original);
    }

    /** Wie {@link #resolve(UUID)} für Verweise als Text (Wire-Format); kein UUID-Text bleibt unverändert. */
    public Object resolveWire(Object value) {
        if (!(value instanceof String text)) {
            return value;
        }
        try {
            UUID id = UUID.fromString(text);
            UUID actual = resolve(id);
            return actual.equals(id) ? text : actual.toString();
        } catch (IllegalArgumentException e) {
            return value;
        }
    }
}
