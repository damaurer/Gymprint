package app.gymprint.plan.domain;

import app.gymprint.domain.OwnedEntity;
import app.gymprint.plan.domain.PlanConverters.OriginConverter;
import app.gymprint.plan.domain.PlanConverters.TagConverter;
import jakarta.persistence.CascadeType;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Trainingsplan einer Person (docs/02 §3.3, #58). Ganzes Aggregat mit {@link PlanExercise} und {@link SetTemplate};
 * die Version am Plan gilt für alles darin. Weil Hibernate die Version des Plans nicht erhöht, wenn sich nur eine
 * Planübung ändert, hält {@code contentHash} eine Prüfsumme des ganzen Inhalts: Jede inhaltliche Änderung ändert sie
 * und damit die Version.
 *
 * <p>Die geschätzte Dauer berechnet der Server beim Speichern (FR-04, {@code PlanDuration}); der Client rechnet mit
 * derselben Funktion selbst.
 */
@Entity
@Table(name = "workout_plan")
public class WorkoutPlan extends OwnedEntity {

    public static final int MAX_NAME = 100;
    public static final int MAX_DESCRIPTION = 2000;
    public static final int MAX_EXERCISES = 50;
    public static final int MAX_SETS = 30;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "description")
    private String description;

    @ElementCollection
    @CollectionTable(name = "workout_plan_tag", joinColumns = @JoinColumn(name = "plan_id"))
    @OrderColumn(name = "position")
    @Convert(converter = TagConverter.class)
    @Column(name = "tag", nullable = false)
    private List<PlanTag> tags = new ArrayList<>();

    @Column(name = "estimated_duration_seconds", nullable = false)
    private int estimatedDurationSeconds;

    @Convert(converter = OriginConverter.class)
    @Column(name = "origin", nullable = false)
    private PlanOrigin origin = PlanOrigin.OWN;

    @Column(name = "archived", nullable = false)
    private boolean archived;

    @Column(name = "content_hash", nullable = false)
    private String contentHash = "";

    @OneToMany(cascade = CascadeType.ALL, orphanRemoval = true)
    @JoinColumn(name = "plan_id", nullable = false)
    @OrderColumn(name = "position", nullable = false)
    private List<PlanExercise> exercises = new ArrayList<>();

    /** Nur für JPA. */
    protected WorkoutPlan() {}

    public WorkoutPlan(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public String getName() {
        return name;
    }

    public String getDescription() {
        return description;
    }

    public List<PlanTag> getTags() {
        return List.copyOf(tags);
    }

    public int getEstimatedDurationSeconds() {
        return estimatedDurationSeconds;
    }

    public PlanOrigin getOrigin() {
        return origin;
    }

    public boolean isArchived() {
        return archived;
    }

    public String getContentHash() {
        return contentHash;
    }

    public List<PlanExercise> getExercises() {
        return List.copyOf(exercises);
    }

    public void changeName(String name) {
        this.name = name;
    }

    public void changeDescription(String description) {
        this.description = description;
    }

    public void changeTags(List<PlanTag> tags) {
        this.tags.clear();
        this.tags.addAll(tags);
    }

    public void changeOrigin(PlanOrigin origin) {
        this.origin = Objects.requireNonNull(origin);
    }

    public void changeArchived(boolean archived) {
        this.archived = archived;
    }

    public void changeEstimatedDurationSeconds(int seconds) {
        this.estimatedDurationSeconds = seconds;
    }

    public void changeContentHash(String contentHash) {
        this.contentHash = contentHash;
    }

    /**
     * Ersetzt die Übungen durch {@code ids} in dieser Reihenfolge. Vorhandene Planübungen mit gleicher UUID bleiben
     * dieselben Objekte, fehlende werden entfernt, neue angelegt; die Inhalte setzt der Aufrufer danach über
     * {@link #exercise(UUID)}.
     */
    public void arrangeExercises(List<UUID> ids) {
        Map<UUID, PlanExercise> existing = exercises.stream().collect(Collectors.toMap(PlanExercise::getId, Function.identity()));
        List<PlanExercise> arranged = new ArrayList<>();
        for (UUID id : ids) {
            PlanExercise exercise = existing.get(id);
            arranged.add(exercise != null ? exercise : new PlanExercise(id));
        }
        exercises.clear();
        exercises.addAll(arranged);
    }

    public PlanExercise exercise(UUID id) {
        return exercises.stream().filter(exercise -> exercise.getId().equals(id)).findFirst().orElseThrow();
    }
}
