package app.gymprint.gym.domain;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.gym.domain.EquipmentEnums.ModelStatus;
import app.gymprint.gym.domain.EquipmentEnums.Origin;
import app.gymprint.gym.domain.EquipmentEnums.ReviewState;
import app.gymprint.gym.domain.EquipmentEnums.WeightKind;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderBy;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import org.hibernate.annotations.BatchSize;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

/**
 * Gerätedatensatz (#83, docs/02 §3.3 „EquipmentModel“, FA-GYM-31, FA-GYM-32): von einem Mitglied einmal erfasst, von
 * allen Gyms gewählt. Keine {@code OwnedEntity}; „angelegt von“ ist nur intern und wird bei der Kontolöschung geleert.
 * Hersteller und Modell sind im MVP freier Text (FA-HERST-06); Herstellertabelle, externe ID und Artikelnummer kommen in
 * Ausbaustufe 2 als neue Spalten dazu.
 *
 * <p>Verstellbare Punkte und Übungen hängen als Elementlisten am Datensatz. Übungen kommen nur hinzu; entfernen dürfen
 * sie nur Administratoren (#90). Ohne Übung trägt der Datensatz „Übungen fehlen“ und zählt nicht für die
 * Ausführbarkeit.
 */
@Entity
@Table(name = "equipment_model")
public class EquipmentModel extends AbstractEntity {

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    @Column(name = "type_id", nullable = false, length = 40)
    private String typeId;

    @Column(name = "manufacturer_text", length = 200)
    private String manufacturerText;

    @Column(name = "model_text", length = 200)
    private String modelText;

    @Convert(converter = EquipmentEnums.WeightKindConverter.class)
    @Column(name = "weight_kind", length = 16)
    private WeightKind weightKind;

    @Column(name = "weight_min", precision = 7, scale = 2)
    private BigDecimal weightMin;

    @Column(name = "weight_max", precision = 7, scale = 2)
    private BigDecimal weightMax;

    @Column(name = "weight_step", precision = 7, scale = 2)
    private BigDecimal weightStep;

    @Convert(converter = EquipmentEnums.ModelStatusConverter.class)
    @Column(name = "status", nullable = false, length = 16)
    private ModelStatus status = ModelStatus.CURRENT;

    @Convert(converter = EquipmentEnums.OriginConverter.class)
    @Column(name = "origin", nullable = false, length = 16)
    private Origin origin = Origin.MEMBER;

    @Convert(converter = EquipmentEnums.ReviewStateConverter.class)
    @Column(name = "review_status", nullable = false, length = 16)
    private ReviewState reviewStatus = ReviewState.UNREVIEWED;

    @Column(name = "created_by")
    private UUID createdBy;

    @Column(name = "merged_into_id")
    private UUID mergedIntoId;

    /**
     * Feiner Gerätetyp (#132, ADR 0104), leer bis zur Freigabe in der Prüfliste; bis dahin gilt nur die grobe Art. Nur
     * die Administration setzt ihn ({@code EquipmentCatalogStore.assignDeviceType}), daher hier nur lesend.
     */
    @Column(name = "device_type_id", length = 60, insertable = false, updatable = false)
    private String deviceTypeId;

    /** Hersteller aus dem Katalog (#132), sonst leer; der freie Text bleibt daneben stehen. Nur lesend wie oben. */
    @Column(name = "manufacturer_id", insertable = false, updatable = false)
    private UUID manufacturerId;

    /** Quelle der Herstellerdaten (#133), sonst leer; schreibt nur die Herstellerabfrage. */
    @Column(name = "source_id", insertable = false, updatable = false)
    private UUID sourceId;

    /** Stand der Herstellerdaten (FA-HERST-07): Datum der Datei bzw. des Laufs, der das Modell zuletzt geändert hat. */
    @Column(name = "source_as_of", insertable = false, updatable = false)
    private java.time.LocalDate sourceAsOf;

    /** Von einer Quelle angelegt, aber unwirksam bis zur Freigabe in der Prüfliste (FA-HERST-05). */
    @Column(name = "catalog_hold", insertable = false, updatable = false)
    private boolean catalogHold;

