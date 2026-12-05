package app.gymprint.workout.domain;

import java.math.BigDecimal;

/**
 * Kennzahlen einer Einheit, vom Server berechnet nach den gemeinsamen Regeln von Client und Server
 * ({@code WorkoutMetrics}, #67).
 *
 * @param durationSeconds Ende minus Start
 * @param activeSeconds Summe der Satzzeiten (FR-28)
 * @param pauseSeconds Dauer minus aktive Zeit
 * @param setCount alle protokollierten Sätze
 * @param volumeKg Gewicht mal Wiederholungen bei Wiederholungen mit Gewicht, ohne Aufwärmsätze (FR-25)
 * @param workSeconds Arbeitszeit bei Halten, Intervall, Ausdauer, Gewicht und Strecke
 * @param distanceMeters Summe der Distanzen
 * @param planFulfillmentPercent Planerfüllung (FR-29), {@code null} ohne geplante Sätze
 * @param personalRecordCount neue Bestleistungen der Einheit
 */
public record SessionTotals(
    int durationSeconds,
    int activeSeconds,
    int pauseSeconds,
    int setCount,
    BigDecimal volumeKg,
    int workSeconds,
    BigDecimal distanceMeters,
    Integer planFulfillmentPercent,
    int personalRecordCount
) {}
