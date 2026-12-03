package app.gymprint.gym.service.manufacturer;

import java.math.BigDecimal;
import java.util.List;

/**
 * Normierte Zwischenform eines Herstellermodells (ADR 0103, {@code docs/formate/hersteller-zwischenform.schema.json}).
 * Jeder {@link ManufacturerAdapter} liefert diese Form; Gewichte stehen immer in Kilogramm mit zwei Nachkommastellen.
 * {@code typeHint} und {@code exercises} bleiben Text des Herstellers, die Zuordnung geschieht erst im Abgleich.
 *
 * @param row Zeile in der Datei (ab 2, nach der Kopfzeile), nur für Fehlermeldungen in der Vorschau
 */
public record ManufacturerRecord(
    int row,
    String externalId,
    String articleNumber,
    String productLine,
    String modelName,
    String typeHint,
    String weightKind,
    BigDecimal weightMinKg,
    BigDecimal weightMaxKg,
    BigDecimal weightStepKg,
    List<String> adjustments,
    List<String> exercises,
    String status
) {
    public ManufacturerRecord {
        adjustments = List.copyOf(adjustments);
        exercises = List.copyOf(exercises);
    }
}
