package app.gymprint.workout.event;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

/**
 * Eine neue Bestleistung mit den Angaben, die der Kontrahenten-Modus für seine Regeln braucht (#118, FR-33). Nur Werte
 * zu Übungen, nie Ende oder Dauer eines Trainings (FA-RIVAL-10).
 *
 * @param setId Satz, der die Bestleistung erreicht hat (Bezug für Idempotenz)
 * @param exerciseName Momentaufnahme des Namens aus dem Training, für eigene Übungen
 * @param kind Art wie in {@link PersonalRecordAchieved}
 * @param reps Wiederholungen beim schwersten Gewicht, Meter beim Tempo, Sekunden beim AMRAP; sonst {@code null}
 * @param previousValue bisheriger Bestwert, den die Leistung übertrifft (für die Plausibilität)
 * @param priorSessions Zahl früherer Einheiten mit dieser Übung
 * @param achievedAt Abschluss des Satzes; {@code null}, wenn unbekannt
 */
public record RecordDetail(
    UUID setId,
    UUID exerciseId,
    String exerciseName,
    String kind,
    Integer reps,
    BigDecimal value,
    String unit,
    BigDecimal previousValue,
    Integer priorSessions,
    Instant achievedAt
) {}
