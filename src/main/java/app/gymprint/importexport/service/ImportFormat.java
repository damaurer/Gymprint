package app.gymprint.importexport.service;

import java.nio.file.Path;

/**
 * Ein Dateiformat, das sich importieren lässt (#94, ADR 0067). Der Importdienst erkennt das Format an den Kopfdaten
 * ({@link #matches}); das passende Format liefert je Abschnitt eine Quelle für die
 * {@link app.gymprint.account.data.UserDataContributor}. Gymprint-Sicherung: {@link GymprintExportFormat}; LOCALlift-Sicherung
 * (#95): {@link LocalliftBackupFormat}, das seine Datei auf dieselben Abschnitte abbildet.
 */
public interface ImportFormat {
    /** Kennung für Antwort und Kennzahlen, z. B. {@code gymprint}. */
    String id();

    boolean matches(ImportHead head);

    /**
     * Prüft die ganze Datei (Aufbau, Version, Grenzen) und liefert die Quelle je Abschnitt samt Angaben zur Datei für
     * die Vorschau; wirft bei ungültigen Dateien eine Ausnahme aus {@link ImportErrors}. Die Datei bleibt bis zum Ende
     * des Imports liegen. {@code options} enthält die Antworten aus der Vorschau (z. B. die Gewichtseinheit, #95).
     */
    ImportSource open(Path file, ImportProperties limits, ImportOptions options);
}
