package app.gymprint.test;

import java.util.UUID;

/** Eindeutige Kennungen für Testdaten; jeder Test bekommt eigene, damit Tests sich nicht gegenseitig stören. */
public final class TestIds {

    private TestIds() {}

    /** Neue UUID, wie sie auch ein Client offline erzeugen würde. */
    public static UUID id() {
        return UUID.randomUUID();
    }

    /** Neuer Eigentümer (entspricht dem {@code sub} einer Anmeldung). */
    public static UUID owner() {
        return UUID.randomUUID();
    }
}
