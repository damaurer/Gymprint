package app.gymprint.workout.domain;

import java.math.BigDecimal;

/**
 * Kennzahlen einer Einheit, vom Server berechnet (#64; die vollständigen Regeln mit gemeinsamen Fällen für Client und
 * Server folgen in #67).
 *
 * @param durationSeconds Ende minus Start
 * @param activeSeconds Summe der Satzzeiten (FR-28)
 * @param pauseSeconds Dauer minus aktive Zeit
 * @param setCount alle protokollierten Sätze
 * @param volumeKg Gewicht mal Wiederholungen bei Wiederholungen mit Gewicht, ohne Aufwärmsätze (FR-25)
 * @param workSeconds Arbeitszeit bei Halten, Intervall, Ausdauer, Gewicht und Strecke
 * @param distanceMeters Summe der Distanzen
 * @param personalRecordCount neue Bestleistungen beim Abschluss
 */
public record SessionTotals(
    int durationSeconds,
    int activeSeconds,
    int pauseSeconds,
    int setCount,
    BigDecimal volumeKg,
    int workSeconds,
    BigDecimal distanceMeters,
    int personalRecordCount
) {}
