package app.gymprint.plan.domain;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.plan.domain.PlanConverters.GroupTypeConverter;
import app.gymprint.plan.domain.PlanConverters.TrackingTypeConverter;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * Übung in einem Plan (docs/02 §3.3). Die UUID vergibt der Client; über sie führt die Synchronisation getrennte
 * Änderungen an verschiedenen Übungen zusammen (E-45). Die Reihenfolge ist die Position in
 * {@link WorkoutPlan#getExercises()}.
 *
 * <p>Erfassungsart und ihre Parameter sind optional (sonst aus den Übungseinstellungen bzw. der Übung, FA-SET-EX-05).
 * {@code params} und {@code groupParams} sind JSON-Objekte als Text in kanonischer Form (sortierte Schlüssel).
 */
@Entity
@Table(name = "plan_exercise")
public class PlanExercise extends AbstractEntity {

    @Column(name = "exercise_id", nullable = false)
    private UUID exerciseId;

    @Convert(converter = TrackingTypeConverter.class)
    @Column(name = "tracking_type")
    private TrackingType trackingType;

    @Column(name = "params")
    private String params;

    /** Gleiche {@code groupId} heißt gleiche Gruppe (Supersatz, Zirkel, Runden-Format, #61). */
    @Column(name = "group_id")
    private UUID groupId;

    @Convert(converter = GroupTypeConverter.class)
    @Column(name = "group_type")
    private PlanGroupType groupType;

    @Column(name = "group_params")
    private String groupParams;

    @ElementCollection
    @CollectionTable(name = "plan_set_template", joinColumns = @JoinColumn(name = "plan_exercise_id"))
    @OrderColumn(name = "position")
    private List<SetTemplate> sets = new ArrayList<>();

    /** Nur für JPA. */
    protected PlanExercise() {}

    PlanExercise(UUID id) {
        super(id);
    }

    public UUID getExerciseId() {
        return exerciseId;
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

    public String getGroupParams() {
        return groupParams;
    }

    public List<SetTemplate> getSets() {
        return List.copyOf(sets);
    }

    public void changeExerciseId(UUID exerciseId) {
        this.exerciseId = exerciseId;
    }

    public void changeTrackingType(TrackingType trackingType) {
        this.trackingType = trackingType;
    }

    public void changeParams(String params) {
        this.params = params;
    }

    public void changeGroup(UUID groupId, PlanGroupType groupType, String groupParams) {
        this.groupId = groupId;
        this.groupType = groupType;
        this.groupParams = groupParams;
    }

    public void changeSets(List<SetTemplate> sets) {
        this.sets.clear();
        this.sets.addAll(sets);
    }
}
