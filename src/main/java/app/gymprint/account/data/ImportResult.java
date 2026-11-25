package app.gymprint.account.data;

/**
 * Ergebnis eines Abschnitts beim Import (#94): neu übernommen, schon vorhanden (gleiche ID, gleicher Inhalt) und
 * Konflikte (gleiche ID, anderer Inhalt; der vorhandene Stand bleibt).
 */
public record ImportResult(String section, long created, long existing, long conflicts) {
    public static ImportResult empty(String section) {
        return new ImportResult(section, 0, 0, 0);
    }
}
