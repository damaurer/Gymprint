package app.gymprint.admin.service;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

/**
 * Ein Abschnitt der Kennzahlenseite (#103, FA-ADM-05, docs/07 12.6). Jedes Modul meldet seine Kennzahlen als Bean;
 * Programme (#110) und Kontrahenten (#121) hängen sich später so an. Nur Summen je Tag oder über einen Zeitraum, nie
 * eine Aufschlüsselung nach Person, nie ein Inhalt.
 */
public interface KpiSource {
    /** Abschnitt für die Tage {@code from} bis {@code to} (UTC, beide eingeschlossen; {@code to} ist heute). */
    Section section(LocalDate from, LocalDate to);

    /** Reihenfolge auf der Seite, kleiner zuerst. */
    default int order() {
        return 100;
    }

    /** Einheit eines Werts; der Client formatiert danach. */
    enum Unit {
        COUNT,
        PERCENT,
        MILLISECONDS;

        /** Wert in der API: klein. */
        public String wire() {
            return name().toLowerCase(java.util.Locale.ROOT);
        }
    }

    /** Abschnitt mit stabilem Schlüssel (Texte im Client unter {@code admin.kpis.<key>}). */
    record Section(String key, List<Tile> tiles, List<Series> series) {}

    /** Kachel; {@code value} {@code null}, wenn es (noch) keine Werte gibt. */
    record Tile(String key, Double value, Unit unit) {}

    /** Verlauf je Tag, lückenlos von {@code from} bis {@code to}. */
    record Series(String key, Unit unit, List<Point> points) {
        /** Reihe mit einem Wert je Tag aus {@code value} (darf {@code null} liefern). */
        public static Series daily(String key, Unit unit, LocalDate from, LocalDate to, Function<LocalDate, Double> value) {
            List<Point> points = new ArrayList<>();
            for (LocalDate day = from; !day.isAfter(to); day = day.plusDays(1)) {
                points.add(new Point(day, value.apply(day)));
            }
            return new Series(key, unit, List.copyOf(points));
        }
    }

    record Point(LocalDate day, Double value) {}

    /** Anteil in Prozent mit einer Nachkommastelle; {@code null} ohne Grundgesamtheit. */
    static Double percent(long part, long total) {
        return total <= 0 ? null : Math.round(part * 1000.0 / total) / 10.0;
    }
}
