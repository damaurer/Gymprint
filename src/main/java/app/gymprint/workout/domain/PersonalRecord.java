package app.gymprint.workout.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

/**
 * Aktueller Bestwert einer Person je Übung, Erfassungsart und Art der Bestleistung (FA-RES-04, docs/02 §3.3, #67);
 * beim schwersten Gewicht je Wiederholungszahl. Abgeleitet aus den Sätzen: neu berechnet bei Abschluss, Korrektur und
 * Löschen einer Einheit sowie nach Import und Zusammenführen (ADR 0040). Verweist auf den Satz und die Einheit, in der
 * der Wert zuerst erreicht wurde.
 */
@Entity
@Table(name = "personal_record")
public class PersonalRecord extends OwnedEntity {

    @Column(name = "exercise_id", nullable = false)
    private UUID exerciseId;

    @Column(name = "tracking_type", nullable = false)
    private String trackingType;

    @Column(name = "kind", nullable = false)
    private String kind;

    /** Wiederholungszahl beim schwersten Gewicht, sonst 0. */
    @Column(name = "reps", nullable = false)
    private int reps;

    @Column(name = "value", nullable = false, precision = 12, scale = 1)
    private BigDecimal value;

    @Column(name = "unit", nullable = false)
    private String unit;

    @Column(name = "session_id", nullable = false)
    private UUID sessionId;

    @Column(name = "set_id", nullable = false)
    private UUID setId;

    @Column(name = "achieved_at", nullable = false)
    private Instant achievedAt;

    /** Nur für JPA. */
    protected PersonalRecord() {}

    public PersonalRecord(
        UUID id,
        UUID ownerId,
        UUID exerciseId,
        String trackingType,
        String kind,
        int reps,
        BigDecimal value,
        String unit,
        UUID sessionId,
        UUID setId,
        Instant achievedAt
    ) {
        super(id, ownerId);
        this.exerciseId = exerciseId;
        this.trackingType = trackingType;
        this.kind = kind;
        this.reps = reps;
        this.value = value;
        this.unit = unit;
        this.sessionId = sessionId;
        this.setId = setId;
        this.achievedAt = achievedAt;
    }

    public UUID getExerciseId() {
        return exerciseId;
    }

    public String getTrackingType() {
        return trackingType;
    }

    public String getKind() {
        return kind;
    }

    public int getReps() {
        return reps;
    }

    public BigDecimal getValue() {
        return value;
    }

    public String getUnit() {
        return unit;
    }

    public UUID getSessionId() {
        return sessionId;
    }

    public UUID getSetId() {
        return setId;
    }

    public Instant getAchievedAt() {
        return achievedAt;
    }
}
