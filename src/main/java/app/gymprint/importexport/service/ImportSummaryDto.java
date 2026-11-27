package app.gymprint.importexport.service;

import app.gymprint.account.data.ImportResult;
import java.util.List;

/**
 * Vorschau bzw. Ergebnis eines Imports (#94, FA-SET-07). {@code applied}: übernommen (sonst Probelauf). Kennzahlen
 * für die Vorschau-Karte: Pläne, Einheiten, eigene Übungen, Ernährungstage und alles Übrige; {@code consents} zählt
 * die Einwilligungen in der Datei, die nie übernommen werden (ebenso Kontrahenten-Verbindungen, die eine Sicherung
 * nicht enthält). {@code settingsInFile} sagt, ob die Datei Einstellungen enthält, {@code settingsApplicable}, ob sie
 * übernommen würden (nur, wenn die Person noch keine hat); übernommen nur mit {@code settingsIncluded}. {@code sections} listet alle Abschnitte einzeln.
 */
public record ImportSummaryDto(
    String format,
    boolean applied,
    boolean settingsInFile,
    boolean settingsApplicable,
    boolean settingsIncluded,
    Count plans,
    Count workouts,
    Count exercises,
    Count nutritionDays,
    Count other,
    long consents,
    List<SectionDto> sections
) {
    /** Neu übernommen, schon vorhanden und Konflikte (vorhandener Stand bleibt, ungültige Datensätze). */
    public record Count(long created, long existing, long conflicts) {
        static final Count NONE = new Count(0, 0, 0);

        static Count of(ImportResult result) {
            return new Count(result.created(), result.existing(), result.conflicts());
        }

        Count plus(Count other) {
            return new Count(created + other.created, existing + other.existing, conflicts + other.conflicts);
        }

        Count minus(Count other) {
            return new Count(created - other.created, existing - other.existing, conflicts - other.conflicts);
        }
    }

    public record SectionDto(String section, long created, long existing, long conflicts) {}
}
