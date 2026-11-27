package app.gymprint.workout.domain;

import app.gymprint.domain.OwnedEntity;
import app.gymprint.workout.domain.WorkoutConverters.GymSourceConverter;
import app.gymprint.workout.domain.WorkoutConverters.SessionOriginConverter;
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.hibernate.annotations.BatchSize;

/**
 * Abgeschlossene Trainingseinheit (docs/02 §3.3, #64): unveränderliche Anlage mit Übungen und Sätzen. Nachträglich
 * änderbar sind nur Ende, Bewertung, Notiz und Gym sowie einzelne Sätze ({@link LoggedSet}), jeweils nach „neuester
 * gewinnt“; danach berechnet der Server die Kennzahlen neu.
 *
 * <p>Der Plan ist ein Verweis mit {@code on delete set null}; sein Name bleibt als Momentaufnahme (FA-PLAN-07).
 */
@Entity
@Table(name = "workout_session")
public class WorkoutSession extends OwnedEntity {

    public static final int MAX_NOTE = 2000;
    public static final int MAX_EXERCISES = 60;

    @Column(name = "plan_id")
    private UUID planId;

    @Column(name = "plan_name")
    private String planName;

    @Column(name = "started_at", nullable = false)
    private Instant startedAt;

    @Column(name = "ended_at", nullable = false)
    private Instant endedAt;

    @Column(name = "end_corrected", nullable = false)
    private boolean endCorrected;

    @Column(name = "rating")
    private Integer rating;

    @Column(name = "note")
    private String note;

    /** Verweis auf den Programmtag; Fremdschlüssel kommt mit dem Modul {@code program} (#100 ff.). */
    @Column(name = "program_day_id")
    private UUID programDayId;

    @Column(name = "planned_for")
    private LocalDate plannedFor;

    /** Gym der Einheit (#86, FA-GYM-28); Fremdschlüssel mit {@code on delete set null}. */
    @Column(name = "gym_id")
    private UUID gymId;

    @Convert(converter = GymSourceConverter.class)
    @Column(name = "gym_source")
    private GymSource gymSource;

    /** Herkunft (#94); nur der Import setzt {@link SessionOrigin#IMPORTED}, nie die Synchronisation. */
    @Convert(converter = SessionOriginConverter.class)
    @Column(name = "origin", nullable = false)
    private SessionOrigin origin = SessionOrigin.RECORDED;

    @Column(name = "duration_seconds", nullable = false)
    private int durationSeconds;

    @Column(name = "active_seconds", nullable = false)
    private int activeSeconds;

    @Column(name = "pause_seconds", nullable = false)
    private int pauseSeconds;

    @Column(name = "set_count", nullable = false)
    private int setCount;

    @Column(name = "volume_kg", nullable = false, precision = 12, scale = 1)
    private BigDecimal volumeKg = BigDecimal.ZERO;

    @Column(name = "work_seconds", nullable = false)
    private int workSeconds;

    @Column(name = "distance_meters", nullable = false, precision = 12, scale = 1)
    private BigDecimal distanceMeters = BigDecimal.ZERO;

    @Column(name = "plan_fulfillment_percent")
    private Integer planFulfillmentPercent;

    @Column(name = "personal_record_count", nullable = false)
    private int personalRecordCount;

    /** Neue Bestleistungen der Einheit gegenüber früheren Einheiten als JSON-Liste (#67). */
    @Column(name = "personal_records", nullable = false)
    private String personalRecords = "[]";

    /** Letzte Änderung nach dem Abschluss (Korrektur, Zusammenführen von Übungen); erhöht die Version. */
    @Column(name = "revised_at")
    private Instant revisedAt;

    @Column(name = "field_clock", nullable = false)
    private String fieldClock = "";

    @OneToMany(mappedBy = "session", cascade = CascadeType.ALL, orphanRemoval = true)
    @OrderBy("position")
    @BatchSize(size = 50)
    private List<SessionExercise> exercises = new ArrayList<>();

    /** Ende vor einer Korrektur (#77, Wochenwerte); nur in der Transaktion der Korrektur. */
    @Transient
    private Instant endedAtBefore;

    /** Nur beim Anlegen: aktives Training, das mit dieser Einheit endet. */
    @Transient
    private UUID completesActiveWorkoutId;

    /** Nur beim Anlegen: Kennzahlen, die das Gerät berechnet hat (#67, nur zum Vergleich). */
    @Transient
    private Map<?, ?> clientMetrics;

    /** Nur für JPA. */
    protected WorkoutSession() {}

