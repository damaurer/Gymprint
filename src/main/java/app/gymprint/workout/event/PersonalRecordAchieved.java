package app.gymprint.workout.event;

import app.gymprint.event.DomainEvent;
import java.math.BigDecimal;
import java.util.UUID;

/**
 * Beim Abschluss einer Einheit wurde ein bisheriger Bestwert übertroffen (FA-RES-04, Regeln in {@code WorkoutMetrics},
 * #67). Nicht bei Korrekturen, Import oder Zusammenführen.
 *
 * @param kind Art: {@code heaviest_weight}, {@code estimated_max}, {@code most_reps}, {@code longest_hold},
 *     {@code longest_distance}, {@code fastest_pace}, {@code most_rounds}, {@code amrap_rounds}
 * @param reps Wiederholungszahl beim schwersten Gewicht, sonst {@code null}
 * @param value neuer Wert in {@code unit} ({@code kg}, {@code reps}, {@code s}, {@code m}, {@code s_per_km},
 *     {@code rounds})
 */
public record PersonalRecordAchieved(UUID ownerId, UUID sessionId, UUID setId, UUID exerciseId, String kind, Integer reps, BigDecimal value, String unit)
    implements DomainEvent {}
