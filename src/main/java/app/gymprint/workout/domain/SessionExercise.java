package app.gymprint.workout.domain;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.plan.domain.PlanConverters.GroupTypeConverter;
import app.gymprint.plan.domain.PlanConverters.TrackingTypeConverter;
import app.gymprint.plan.domain.PlanGroupType;
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.hibernate.annotations.BatchSize;

/**
 * Übung einer Einheit (docs/02 §3.3): Übungsname als Momentaufnahme, Erfassungsart und ihre Parameter, Gruppe
 * (Supersatz, Zirkel, Runden-Format) und Verweis auf die Planübung, aus der sie kam. UUID vom Client.
 */
@Entity
@Table(name = "session_exercise")
public class SessionExercise extends AbstractEntity {

    public static final int MAX_NAME = 200;
    public static final int MAX_SETS = 60;
    public static final int MAX_SKIP_NOTE = 500;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "session_id", nullable = false, updatable = false)
    private WorkoutSession session;

    @Column(name = "position", nullable = false)
    private int position;

    @Column(name = "exercise_id", nullable = false)
    private UUID exerciseId;

    @Column(name = "exercise_name", nullable = false)
    private String exerciseName;

    @Convert(converter = TrackingTypeConverter.class)
    @Column(name = "tracking_type", nullable = false)
    private TrackingType trackingType;

    /** JSON-Objekt in kanonischer Form wie in der Planübung (ADR 0034). */
    @Column(name = "params")
    private String params;

    @Column(name = "group_id")
    private UUID groupId;

    @Convert(converter = GroupTypeConverter.class)
    @Column(name = "group_type")
    private PlanGroupType groupType;

    /** Parameter der Gruppe als JSON-Objekt in kanonischer Form wie in der Planübung (#70, ADR 0035). */
    @Column(name = "group_params")
    private String groupParams;

    /** Zielsätze aus dem Plan als JSON-Liste (#67, für die Planerfüllung FR-29); leer ohne Plan. */
    @Column(name = "targets")
    private String targets;

    /** Planübung, aus der die Übung kam; kein Fremdschlüssel, der Plan kann sich danach ändern. */
    @Column(name = "plan_exercise_id")
    private UUID planExerciseId;

    /** Übersprungen, nur heute ersetzt oder spontan hinzugefügt (#72); {@code null} wie geplant. */
    @Convert(converter = WorkoutConverters.ExerciseStatusConverter.class)
    @Column(name = "status")
    private ExerciseStatus status;

    @Convert(converter = WorkoutConverters.SkipReasonConverter.class)
    @Column(name = "skip_reason")
    private SkipReason skipReason;

    @Column(name = "skip_note")
    private String skipNote;

    /** Ersetzte Übung (nur heute ersetzt); kein Fremdschlüssel, Name als Momentaufnahme. */
    @Column(name = "replaced_exercise_id")
    private UUID replacedExerciseId;

    @Column(name = "replaced_exercise_name")
    private String replacedExerciseName;

    /**
     * Person und Start der Einheit als Kopie für den Index der Verläufe je Übung (#77, ADR 0050); gesetzt beim
     * Speichern, nie vom Client. Kein eigenes Eigentum: Die Übung gehört zur Einheit.
     */
    @Column(name = "owner_id", nullable = false, updatable = false)
    private UUID sessionOwnerId;

    @Column(name = "performed_at", nullable = false)
    private Instant performedAt;

    @OneToMany(mappedBy = "exercise", cascade = CascadeType.ALL, orphanRemoval = true)
    @OrderBy("position")
    @BatchSize(size = 50)
    private List<LoggedSet> sets = new ArrayList<>();

    /** Nur für JPA. */
    protected SessionExercise() {}

    public SessionExercise(UUID id) {
        super(id);
    }

    void attachTo(WorkoutSession session) {
        this.session = session;
    }

    @PrePersist
    @PreUpdate
    void copyFromSession() {
        if (session != null) {
            sessionOwnerId = session.getOwnerId();
            performedAt = session.getStartedAt();
        }
    }

    public WorkoutSession getSession() {
        return session;
    }

    public int getPosition() {
        return position;
    }

    public UUID getExerciseId() {
        return exerciseId;
    }

    public String getExerciseName() {
        return exerciseName;
    }

    public TrackingType getTrackingType() {
        return trackingType;
    }

    public String getParams() {
        return params;
    }

    public UUID getGroupId() {
        return groupId;
    }

    public PlanGroupType getGroupType() {
        return groupType;
    }

    public String getTargets() {
        return targets;
    }

    public void changeTargets(String targets) {
        this.targets = targets;
    }

    public UUID getPlanExerciseId() {
        return planExerciseId;
    }

    public List<LoggedSet> getSets() {
        return List.copyOf(sets);
    }

    public void changePosition(int position) {
        this.position = position;
    }

    public void changeExerciseId(UUID exerciseId) {
        this.exerciseId = exerciseId;
    }

    public void changeExerciseName(String exerciseName) {
        this.exerciseName = exerciseName;
    }

    public void changeTrackingType(TrackingType trackingType) {
        this.trackingType = trackingType;
    }

    public void changeParams(String params) {
        this.params = params;
    }

    public void changeGroup(UUID groupId, PlanGroupType groupType) {
        this.groupId = groupId;
        this.groupType = groupType;
    }

    public String getGroupParams() {
        return groupParams;
    }

    public void changeGroupParams(String groupParams) {
        this.groupParams = groupParams;
    }

    public void changePlanExerciseId(UUID planExerciseId) {
        this.planExerciseId = planExerciseId;
    }

    public ExerciseStatus getStatus() {
        return status;
    }

    public SkipReason getSkipReason() {
        return skipReason;
    }

    public String getSkipNote() {
        return skipNote;
    }

    public UUID getReplacedExerciseId() {
        return replacedExerciseId;
    }

    public String getReplacedExerciseName() {
        return replacedExerciseName;
    }

    /** Status mit Grund und Notiz (nur übersprungen) bzw. ersetzter Übung (nur ersetzt). */
    public void changeStatus(ExerciseStatus status, SkipReason skipReason, String skipNote, UUID replacedExerciseId, String replacedExerciseName) {
        this.status = status;
        this.skipReason = skipReason;
        this.skipNote = skipNote;
        this.replacedExerciseId = replacedExerciseId;
        this.replacedExerciseName = replacedExerciseName;
    }

    public void changeReplacedExerciseId(UUID replacedExerciseId) {
        this.replacedExerciseId = replacedExerciseId;
    }

    public void addSet(LoggedSet set) {
        set.attachTo(this);
        sets.add(set);
    }

    public void removeSet(LoggedSet set) {
        sets.remove(set);
    }
}
