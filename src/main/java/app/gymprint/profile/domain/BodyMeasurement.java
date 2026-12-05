package app.gymprint.profile.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Körpermessung eines Tags (#105, FA-FIT-05, FA-STAT-10): Gewicht in kg und Körperfett in Prozent, je eine
 * Nachkommastelle. Gesundheitsangabe: eigene Tabelle, nur über den {@code ProfileService}, Anlegen und Ändern nur mit
 * Einwilligung. Je Person und Tag genau eine; die ID ist aus beiden abgeleitet ({@code ProfileIds}).
 */
@Entity
@Table(name = "body_measurement")
public class BodyMeasurement extends OwnedEntity {

    @Column(name = "measured_on", nullable = false, updatable = false)
    private LocalDate measuredOn;

    @Column(name = "weight_kg", precision = 5, scale = 1)
    private BigDecimal weightKg;

    @Column(name = "body_fat_pct", precision = 4, scale = 1)
    private BigDecimal bodyFatPct;

    @Column(name = "field_clock")
    private String fieldClock;

    protected BodyMeasurement() {}

    public BodyMeasurement(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public LocalDate getMeasuredOn() {
        return measuredOn;
    }

    public void changeMeasuredOn(LocalDate measuredOn) {
        this.measuredOn = measuredOn;
    }

    public BigDecimal getWeightKg() {
        return weightKg;
    }

    public void changeWeightKg(BigDecimal weightKg) {
        this.weightKg = weightKg;
    }

    public BigDecimal getBodyFatPct() {
        return bodyFatPct;
    }

    public void changeBodyFatPct(BigDecimal bodyFatPct) {
        this.bodyFatPct = bodyFatPct;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