    @Column(name = "search_name", nullable = false)
    private String searchName;

    @Column(name = "search_manufacturer", nullable = false)
    private String searchManufacturer;

    @Column(name = "search_text", nullable = false)
    private String searchText;

    @ElementCollection
    @BatchSize(size = 50)
    @CollectionTable(name = "equipment_model_adjustment", joinColumns = @JoinColumn(name = "equipment_model_id"))
    @OrderColumn(name = "position")
    private List<Adjustment> adjustments = new ArrayList<>();

    @ElementCollection
    @BatchSize(size = 50)
    @CollectionTable(name = "equipment_model_exercise", joinColumns = @JoinColumn(name = "equipment_model_id"))
    @OrderBy("addedAt, exerciseId")
    private Set<ModelExercise> exercises = new LinkedHashSet<>();

    /** Verstellbarer Punkt wie „Sitzhöhe“ mit Stufen bzw. Wertebereich als Text („1–12“). */
    @Embeddable
    public record Adjustment(@Column(name = "name", nullable = false, length = 100) String name, @Column(name = "steps", length = 100) String steps) {}

    /** Übung am Gerät mit Herkunft ({@code member} im MVP); {@code addedBy} nur intern. */
    @Embeddable
    public static class ModelExercise {

        @Column(name = "exercise_id", nullable = false)
        private UUID exerciseId;

        @Column(name = "origin", nullable = false, length = 16)
        private String origin;

        @Column(name = "added_at", nullable = false)
        private Instant addedAt;

        @Column(name = "added_by")
        private UUID addedBy;

        protected ModelExercise() {}

        public ModelExercise(UUID exerciseId, Instant addedAt, UUID addedBy) {
            this.exerciseId = Objects.requireNonNull(exerciseId, "exerciseId");
            this.origin = Origin.MEMBER.wire();
            this.addedAt = Objects.requireNonNull(addedAt, "addedAt");
            this.addedBy = addedBy;
        }

        public UUID getExerciseId() {
            return exerciseId;
        }

        public String getOrigin() {
            return origin;
        }

        public Instant getAddedAt() {
            return addedAt;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof ModelExercise that && exerciseId.equals(that.exerciseId);
        }

        @Override
        public int hashCode() {
            return exerciseId.hashCode();
        }
    }

    /** Nur für JPA. */
    protected EquipmentModel() {}

    public EquipmentModel(UUID id, String name, EquipmentType type, UUID createdBy) {
        super(id);
        this.name = Objects.requireNonNull(name, "name");
        this.typeId = type.id();
        this.createdBy = createdBy;
        indexSearch();
    }

    /** Setzt die Suchspalten aus Bezeichnung, Hersteller- und Modelltext; jede Änderung daran ruft es auf. */
    private void indexSearch() {
        SearchColumns columns = searchColumns(name, manufacturerText, modelText);
        this.searchName = columns.name();
        this.searchManufacturer = columns.manufacturer();
        this.searchText = columns.text();
    }

    /** Suchspalten eines Datensatzes; auch für Datensätze, die per JDBC entstehen (Herstellerabfrage, #133). */
    public record SearchColumns(String name, String manufacturer, String text) {}

    public static SearchColumns searchColumns(String name, String manufacturerText, String modelText) {
        String searchName = GymSearchText.normalize(name);
        StringBuilder text = new StringBuilder(searchName);
        for (String part : new String[] { manufacturerText, modelText }) {
            String normalized = GymSearchText.normalize(part);
            if (!normalized.isEmpty()) {
                text.append(' ').append(normalized);
            }
        }
        return new SearchColumns(searchName, GymSearchText.normalize(manufacturerText), text.toString().strip());
    }

    public String getName() {
        return name;
    }

    public void changeName(String name) {
        this.name = Objects.requireNonNull(name, "name");
        indexSearch();
    }

    public EquipmentType getType() {
        return EquipmentType.of(typeId).orElseThrow();
    }

    public void changeType(EquipmentType type) {
        this.typeId = type.id();
    }

    public String getManufacturerText() {
        return manufacturerText;
    }

