package app.gymprint.gym.service.manufacturer;

/**
 * Die Datei einer Quelle ist als Ganzes nicht lesbar (zu groß, kein CSV oder xlsx, externe Entitäten, Zip-Bombe,
 * Pflichtspalte fehlt). {@code reason} ist ein fester Schlüssel für Lauf und Vorschau, nie Inhalt der Datei.
 */
public class ManufacturerFileException extends RuntimeException {

    private final String reason;

    public ManufacturerFileException(String reason) {
        super(reason, null, false, false);
        this.reason = reason;
    }

    public String reason() {
        return reason;
    }
}
