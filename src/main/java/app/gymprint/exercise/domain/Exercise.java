package app.gymprint.exercise.domain;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.exercise.domain.WireValueConverters.CategoryConverter;
import app.gymprint.exercise.domain.WireValueConverters.DifficultyConverter;
import app.gymprint.exercise.domain.WireValueConverters.EquipmentConverter;
import app.gymprint.exercise.domain.WireValueConverters.MovementPatternConverter;
import app.gymprint.exercise.domain.WireValueConverters.MuscleGroupConverter;
import app.gymprint.exercise.domain.WireValueConverters.OriginConverter;
import app.gymprint.exercise.domain.WireValueConverters.ReviewStatusConverter;
import app.gymprint.exercise.domain.WireValueConverters.TrackingTypeConverter;
import app.gymprint.exercise.domain.WireValueConverters.VisibilityConverter;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;

/**
 * Übung der Bibliothek (docs/02 §3.3, #54). Fachlicher Schlüssel ist die Slug-ID ({@code ex-bench-press}), technischer
 * Schlüssel wie bei allen Entitäten eine UUID. Für den Grundbestand ist die UUID aus der Slug-ID abgeleitet
 * ({@link #libraryId(String)}), damit sie auf jedem Server und nach jedem Neuaufbau gleich ist.
 *
 * <p>Geschrieben wird der Grundbestand vom Import ({@code ExerciseLibraryImporter}) über JDBC, weil er in Liquibase
 * läuft; die Entität ist die Lesesicht und die Grundlage für eigene Übungen (#56) und die Pflege (#57).
 */
@Entity
@Table(name = "exercise")
public class Exercise extends AbstractEntity {

    private static final String LIBRARY_NAMESPACE = "gymprint:exercise:";

    @Column(name = "slug", nullable = false, updatable = false)
    private String slug;

    @Column(name = "name_de", nullable = false)
    private String nameDe;

    @Column(name = "name_en", nullable = false)
    private String nameEn;

    @Column(name = "name_de_translated", nullable = false)
    private boolean nameDeTranslated;

    @Column(name = "description_de")
    private String descriptionDe;

    @Column(name = "description_en")
    private String descriptionEn;

    @ElementCollection
    @CollectionTable(name = "exercise_alias", joinColumns = @JoinColumn(name = "exercise_id"))
    @OrderColumn(name = "position")
    @Column(name = "alias", nullable = false)
    private List<String> aliases = new ArrayList<>();

    @Convert(converter = CategoryConverter.class)
    @Column(name = "category", nullable = false)
    private Category category;

    @Convert(converter = MovementPatternConverter.class)
    @Column(name = "movement_pattern", nullable = false)
    private MovementPattern movementPattern;

    @Convert(converter = EquipmentConverter.class)
    @Column(name = "equipment", nullable = false)
    private Equipment equipment;

    /** Die erste ist die Hauptmuskelgruppe. */
    @ElementCollection
    @CollectionTable(name = "exercise_muscle_group", joinColumns = @JoinColumn(name = "exercise_id"))
    @OrderColumn(name = "position")
    @Convert(converter = MuscleGroupConverter.class)
    @Column(name = "muscle_group", nullable = false)
    private List<MuscleGroup> muscleGroups = new ArrayList<>();

    @Convert(converter = DifficultyConverter.class)
    @Column(name = "difficulty")
    private Difficulty difficulty;

    @Convert(converter = TrackingTypeConverter.class)
    @Column(name = "default_tracking_type", nullable = false)
    private TrackingType defaultTrackingType;

    @ElementCollection
    @CollectionTable(name = "exercise_tracking_type", joinColumns = @JoinColumn(name = "exercise_id"))
    @OrderColumn(name = "position")
    @Convert(converter = TrackingTypeConverter.class)
    @Column(name = "tracking_type", nullable = false)
    private List<TrackingType> trackingTypes = new ArrayList<>();

    @Column(name = "unilateral", nullable = false)
    private boolean unilateral;

    @Column(name = "image_url")
    private String imageUrl;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Convert(converter = OriginConverter.class)
    @Column(name = "origin", nullable = false)
    private ExerciseOrigin origin;

    @Convert(converter = VisibilityConverter.class)
    @Column(name = "visibility", nullable = false)
    private ExerciseVisibility visibility;

    @Convert(converter = ReviewStatusConverter.class)
    @Column(name = "review_status", nullable = false)
    private ReviewStatus reviewStatus;

    @Column(name = "merged_into_id")
    private UUID mergedIntoId;

    @Column(name = "source", nullable = false)
    private String source;

    /** ID in der Quelle, z. B. {@code Bench_Press} bei free-exercise-db. */
    @Column(name = "source_ref")
    private String sourceRef;

    @Column(name = "license", nullable = false)
    private String license;

    @Column(name = "license_author")
    private String licenseAuthor;

    @Column(name = "search_text", nullable = false)
    private String searchText;

    /** Nur für JPA. */
    protected Exercise() {}

    /** UUID einer Übung des Grundbestands, abgeleitet aus der Slug-ID (Namensraum-UUID, Version 3). */
    public static UUID libraryId(String slug) {
        return UUID.nameUUIDFromBytes((LIBRARY_NAMESPACE + slug).getBytes(StandardCharsets.UTF_8));
    }

    public String getSlug() {
        return slug;
    }

    public String getNameDe() {
        return nameDe;
    }

    public String getNameEn() {
        return nameEn;
    }

    public boolean isNameDeTranslated() {
        return nameDeTranslated;
    }

    public String getDescriptionDe() {
        return descriptionDe;
    }

    public String getDescriptionEn() {
        return descriptionEn;
    }

    public List<String> getAliases() {
        return Collections.unmodifiableList(aliases);
    }

    public Category getCategory() {
        return category;
    }

    public MovementPattern getMovementPattern() {
        return movementPattern;
    }

    public Equipment getEquipment() {
        return equipment;
    }

    public List<MuscleGroup> getMuscleGroups() {
        return Collections.unmodifiableList(muscleGroups);
    }

    public Difficulty getDifficulty() {
        return difficulty;
    }

    public TrackingType getDefaultTrackingType() {
        return defaultTrackingType;
    }

    public List<TrackingType> getTrackingTypes() {
        return Collections.unmodifiableList(trackingTypes);
    }

    public boolean isUnilateral() {
        return unilateral;
    }

    public String getImageUrl() {
        return imageUrl;
    }

    public boolean isActive() {
        return active;
    }

    public ExerciseOrigin getOrigin() {
        return origin;
    }

    public ExerciseVisibility getVisibility() {
        return visibility;
    }

    public ReviewStatus getReviewStatus() {
        return reviewStatus;
    }

    public UUID getMergedIntoId() {
        return mergedIntoId;
    }

    public String getSource() {
        return source;
    }

    public String getSourceRef() {
        return sourceRef;
    }

    public String getLicense() {
        return license;
    }

    public String getLicenseAuthor() {
        return licenseAuthor;
    }

    public String getSearchText() {
        return searchText;
    }

    /** Für alle sichtbar und auffindbar: öffentlich, aktiv, nicht abgelehnt und nicht zusammengeführt. */
    public boolean isListedForEveryone() {
        return visibility == ExerciseVisibility.PUBLIC && active && (reviewStatus == ReviewStatus.REVIEWED || reviewStatus == ReviewStatus.UNREVIEWED);
    }
}