    public void changeManufacturerText(String manufacturerText) {
        this.manufacturerText = manufacturerText;
        indexSearch();
    }

    public String getModelText() {
        return modelText;
    }

    public void changeModelText(String modelText) {
        this.modelText = modelText;
        indexSearch();
    }

    public WeightKind getWeightKind() {
        return weightKind;
    }

    public void changeWeightKind(WeightKind weightKind) {
        this.weightKind = weightKind;
    }

    public BigDecimal getWeightMin() {
        return weightMin;
    }

    public BigDecimal getWeightMax() {
        return weightMax;
    }

    public BigDecimal getWeightStep() {
        return weightStep;
    }

    public void changeWeights(BigDecimal min, BigDecimal max, BigDecimal step) {
        this.weightMin = min;
        this.weightMax = max;
        this.weightStep = step;
    }

    public ModelStatus getStatus() {
        return status;
    }

    public Origin getOrigin() {
        return origin;
    }

    public ReviewState getReviewStatus() {
        return reviewStatus;
    }

    public UUID getCreatedBy() {
        return createdBy;
    }

    public String getSearchName() {
        return searchName;
    }

    public String getSearchManufacturer() {
        return searchManufacturer;
    }

    public List<Adjustment> getAdjustments() {
        return List.copyOf(adjustments);
    }

    public void replaceAdjustments(List<Adjustment> adjustments) {
        this.adjustments.clear();
        this.adjustments.addAll(adjustments);
    }

    public List<ModelExercise> getExercises() {
        return List.copyOf(exercises);
    }

    public boolean hasExercise(UUID exerciseId) {
        return exercises.stream().anyMatch(exercise -> exercise.getExerciseId().equals(exerciseId));
    }

    /** Fügt eine Übung hinzu; schon vorhandene ändern nichts. */
    public boolean addExercise(UUID exerciseId, Instant now, UUID addedBy) {
        return exercises.add(new ModelExercise(exerciseId, now, addedBy));
    }

    /** Ohne Übung: „Übungen fehlen“, zählt nicht für die Ausführbarkeit (FA-GYM-31). */
    public String getDeviceTypeId() {
        return deviceTypeId;
    }

    public UUID getManufacturerId() {
        return manufacturerId;
    }

    public UUID getSourceId() {
        return sourceId;
    }

    public java.time.LocalDate getSourceAsOf() {
        return sourceAsOf;
    }

    public boolean isCatalogHold() {
        return catalogHold;
    }

    public boolean exercisesMissing() {
        return exercises.isEmpty();
    }

    /** Übung entfernen; nur die Administration (#90, FA-GYM-32). */
    public boolean removeExercise(UUID exerciseId) {
        return exercises.removeIf(exercise -> exercise.getExerciseId().equals(exerciseId));
    }

    public UUID getMergedIntoId() {
        return mergedIntoId;
    }

    /** Geräteprüfung (#90): freigeben. Verworfene und zusammengeführte lassen sich nicht mehr prüfen. */
    public void approve() {
        requireReviewable();
        this.reviewStatus = ReviewState.REVIEWED;
    }

    /** Geräteprüfung (#90): verwerfen; ob der Datensatz noch genutzt wird, prüft der Dienst. */
    public void discard() {
        requireReviewable();
        this.reviewStatus = ReviewState.DISCARDED;
    }

    /** Geräteprüfung (#90): in {@code targetId} zusammengeführt. */
    public void mergeInto(UUID targetId) {
        requireReviewable();
        if (targetId == null || targetId.equals(getId())) {
            throw new IllegalStateException("target");
        }
        this.reviewStatus = ReviewState.MERGED;
        this.mergedIntoId = targetId;
    }

    /** Noch prüf- und änderbar (nicht verworfen, nicht zusammengeführt)? */
    public boolean isReviewable() {
        return reviewStatus == ReviewState.UNREVIEWED || reviewStatus == ReviewState.REVIEWED;
    }

    private void requireReviewable() {
        if (!isReviewable()) {
            throw new IllegalStateException("not reviewable");
        }
    }
}
