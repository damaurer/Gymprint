package app.gymprint.importexport.service;

/**
 * Wünsche zum Import aus der Vorschau (#94, #95): Einstellungen übernehmen und die Einheit für Gewichte, deren Einheit
 * die Datei nicht nennt ({@code kg} oder {@code lb}; {@code null} = wie die Datei vermuten lässt). Gymprint-Sicherungen
 * speichern immer kg und brauchen die Einheit nicht.
 */
public record ImportOptions(boolean includeSettings, String weightUnit) {
    public ImportOptions {
        if (weightUnit != null && !weightUnit.equals("kg") && !weightUnit.equals("lb")) {
            throw ImportErrors.invalidOption();
        }
    }
}
