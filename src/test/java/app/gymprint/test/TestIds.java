package app.gymprint.test;

import java.util.UUID;

/** Eindeutige Kennungen für Testdaten; jeder Test bekommt eigene, damit Tests sich nicht gegenseitig stören. */
public final class TestIds {

    private TestIds() {}

    /** Neue UUID, wie sie auch ein Client offline erzeugen würde. */
    public static UUID id() {
        return UUID.randomUUID();
    }

    /**
     * Neue Eigentümer-ID ohne Profil, nur wo kein Fremdschlüssel greift (z. B. Abfragen mit fremder ID). Für Daten,
     * die gespeichert werden, {@link AbstractRepositoryIT#newOwner()} verwenden.
     */
    public static UUID owner() {
        return UUID.randomUUID();
    }
}