    public WorkoutSession(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getPlanId() {
        return planId;
    }

    public String getPlanName() {
        return planName;
    }

    public Instant getStartedAt() {
        return startedAt;
    }

    public Instant getEndedAt() {
        return endedAt;
    }

    public boolean isEndCorrected() {
        return endCorrected;
    }

    public Integer getRating() {
        return rating;
    }

    public String getNote() {
        return note;
    }

    public UUID getProgramDayId() {
        return programDayId;
    }

    public LocalDate getPlannedFor() {
        return plannedFor;
    }

    public UUID getGymId() {
        return gymId;
    }

    public SessionOrigin getOrigin() {
        return origin;
    }

    /** Für den Import (#94). */
    public void markImported() {
        this.origin = SessionOrigin.IMPORTED;
    }

    public GymSource getGymSource() {
        return gymSource;
    }

    public SessionTotals getTotals() {
        return new SessionTotals(
            durationSeconds,
            activeSeconds,
            pauseSeconds,
            setCount,
            volumeKg,
            workSeconds,
            distanceMeters,
            planFulfillmentPercent,
            personalRecordCount
        );
    }

    public Instant getRevisedAt() {
        return revisedAt;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public List<SessionExercise> getExercises() {
        return List.copyOf(exercises);
    }

    public Optional<SessionExercise> exercise(UUID id) {
        return exercises.stream().filter(exercise -> exercise.getId().equals(id)).findFirst();
    }

    public Optional<UUID> getCompletesActiveWorkoutId() {
        return Optional.ofNullable(completesActiveWorkoutId);
    }

    public void changePlanId(UUID planId) {
        this.planId = planId;
    }

    public void changePlanName(String planName) {
        this.planName = planName;
    }

    public void changeStartedAt(Instant startedAt) {
        this.startedAt = startedAt;
    }

    public void changeEndedAt(Instant endedAt) {
        if (!isNew() && endedAtBefore == null && this.endedAt != null && !this.endedAt.equals(endedAt)) {
            endedAtBefore = this.endedAt;
        }
        this.endedAt = endedAt;
    }

    /** Ende vor einer Korrektur in dieser Transaktion, damit auch die Woche des alten Endes neu gerechnet wird (#77). */
    public Optional<Instant> getEndedAtBefore() {
        return Optional.ofNullable(endedAtBefore);
    }

    public void changeEndCorrected(boolean endCorrected) {
        this.endCorrected = endCorrected;
    }

    public void changeRating(Integer rating) {
        this.rating = rating;
    }

    public void changeNote(String note) {
        this.note = note;
    }

    public void changeProgramDayId(UUID programDayId) {
        this.programDayId = programDayId;
    }

    public void changePlannedFor(LocalDate plannedFor) {
        this.plannedFor = plannedFor;
    }

    public void changeGymId(UUID gymId) {
        this.gymId = gymId;
    }

    public void changeGymSource(GymSource gymSource) {
        this.gymSource = gymSource;
    }

    public void changeTotals(SessionTotals totals) {
        this.durationSeconds = totals.durationSeconds();
        this.activeSeconds = totals.activeSeconds();
        this.pauseSeconds = totals.pauseSeconds();
        this.setCount = totals.setCount();
        this.volumeKg = totals.volumeKg();
        this.workSeconds = totals.workSeconds();
        this.distanceMeters = totals.distanceMeters();
        this.planFulfillmentPercent = totals.planFulfillmentPercent();
        this.personalRecordCount = totals.personalRecordCount();
    }

    public String getPersonalRecords() {
        return personalRecords;
    }

    /** Neue Bestleistungen als JSON-Liste; ihre Zahl steht in den Kennzahlen. */
    public void changePersonalRecords(String personalRecords) {
        this.personalRecords = personalRecords;
    }

    public void revise(Instant at) {
        this.revisedAt = at;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }

    public Map<?, ?> getClientMetrics() {
        return clientMetrics;
    }

    public void reportClientMetrics(Map<?, ?> clientMetrics) {
        this.clientMetrics = clientMetrics;
    }

    public void completesActiveWorkout(UUID activeWorkoutId) {
        this.completesActiveWorkoutId = activeWorkoutId;
    }

    /** Ersetzt die Übungen; nur beim Anlegen. */
    public void replaceExercises(List<SessionExercise> exercises) {
        this.exercises.clear();
        for (SessionExercise exercise : exercises) {
            exercise.attachTo(this);
            this.exercises.add(exercise);
        }
    }
}
