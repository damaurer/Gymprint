package app.gymprint.ai.anonymization;

/**
 * Das Modell hat einen Platzhalter oder eine ID verwendet, die dieser Lauf nicht vergeben hat (#97). Führt nie zu einem
 * Datenzugriff: Werkzeuge melden das dem Modell als Fehler ({@link AnonymizedToolCallback}), strukturierte Ausgaben
 * verwirft der Aufrufer.
 */
public class UnknownReferenceException extends RuntimeException {

    private final String reference;

    UnknownReferenceException(String reference) {
        super("Unknown reference");
        this.reference = reference;
    }

    /** Der Platzhalter, wie ihn das Modell geschickt hat (ohne Bezug zu echten Daten). */
    public String reference() {
        return reference;
    }
}
