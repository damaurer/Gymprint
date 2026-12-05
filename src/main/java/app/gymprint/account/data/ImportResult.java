package app.gymprint.account.data;

import java.util.Map;

/**
 * Ergebnis eines Abschnitts beim Import (#94): neu übernommen, schon vorhanden (gleiche ID, gleicher Inhalt oder
 * Dublette) und Konflikte (gleiche ID, anderer Inhalt, oder ungültig; der vorhandene Stand bleibt). {@code types}
 * zählt einzelne Typen für die Vorschau nach (z. B. Ernährungstage im Abschnitt {@code nutrition}); meist leer.
 */
public record ImportResult(String section, long created, long existing, long conflicts, Map<String, ImportResult> types) {
    public ImportResult {
        types = types == null ? Map.of() : Map.copyOf(types);
    }

    public ImportResult(String section, long created, long existing, long conflicts) {
        this(section, created, existing, conflicts, Map.of());
    }

    public static ImportResult empty(String section) {
        return new ImportResult(section, 0, 0, 0);
    }

    /** Ergebnis eines Typs; ohne eigene Zählung leer. */
    public ImportResult type(String type) {
        return types.getOrDefault(type, empty(type));
    }

    /** Nur die Zahlen, ohne Typen (für Vergleiche in Tests). */
    public ImportResult totals() {
        return new ImportResult(section, created, existing, conflicts);
    }
}
