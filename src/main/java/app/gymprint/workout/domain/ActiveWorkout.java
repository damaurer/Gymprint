package app.gymprint.workout.domain;

import app.gymprint.domain.OwnedEntity;
import app.gymprint.workout.domain.WorkoutConverters.GymSourceConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Laufendes Training einer Person (docs/02 §3.3, #64): höchstens eines je Person (FR-01, eindeutiger Index auf
 * {@code owner_id}). Der Stand (Übungen, Zielsätze, protokollierte Sätze, aktuelle Werte, ersetzte Übungen) ist ein
 * JSON-Objekt als Text, das der Client führt; der Server prüft nur Aufbau und Übungsverweise. Jedes Feld folgt
 * „neuester gewinnt“ ({@code fieldClock}).
 *
 * <p>Abbrechen löscht es ohne Einheit (FR-02); beim Abschluss löscht es der Server mit dem Anlegen der Einheit.
 */
@Entity
@Table(name = "active_workout")
public class ActiveWorkout extends OwnedEntity {

    public static final int MAX_STATE = 200_000;

    @Column(name = "started_at", nullable = false)
    private Instant startedAt;

    /** Fremdschlüssel mit {@code on delete set null}: Ein gelöschter Plan beendet das Training nicht. */
    @Column(name = "plan_id")
    private UUID planId;

    /** Momentaufnahme des Plannamens beim Start. */
    @Column(name = "plan_name")
    private String planName;

    @Column(name = "state", nullable = false)
    private String state = "{}";

    @Column(name = "expanded_exercise_id")
    private UUID expandedExerciseId;

    @Column(name = "device_id")
    private String deviceId;

    /** Gym des Trainings (#86); Fremdschlüssel mit {@code on delete set null}. */
    @Column(name = "gym_id")
    private UUID gymId;

    @Column(name = "without_gym", nullable = false)
    private boolean withoutGym;

    /** Wie das Gym bestimmt wurde (#86); geht beim Abschluss an die Einheit. */
    @Convert(converter = GymSourceConverter.class)
    @Column(name = "gym_source")
    private GymSource gymSource;

    /** Programmtag, aus dem das Training gestartet wurde (#106); Fremdschlüssel mit {@code on delete set null}. */
    @Column(name = "program_day_id")
    private java.util.UUID programDayId;

    @Column(name = "planned_for")
    private java.time.LocalDate plannedFor;

    @Column(name = "field_clock", nullable = false)
    private String fieldClock = "";

    /**
     * Fingerabdruck der zuletzt gemeldeten neuen Bestleistungen (#118, {@code WorkoutRecordsChanged}); nur der Server,
     * nicht synchronisiert. {@code null} = keine.
     */
    @Column(name = "record_digest", length = 64)
    private String recordDigest;

    /** Nur für JPA. */
    protected ActiveWorkout() {}

    public ActiveWorkout(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public Instant getStartedAt() {
        return startedAt;
    }

    public UUID getPlanId() {
        return planId;
    }

    public String getPlanName() {
        return planName;
    }

    public String getRecordDigest() {
        return recordDigest;
    }

    public void changeRecordDigest(String recordDigest) {
        this.recordDigest = recordDigest;
    }

    public String getState() {
        return state;
    }

    public UUID getExpandedExerciseId() {
        return expandedExerciseId;
    }

    public String getDeviceId() {
        return deviceId;
    }

    public UUID getGymId() {
        return gymId;
    }

    public boolean isWithoutGym() {
        return withoutGym;
    }

    public GymSource getGymSource() {
        return gymSource;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeStartedAt(Instant startedAt) {
        this.startedAt = startedAt;
    }

    public void changePlanId(UUID planId) {
        this.planId = planId;
    }

    public void changePlanName(String planName) {
        this.planName = planName;
    }

    public void changeState(String state) {
        this.state = state;
    }

    public void changeExpandedExerciseId(UUID expandedExerciseId) {
        this.expandedExerciseId = expandedExerciseId;
    }

    public void changeDeviceId(String deviceId) {
        this.deviceId = deviceId;
    }

    public void changeGymId(UUID gymId) {
        this.gymId = gymId;
    }

    public void changeWithoutGym(boolean withoutGym) {
        this.withoutGym = withoutGym;
    }

    public void changeGymSource(GymSource gymSource) {
        this.gymSource = gymSource;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }

    public java.util.UUID getProgramDayId() {
        return programDayId;
    }

    public void changeProgramDayId(java.util.UUID programDayId) {
        this.programDayId = programDayId;
    }

    public java.time.LocalDate getPlannedFor() {
        return plannedFor;
    }

    public void changePlannedFor(java.time.LocalDate plannedFor) {
        this.plannedFor = plannedFor;
    }
}
