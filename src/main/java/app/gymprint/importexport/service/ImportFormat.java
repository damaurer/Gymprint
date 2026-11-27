package app.gymprint.importexport.service;

import app.gymprint.account.data.UserDataReader;
import java.nio.file.Path;
import java.util.function.Function;

/**
 * Ein Dateiformat, das sich importieren lässt (#94, ADR 0067). Der Importdienst erkennt das Format an den Kopfdaten
 * ({@link #matches}); das passende Format liefert je Abschnitt eine Quelle für die
 * {@link app.gymprint.account.data.UserDataContributor}. Gymprint-Sicherung: {@link GymprintExportFormat}; der
 * LOCALlift-Umzug (#95) ergänzt einen Adapter, der seine Datei auf dieselben Abschnitte abbildet.
 */
public interface ImportFormat {
    /** Kennung für Antwort und Kennzahlen, z. B. {@code gymprint}. */
    String id();

    boolean matches(ImportHead head);

    /**
     * Prüft die ganze Datei (Aufbau, Version, Grenzen) und liefert die Quelle je Abschnitt; wirft bei ungültigen
     * Dateien eine Ausnahme aus {@link ImportErrors}. Die Datei bleibt bis zum Ende des Imports liegen.
     */
    Function<String, UserDataReader> open(Path file, ImportProperties limits);
}
