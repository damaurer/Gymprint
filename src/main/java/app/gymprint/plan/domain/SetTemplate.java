package app.gymprint.plan.domain;

import app.gymprint.plan.domain.PlanConverters.IntensityUnitConverter;
import app.gymprint.plan.domain.PlanConverters.SideConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;

/**
 * Zielwerte eines Satzes bzw. einer Runde (docs/02 §3.3). Welche Felder gefüllt sind, hängt von der Erfassungsart ab;
 * ungenutzte bleiben leer. Gewicht in kg mit einer Nachkommastelle (FR-06), je nach Art Zusatz- oder
 * Unterstützungsgewicht.
 */
@Embeddable
public class SetTemplate {

    @Column(name = "weight_kg", precision = 5, scale = 1)
    private BigDecimal weightKg;

    @Column(name = "reps")
    private Integer reps;

    @Column(name = "duration_seconds")
    private Integer durationSeconds;

    @Column(name = "distance_meters", precision = 8, scale = 1)
    private BigDecimal distanceMeters;

    @Column(name = "rounds")
    private Integer rounds;

    @Column(name = "intensity_value", precision = 7, scale = 1)
    private BigDecimal intensityValue;

    @Convert(converter = IntensityUnitConverter.class)
    @Column(name = "intensity_unit")
    private IntensityUnit intensityUnit;

    @Convert(converter = SideConverter.class)
    @Column(name = "side")
    private SetSide side;

    @Column(name = "rest_seconds")
    private Integer restSeconds;

    /** Nur für JPA. */
    protected SetTemplate() {}

    public SetTemplate(
        BigDecimal weightKg,
        Integer reps,
        Integer durationSeconds,
        BigDecimal distanceMeters,
        Integer rounds,
        BigDecimal intensityValue,
        IntensityUnit intensityUnit,
        SetSide side,
        Integer restSeconds
    ) {
        this.weightKg = weightKg;
        this.reps = reps;
        this.durationSeconds = durationSeconds;
        this.distanceMeters = distanceMeters;
        this.rounds = rounds;
        this.intensityValue = intensityValue;
        this.intensityUnit = intensityUnit;
        this.side = side;
        this.restSeconds = restSeconds;
    }

    public BigDecimal getWeightKg() {
        return weightKg;
    }

    public Integer getReps() {
        return reps;
    }

    public Integer getDurationSeconds() {
        return durationSeconds;
    }

    public BigDecimal getDistanceMeters() {
        return distanceMeters;
    }

    public Integer getRounds() {
        return rounds;
    }

    public BigDecimal getIntensityValue() {
        return intensityValue;
    }

    public IntensityUnit getIntensityUnit() {
        return intensityUnit;
    }

    public SetSide getSide() {
        return side;
    }

    public Integer getRestSeconds() {
        return restSeconds;
    }
}
