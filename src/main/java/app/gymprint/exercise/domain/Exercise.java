package app.gymprint.exercise.domain;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.domain.OptionallyOwned;
import app.gymprint.exercise.domain.WireValueConverters.CategoryConverter;
import app.gymprint.exercise.domain.WireValueConverters.DescriptionGapConverter;
import app.gymprint.exercise.domain.WireValueConverters.DescriptionOriginConverter;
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
import java.time.Instant;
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
 *
 * <p><b>Eigene Übungen</b> (#56, ADR 0031) haben einen Eigentümer, Herkunft {@link ExerciseOrigin#MEMBER} und
 * Sichtbarkeit {@link ExerciseVisibility#PRIVATE}; ihre Slug-ID ist {@code ex-<uuid>}. Nach dem Vorschlag für alle
 * sind sie öffentlich und ungeprüft und für die Person nicht mehr änderbar; der Eigentümer bleibt, bis sie ihr Konto
 * löscht.
 */
@Entity
@Table(name = "exercise")
public class Exercise extends AbstractEntity implements OptionallyOwned {

    private static final String LIBRARY_NAMESPACE = "gymprint:exercise:";

    /** Quelle und Lizenz eigener Übungen und Vorschläge von Mitgliedern. */
    public static final String MEMBER_SOURCE = "member";

    /** Quelle und Lizenz von Übungen, die die Administration selbst anlegt (#57). */
    public static final String CURATED_SOURCE = "gymprint";

    /** Quelle und Lizenz von Übungen, die der KI-Trainer per Websuche ergänzt (#102): Text in eigenen Worten. */
    public static final String AGENT_SOURCE = "agent";

    /** Höchstens so viele Quellenlinks je Übung, je höchstens {@link #MAX_SOURCE_LINK} Zeichen. */
    public static final int MAX_SOURCE_LINKS = 5;

    public static final int MAX_SOURCE_LINK = 500;

    public static final int MAX_NAME = 120;
    public static final int MAX_DESCRIPTION = 4000;

    /** Eigentümer einer eigenen Übung oder eines Vorschlags; beim Grundbestand und nach Kontolöschung leer. */
    @Column(name = "owner_id")
    private UUID ownerId;

    /** Zeitpunkte je Feld für „neuester gewinnt“ ({@code FieldClocks}); nur bei eigenen Übungen. */
    @Column(name = "field_clock")
    private String fieldClock;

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

    /** Herkunft der deutschen Beschreibung (#104, ADR 0077); nur beim Grundbestand, sonst leer. */
    @Convert(converter = DescriptionOriginConverter.class)
    @Column(name = "description_de_origin")
    private DescriptionOrigin descriptionDeOrigin;

    @Convert(converter = DescriptionOriginConverter.class)
    @Column(name = "description_en_origin")
    private DescriptionOrigin descriptionEnOrigin;

    /**
     * Die Administration hat über die deutsche Beschreibung entschieden (freigegeben, bearbeitet oder verworfen); ein
     * späterer Import überschreibt sie dann nicht (#104, ADR 0077).
     */
    @Column(name = "description_de_reviewed_at")
    private Instant descriptionDeReviewedAt;

    @Column(name = "description_en_reviewed_at")
    private Instant descriptionEnReviewedAt;

    /** Grund, warum der Stapellauf keine Beschreibung liefern konnte (#104); leer, wenn keiner vermerkt ist. */
    @Convert(converter = DescriptionGapConverter.class)
    @Column(name = "description_gap")
    private DescriptionGap descriptionGap;

    @ElementCollection
    @CollectionTable(name = "exercise_alias", joinColumns = @JoinColumn(name = "exercise_id"))
    @OrderColumn(name = "position")
    @Column(name = "alias", nullable = false)
    private List<String> aliases = new ArrayList<>();

    /** Links der Webseiten, aus denen der Trainer die Übung ergänzt hat (#102, FA-EXER-12); nur Adressen. */
    @ElementCollection
    @CollectionTable(name = "exercise_source_link", joinColumns = @JoinColumn(name = "exercise_id"))
    @OrderColumn(name = "position")
    @Column(name = "url", nullable = false)
    private List<String> sourceLinks = new ArrayList<>();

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

    /** Zeitpunkt des Vorschlags für alle (#57: Alter in der Prüfliste); leer beim Grundbestand. */
    @Column(name = "proposed_at")
    private Instant proposedAt;

    /**
     * Die Administration hat die Übung angelegt oder geändert (#57, ADR 0032); ein späterer Import der Übungsdatei
     * lässt sie dann unverändert, damit Korrekturen ihn überstehen.
     */
    @Column(name = "curated_at")
    private Instant curatedAt;

    /** Nur für JPA. */
    protected Exercise() {}

    private Exercise(UUID id) {
        super(id);
    }

    private Exercise(UUID id, UUID ownerId) {
        super(id);
        this.ownerId = java.util.Objects.requireNonNull(ownerId, "ownerId");
        this.slug = memberSlug(id);
        this.origin = ExerciseOrigin.MEMBER;
        this.visibility = ExerciseVisibility.PRIVATE;
        this.reviewStatus = ReviewStatus.UNREVIEWED;
        this.active = true;
        this.source = MEMBER_SOURCE;
        this.license = MEMBER_SOURCE;
        this.nameDe = "";
        this.nameEn = "";
        this.searchText = "";
    }

    /**
     * Neue eigene Übung, noch ohne Angaben; Pflichtfelder kommen über die {@code change…}-Methoden, geprüft wird vor
     * dem Speichern mit {@link #missingRequiredFields()}.
     */
    public static Exercise member(UUID id, UUID ownerId) {
        return new Exercise(id, ownerId);
    }

    /**
     * Neue Übung für alle aus der Administration (#57): Herkunft Grundbestand, geprüft, ohne Eigentümer. Die UUID ist
     * zufällig und die Slug-ID {@code ex-<uuid>}, damit sie nie mit einer künftigen Übung der Datei kollidiert; als
     * Korrektur der Administration lässt sie der Import unverändert.
     */
    public static Exercise curated(UUID id, Instant now) {
        Exercise exercise = new Exercise(id);
        exercise.slug = memberSlug(id);
        exercise.origin = ExerciseOrigin.LIBRARY;
        exercise.visibility = ExerciseVisibility.PUBLIC;
        exercise.reviewStatus = ReviewStatus.REVIEWED;
        exercise.active = true;
        exercise.source = CURATED_SOURCE;
        exercise.license = CURATED_SOURCE;
        exercise.nameDe = "";
        exercise.nameEn = "";
        exercise.searchText = "";
        exercise.curatedAt = now;
        return exercise;
    }

    /** Slug-ID einer eigenen Übung; eindeutig über alle, weil die UUID es ist, und nie gleich einer des Grundbestands. */
    public static String memberSlug(UUID id) {
        return "ex-" + id;
    }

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

    public String getDescription(DescriptionLanguage language) {
        return language == DescriptionLanguage.DE ? descriptionDe : descriptionEn;
    }

    public DescriptionOrigin getDescriptionOrigin(DescriptionLanguage language) {
        return language == DescriptionLanguage.DE ? descriptionDeOrigin : descriptionEnOrigin;
    }

    public Instant getDescriptionReviewedAt(DescriptionLanguage language) {
        return language == DescriptionLanguage.DE ? descriptionDeReviewedAt : descriptionEnReviewedAt;
    }

    public DescriptionGap getDescriptionGap() {
        return descriptionGap;
    }

    /** Automatisch erzeugt und noch nicht von der Administration entschieden: Hinweis in {@code UebungDetail}. */
    public boolean isDescriptionUnreviewed(DescriptionLanguage language) {
        DescriptionOrigin origin = getDescriptionOrigin(language);
        return getDescription(language) != null && origin != null && origin.automatic() && getDescriptionReviewedAt(language) == null;
    }

    /** Freigeben (#104): Der Text bleibt, wie er ist, und übersteht spätere Importe. */
    public void approveDescription(DescriptionLanguage language, Instant now) {
        if (!isDescriptionUnreviewed(language)) {
            throw new IllegalStateException("nichts freizugeben");
        }
        setDescription(language, getDescription(language), getDescriptionOrigin(language), now);
    }

    /**
     * Bearbeiten (#104): neuer Text der Administration, gilt als geprüft. Nur beim Grundbestand, denn nur dort gibt es
     * eine Herkunft je Text.
     */
    public void editDescription(DescriptionLanguage language, String text, Instant now) {
        if (origin != ExerciseOrigin.LIBRARY || text == null || text.isBlank()) {
            throw new IllegalStateException("nicht bearbeitbar");
        }
        setDescription(language, text.strip(), DescriptionOrigin.EDITED, now);
        if (descriptionDe != null && descriptionEn != null) {
            descriptionGap = null;
        }
    }

    /**
     * Verwerfen (#104): Der automatische Text entfällt; es gilt wieder der Text der anderen Sprache bzw. keiner. Die
     * Entscheidung übersteht spätere Importe.
     */
    public void discardDescription(DescriptionLanguage language, Instant now) {
        if (!isDescriptionUnreviewed(language)) {
            throw new IllegalStateException("nichts zu verwerfen");
        }
        setDescription(language, null, null, now);
    }

    /** Korrektur der Administration über das Formular (#57): ein geänderter Text gilt als bearbeitet und geprüft. */
    public void markDescriptionEdited(DescriptionLanguage language, Instant now) {
        if (origin == ExerciseOrigin.LIBRARY) {
            String text = getDescription(language);
            setDescription(language, text, text == null ? null : DescriptionOrigin.EDITED, now);
        }
    }

    private void setDescription(DescriptionLanguage language, String text, DescriptionOrigin textOrigin, Instant reviewedAt) {
        if (language == DescriptionLanguage.DE) {
            descriptionDe = text;
            descriptionDeOrigin = textOrigin;
            descriptionDeReviewedAt = reviewedAt;
        } else {
            descriptionEn = text;
            descriptionEnOrigin = textOrigin;
            descriptionEnReviewedAt = reviewedAt;
        }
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

    @Override
    public UUID getOwnerId() {
        return ownerId;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }

    /** Eigene, nicht vorgeschlagene Übung: nur dann darf die Person sie ändern und löschen. */
    public boolean isPrivate() {
        return visibility == ExerciseVisibility.PRIVATE;
    }

    public void changeNameDe(String nameDe) {
        this.nameDe = nameDe;
        refreshSearchText();
    }

    public void changeNameEn(String nameEn) {
        this.nameEn = nameEn;
        refreshSearchText();
    }

    public void changeDescriptionDe(String descriptionDe) {
        this.descriptionDe = descriptionDe;
    }

    public void changeDescriptionEn(String descriptionEn) {
        this.descriptionEn = descriptionEn;
    }

    public void changeAliases(List<String> aliases) {
        replace(this.aliases, aliases);
        refreshSearchText();
    }

    public void changeCategory(Category category) {
        this.category = category;
    }

    public void changeMovementPattern(MovementPattern movementPattern) {
        this.movementPattern = movementPattern;
    }

    public void changeEquipment(Equipment equipment) {
        this.equipment = equipment;
    }

    /** Hauptmuskelgruppe zuerst. */
    public void changeMuscleGroups(List<MuscleGroup> muscleGroups) {
        replace(this.muscleGroups, muscleGroups);
    }

    public void changeDifficulty(Difficulty difficulty) {
        this.difficulty = difficulty;
    }

    public void changeDefaultTrackingType(TrackingType defaultTrackingType) {
        this.defaultTrackingType = defaultTrackingType;
    }

    public void changeTrackingTypes(List<TrackingType> trackingTypes) {
        replace(this.trackingTypes, trackingTypes);
    }

    public void changeUnilateral(boolean unilateral) {
        this.unilateral = unilateral;
    }

    /** Für alle vorschlagen (FA-EXER-10): sofort für alle auffindbar, ungeprüft, bis die Administration prüft (#57). */
    public void propose(Instant now) {
        if (!isPrivate() || reviewStatus == ReviewStatus.REJECTED) {
            throw new IllegalStateException("schon vorgeschlagen oder abgelehnt");
        }
        this.visibility = ExerciseVisibility.PUBLIC;
        this.reviewStatus = ReviewStatus.UNREVIEWED;
        this.proposedAt = now;
    }

    /**
     * Vom KI-Trainer ergänzt (#102, FA-EXER-12): Herkunft Agent mit den Quellenlinks, sofort für alle vorgeschlagen
     * und ungeprüft wie {@link #propose}; erscheint in der Prüfliste der Administration.
     */
    public void proposeFromCoach(List<String> links, Instant now) {
        if (!isPrivate() || origin != ExerciseOrigin.MEMBER) {
            throw new IllegalStateException("nur neue eigene Übungen");
        }
        this.origin = ExerciseOrigin.AGENT;
        this.source = AGENT_SOURCE;
        this.license = AGENT_SOURCE;
        replace(sourceLinks, links.stream().limit(MAX_SOURCE_LINKS).toList());
        propose(now);
    }

    public List<String> getSourceLinks() {
        return Collections.unmodifiableList(sourceLinks);
    }

    public Instant getProposedAt() {
        return proposedAt;
    }

    public Instant getCuratedAt() {
        return curatedAt;
    }

    /** Wartet auf die Prüfung der Administration: Vorschlag eines Mitglieds oder des Agenten, für alle, ungeprüft. */
    public boolean isAwaitingReview() {
        return origin != ExerciseOrigin.LIBRARY && visibility == ExerciseVisibility.PUBLIC && reviewStatus == ReviewStatus.UNREVIEWED;
    }

    /** Die Administration hat geändert (#57); Übungen des Grundbestands lässt ein späterer Import dann unverändert. */
    public void markCurated(Instant now) {
        if (origin == ExerciseOrigin.LIBRARY) {
            this.curatedAt = now;
        }
    }

    /** Freigeben (FA-ADM-01): Prüfstatus „geprüft“. */
    public void approve() {
        if (visibility != ExerciseVisibility.PUBLIC || reviewStatus == ReviewStatus.MERGED || reviewStatus == ReviewStatus.REJECTED) {
            throw new IllegalStateException("nicht freigebbar");
        }
        this.reviewStatus = ReviewStatus.REVIEWED;
    }

    /**
     * Ablehnen (FA-ADM-01): Für den Ersteller bleibt die Übung als eigene erhalten (wieder privat und änderbar, aber
     * nicht erneut vorschlagbar), für alle anderen ist sie unsichtbar. Ohne Ersteller (Konto gelöscht) bleibt sie für
     * alle, aber deaktiviert, damit Pläne anderer sie weiter lesen.
     */
    public void reject() {
        if (!isAwaitingReview() && !(visibility == ExerciseVisibility.PUBLIC && reviewStatus == ReviewStatus.REVIEWED && origin != ExerciseOrigin.LIBRARY)) {
            throw new IllegalStateException("nicht ablehnbar");
        }
        this.reviewStatus = ReviewStatus.REJECTED;
        if (ownerId != null) {
            this.visibility = ExerciseVisibility.PRIVATE;
        } else {
            this.active = false;
        }
    }

    /** Zusammengeführt in {@code target} (FA-EXER-09): bleibt für Pläne und Historie lesbar, der Client leitet um. */
    public void mergeInto(UUID target) {
        if (visibility != ExerciseVisibility.PUBLIC || reviewStatus == ReviewStatus.MERGED || getId().equals(target)) {
            throw new IllegalStateException("nicht zusammenführbar");
        }
        this.reviewStatus = ReviewStatus.MERGED;
        this.mergedIntoId = java.util.Objects.requireNonNull(target, "target");
    }

    /** Deaktivieren oder wieder aktivieren (nie löschen): deaktivierte bleiben in Plänen und Historie lesbar. */
    public void changeActive(boolean active) {
        this.active = active;
    }

    /**
     * Pflichtfelder, die fehlen oder nicht zusammenpassen, als Feldnamen wie im Sync-Protokoll; leer, wenn die Übung
     * gespeichert werden darf. Ein Name genügt nicht für beide Sprachen: Der Client übernimmt ihn in die andere.
     */
    public List<String> missingRequiredFields() {
        List<String> missing = new ArrayList<>();
        if (nameDe == null || nameDe.isBlank()) {
            missing.add("nameDe");
        }
        if (nameEn == null || nameEn.isBlank()) {
            missing.add("nameEn");
        }
        if (category == null) {
            missing.add("category");
        }
        if (movementPattern == null) {
            missing.add("movementPattern");
        }
        if (equipment == null) {
            missing.add("equipment");
        }
        if (muscleGroups.isEmpty()) {
            missing.add("muscleGroups");
        }
        if (defaultTrackingType == null) {
            missing.add("defaultTrackingType");
        }
        if (trackingTypes.isEmpty() || (defaultTrackingType != null && !trackingTypes.contains(defaultTrackingType))) {
            missing.add("trackingTypes");
        }
        return missing;
    }

    private void refreshSearchText() {
        this.searchText = ExerciseSearchText.of(nameDe, nameEn, aliases);
    }

    private static <T> void replace(List<T> target, List<T> values) {
        if (!target.equals(values)) {
            target.clear();
            target.addAll(values);
        }
    }

    /** Für alle sichtbar und auffindbar: öffentlich, aktiv, nicht abgelehnt und nicht zusammengeführt. */
    public boolean isListedForEveryone() {
        return visibility == ExerciseVisibility.PUBLIC && active && (reviewStatus == ReviewStatus.REVIEWED || reviewStatus == ReviewStatus.UNREVIEWED);
    }
}
