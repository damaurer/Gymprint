package app.gymprint.workout.domain;

import app.gymprint.domain.OwnedEntity;
import app.gymprint.plan.domain.IntensityUnit;
import app.gymprint.plan.domain.PlanConverters.IntensityUnitConverter;
import app.gymprint.plan.domain.PlanConverters.SideConverter;
import app.gymprint.plan.domain.SetSide;
import app.gymprint.workout.domain.WorkoutConverters.InputMethodConverter;
import app.gymprint.workout.domain.WorkoutConverters.SetTypeConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

/**
 * Protokollierter Satz bzw. Runde (docs/02 §3.3) für alle Erfassungsarten; ungenutzte Felder bleiben leer. Gewicht in
 * kg mit einer Nachkommastelle (FR-06), je nach Art Zusatz- oder Unterstützungsgewicht. Zeitpunkte kommen vom Gerät
 * (Uhrzeit des Satzes), höchstens {@code maxClockSkew} in der Zukunft.
 *
 * <p>Trägt den Eigentümer selbst, damit eine Korrektur je Satz über die Synchronisation („neuester gewinnt“ je Feld)
 * fremde IDs mit 404 beantwortet.
 */
@Entity
@Table(name = "logged_set")
public class LoggedSet extends OwnedEntity {

    public static final int MAX_NOTE = 500;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "session_exercise_id", nullable = false, updatable = false)
    private SessionExercise exercise;

    @Column(name = "position", nullable = false)
    private int position;

    @Convert(converter = SetTypeConverter.class)
    @Column(name = "set_type", nullable = false)
    private SetType setType = SetType.NORMAL;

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

    /** Anstrengung (RPE 1 bis 10, halbe Schritte) nach FA-LOG-04. */
    @Column(name = "effort", precision = 3, scale = 1)
    private BigDecimal effort;

    @Column(name = "note")
    private String note;

    @Convert(converter = InputMethodConverter.class)
    @Column(name = "input_method", nullable = false)
    private InputMethod inputMethod = InputMethod.TAP;

    @Column(name = "started_at")
    private Instant startedAt;

    @Column(name = "completed_at")
    private Instant completedAt;

    /** Kalorien laut Gerät (Ausdauer, FA-TYPE-05). */
    @Column(name = "calories")
    private Integer calories;

    /** Herzfrequenz, manuell (Ausdauer, FA-TYPE-05). */
    @Column(name = "heart_rate")
    private Integer heartRate;

    /** Steigung in Prozent (Ausdauer, FA-TYPE-05, #69). */
    @Column(name = "incline_percent", precision = 3, scale = 1)
    private BigDecimal inclinePercent;

    /** Runde bzw. Minute in einer Gruppe, 1-basiert (#70). */
    @Column(name = "group_round")
    private Integer round;

    /** AMRAP: Satz der angefangenen Runde am Ende des Zeitfensters (#70). */
    @Column(name = "partial_round", nullable = false)
    private boolean partial;

    @Column(name = "field_clock", nullable = false)
    private String fieldClock = "";

    /** Nur für JPA. */
    protected LoggedSet() {}

    public LoggedSet(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    void attachTo(SessionExercise exercise) {
        this.exercise = exercise;
    }

    public SessionExercise getExercise() {
        return exercise;
    }

    public int getPosition() {
        return position;
    }

    public SetType getSetType() {
        return setType;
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

    public BigDecimal getEffort() {
        return effort;
    }

    public String getNote() {
        return note;
    }

    public InputMethod getInputMethod() {
        return inputMethod;
    }

    public Instant getStartedAt() {
        return startedAt;
    }

    public Instant getCompletedAt() {
        return completedAt;
    }

    public Integer getCalories() {
        return calories;
    }

    public Integer getHeartRate() {
        return heartRate;
    }

    public BigDecimal getInclinePercent() {
        return inclinePercent;
    }

    public Integer getRound() {
        return round;
    }

    public boolean isPartial() {
        return partial;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changePosition(int position) {
        this.position = position;
    }

    public void changeSetType(SetType setType) {
        this.setType = setType;
    }

    public void changeWeightKg(BigDecimal weightKg) {
        this.weightKg = weightKg;
    }

    public void changeReps(Integer reps) {
        this.reps = reps;
    }

    public void changeDurationSeconds(Integer durationSeconds) {
        this.durationSeconds = durationSeconds;
    }

    public void changeDistanceMeters(BigDecimal distanceMeters) {
        this.distanceMeters = distanceMeters;
    }

    public void changeRounds(Integer rounds) {
        this.rounds = rounds;
    }

    public void changeIntensityValue(BigDecimal intensityValue) {
        this.intensityValue = intensityValue;
    }

    public void changeIntensityUnit(IntensityUnit intensityUnit) {
        this.intensityUnit = intensityUnit;
    }

    public void changeSide(SetSide side) {
        this.side = side;
    }

    public void changeEffort(BigDecimal effort) {
        this.effort = effort;
    }

    public void changeNote(String note) {
        this.note = note;
    }

    public void changeInputMethod(InputMethod inputMethod) {
        this.inputMethod = inputMethod;
    }

    public void changeStartedAt(Instant startedAt) {
        this.startedAt = startedAt;
    }

    public void changeCompletedAt(Instant completedAt) {
        this.completedAt = completedAt;
    }

    public void changeCalories(Integer calories) {
        this.calories = calories;
    }

    public void changeHeartRate(Integer heartRate) {
        this.heartRate = heartRate;
    }

    public void changeInclinePercent(BigDecimal inclinePercent) {
        this.inclinePercent = inclinePercent;
    }

    public void changeRound(Integer round) {
        this.round = round;
    }

    public void changePartial(boolean partial) {
        this.partial = partial;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
