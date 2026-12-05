package app.gymprint.workout.event;

import app.gymprint.event.DomainEvent;
import java.math.BigDecimal;
import java.util.UUID;

/**
 * Beim Abschluss einer Einheit wurde ein bisheriger Bestwert übertroffen (#64, vorläufige Regeln; vollständig in #67).
 *
 * @param kind Art, z. B. {@code heaviest_weight}, {@code most_reps}, {@code longest_hold}, {@code longest_distance},
 *     {@code most_rounds}
 * @param value neuer Wert in {@code unit} ({@code kg}, {@code reps}, {@code s}, {@code m}, {@code rounds})
 */
public record PersonalRecordAchieved(UUID ownerId, UUID sessionId, UUID setId, UUID exerciseId, String kind, BigDecimal value, String unit)
    implements DomainEvent {}
