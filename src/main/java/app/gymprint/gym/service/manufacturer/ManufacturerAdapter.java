package app.gymprint.gym.service.manufacturer;

import java.util.List;
import java.util.Map;

/**
 * Übersetzt das Format einer Herstellerquelle in die normierte Zwischenform (docs/02 §3.7.12, ADR 0103). Heute gibt es
 * nur den Datei-Adapter ({@link FileManufacturerAdapter}: CSV und xlsx mit Spaltenzuordnung je Quelle); Schnittstellen-
 * Adapter kommen erst mit einer Zusage und einem eigenen ADR.
 *
 * <p>Ein Adapter behandelt alles als Text, weist präparierte Inhalte ab und wirft nur bei einer unlesbaren Datei als
 * Ganzes ({@link ManufacturerFileException}); einzelne fehlerhafte Zeilen landen in {@link Result#errors()}.
 */
public interface ManufacturerAdapter {

    /** Name in {@code manufacturer_source.adapter}. */
    String id();

    /**
     * Liest den Inhalt mit der Spaltenzuordnung der Quelle (Zielspalte der Vorlage → Spaltenname in der Datei; fehlt
     * eine Zielspalte, gilt ihr Name aus der Vorlage).
     */
    Result read(byte[] content, Map<String, String> columnMapping);

    /** Fehler einer Zeile; {@code reason} ist ein fester Schlüssel, nie Inhalt der Zeile (TNFA-05 sinngemäß). */
    record RowError(int row, String reason) {}

    record Result(List<ManufacturerRecord> records, List<RowError> errors) {
        public Result {
            records = List.copyOf(records);
            errors = List.copyOf(errors);
        }
    }
}
