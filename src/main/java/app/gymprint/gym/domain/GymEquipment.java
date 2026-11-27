package app.gymprint.gym.domain;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Gerät im Bestand eines Gyms (#83, docs/02 §3.3 „GymEquipment“, FA-GYM-03, FA-GYM-04): Verweis auf den
 * Gerätedatensatz, Anzahl, Bereich und Gewichtswerte. Die Gewichtswerte stehen wirksam hier; ein Wert ohne Kennzeichen
 * „abweichend“ folgt jeder Änderung am Datensatz, ein abweichender bleibt (FR-19). „Ungeprüft“ heißt: noch nie bestätigt
 * ({@code lastConfirmedAt} leer), etwa nach einer Kopie (FA-GYM-07).
 */
@Entity
@Table(name = "gym_equipment")
public class GymEquipment extends AbstractEntity {

    @Column(name = "gym_id", nullable = false)
    private UUID gymId;

    @Column(name = "equipment_model_id", nullable = false)
    private UUID modelId;

    @Column(name = "quantity", nullable = false)
    private int quantity = 1;

    @Column(name = "area", length = 100)
    private String area;

    @Column(name = "weight_min", precision = 7, scale = 2)
    private BigDecimal weightMin;

    @Column(name = "weight_max", precision = 7, scale = 2)
    private BigDecimal weightMax;

    @Column(name = "weight_step", precision = 7, scale = 2)
    private BigDecimal weightStep;

    @Column(name = "weight_min_custom", nullable = false)
    private boolean weightMinCustom;

    @Column(name = "weight_max_custom", nullable = false)
    private boolean weightMaxCustom;

    @Column(name = "weight_step_custom", nullable = false)
    private boolean weightStepCustom;

    @Convert(converter = EquipmentEnums.EquipmentStatusConverter.class)
    @Column(name = "status", nullable = false, length = 16)
    private EquipmentStatus status = EquipmentStatus.AVAILABLE;

    @Column(name = "status_changed_at")
    private Instant statusChangedAt;

    @Column(name = "last_confirmed_at")
    private Instant lastConfirmedAt;

    @Column(name = "report_changed_at")
    private Instant reportChangedAt;

    /** Nur für JPA. */
    protected GymEquipment() {}

    /** Neues Gerät mit den Gewichtswerten des Datensatzes (nicht abweichend). */
    public GymEquipment(UUID id, UUID gymId, EquipmentModel model) {
        super(id);
        this.gymId = Objects.requireNonNull(gymId, "gymId");
        this.modelId = model.getId();
        this.weightMin = model.getWeightMin();
        this.weightMax = model.getWeightMax();
        this.weightStep = model.getWeightStep();
    }

    public UUID getGymId() {
        return gymId;
    }

    public UUID getModelId() {
        return modelId;
    }

    public int getQuantity() {
        return quantity;
    }

    public void changeQuantity(int quantity) {
        this.quantity = quantity;
    }

    public String getArea() {
        return area;
    }

    public void changeArea(String area) {
        this.area = area;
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

    public boolean isWeightMinCustom() {
        return weightMinCustom;
    }

    public boolean isWeightMaxCustom() {
        return weightMaxCustom;
    }

    public boolean isWeightStepCustom() {
        return weightStepCustom;
    }

    /** Eigener Wert: abweichend. {@code null} heißt „wieder wie der Datensatz“. */
    public void changeWeightMin(BigDecimal value, EquipmentModel model) {
        this.weightMinCustom = value != null;
        this.weightMin = value != null ? value : model.getWeightMin();
    }

    public void changeWeightMax(BigDecimal value, EquipmentModel model) {
        this.weightMaxCustom = value != null;
        this.weightMax = value != null ? value : model.getWeightMax();
    }

    public void changeWeightStep(BigDecimal value, EquipmentModel model) {
        this.weightStepCustom = value != null;
        this.weightStep = value != null ? value : model.getWeightStep();
    }

    /** Übernimmt Werte und Kennzeichen eines anderen Geräts (Kopie eines Gyms). */
    public void copyValuesFrom(GymEquipment source) {
        this.quantity = source.quantity;
        this.area = source.area;
        this.weightMin = source.weightMin;
        this.weightMax = source.weightMax;
        this.weightStep = source.weightStep;
        this.weightMinCustom = source.weightMinCustom;
        this.weightMaxCustom = source.weightMaxCustom;
        this.weightStepCustom = source.weightStepCustom;
    }

    public EquipmentStatus getStatus() {
        return status;
    }

    public void changeStatus(EquipmentStatus status, Instant now) {
        if (this.status != status) {
            this.status = status;
            this.statusChangedAt = now;
        }
    }

    public Instant getStatusChangedAt() {
        return statusChangedAt;
    }

    public Instant getLastConfirmedAt() {
        return lastConfirmedAt;
    }

    public void confirmed(Instant now) {
        this.lastConfirmedAt = now;
    }

    /**
     * Bestätigung zu einem früheren Zeitpunkt (aus einem Training abgeleitet, #87): „zuletzt bestätigt“ geht nie
     * zurück. Liefert, ob sich der Wert geändert hat.
     */
    public boolean confirmedAt(Instant at) {
        if (lastConfirmedAt != null && !at.isAfter(lastConfirmedAt)) {
            return false;
        }
        this.lastConfirmedAt = at;
        return true;
    }

    /** Noch nie bestätigt (z. B. aus einer Kopie übernommen); nur diese nimmt „Entfernen“ sofort heraus. */
    public boolean isUnverified() {
        return lastConfirmedAt == null;
    }

    /**
     * „Ungeprüft“ beim Lesen (FA-GYM-12): noch nie oder vor mehr als {@code unverifiedAfter} zuletzt bestätigt.
     */
    public boolean isUnverified(Instant now, java.time.Duration unverifiedAfter) {
        return lastConfirmedAt == null || lastConfirmedAt.isBefore(now.minus(unverifiedAfter));
    }

    /** Die offenen Meldungen haben sich geändert (#87): Version steigt, alle Mitglieder sehen den neuen Stand. */
    public void reportsChanged(Instant now) {
        this.reportChangedAt = now;
    }

    public Instant getReportChangedAt() {
        return reportChangedAt;
    }
}
