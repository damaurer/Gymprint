package app.gymprint.plan.service;

import java.math.BigDecimal;

/**
 * Satzvorlage in kanonischer Form (#58): Zahlen gerundet wie in der Datenbank, normierte Werte als Text. Gleiche
 * Inhalte ergeben gleiche Objekte; darauf beruht die Drei-Wege-Zusammenführung ({@link PlanMerge}).
 */
public record SetTemplateData(
    BigDecimal weightKg,
    Integer reps,
    Integer durationSeconds,
    BigDecimal distanceMeters,
    Integer rounds,
    BigDecimal intensityValue,
    String intensityUnit,
    String side,
    Integer restSeconds
) {}
