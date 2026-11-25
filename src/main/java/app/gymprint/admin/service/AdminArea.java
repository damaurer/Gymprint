package app.gymprint.admin.service;

/**
 * Ein Bereich der Administration (#44). Jedes Modul meldet seinen Bereich als Bean an, sobald seine Aufgabe umgesetzt
 * ist; erst dann erscheint er im Client (Feature-Schalter je Bereich). {@link #openItems()} speist den gemeinsamen
 * Prüflisten-Zähler, z. B. offene Übungsvorschläge oder Meldungen.
 */
public interface AdminArea {
    /** Stabiler Schlüssel, den der Client kennt, z. B. {@code operations}, {@code users}, {@code review}. */
    String key();

    /** Offene Punkte, die eine Person aus der Administration bearbeiten muss; 0, wenn der Bereich keine kennt. */
    default long openItems() {
        return 0;
    }
}
