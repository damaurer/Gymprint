package app.gymprint.gym.domain;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Meldung „defekt“ oder „nicht mehr da“ zu einem Gerät (#83, #87, docs/02 §3.3 „EquipmentStatusReport“, E-18). Sie gilt
 * für die meldende Person sofort; wirksam für alle wird sie durch eine zweite Person oder nach der Wartezeit ohne
 * Widerspruch ({@code EquipmentReports}). Zustände: offen ({@code effectiveAt} und {@code closedAt} leer), wirksam
 * ({@code effectiveAt} gesetzt), widersprochen ({@code disputed}, geschlossen) und erledigt (geschlossen, etwa „wieder
 * verfügbar“). Die meldende Person ist nur intern bekannt.
 */
@Entity
@Table(name = "equipment_status_report")
public class EquipmentStatusReport extends AbstractEntity {

    @Column(name = "gym_equipment_id", nullable = false)
    private UUID gymEquipmentId;

    @Column(name = "reported_by")
    private UUID reportedBy;

    @Convert(converter = EquipmentEnums.EquipmentStatusConverter.class)
    @Column(name = "reported_status", nullable = false, length = 16)
    private EquipmentStatus reportedStatus;

    @Column(name = "reported_at", nullable = false)
    private Instant reportedAt;

    @Column(name = "effective_at")
    private Instant effectiveAt;

    @Column(name = "confirmations", nullable = false)
    private int confirmations;

    @Column(name = "disputed", nullable = false)
    private boolean disputed;

    @Column(name = "closed_at")
    private Instant closedAt;

    /** Nur für JPA. */
    protected EquipmentStatusReport() {}

    public EquipmentStatusReport(UUID id, UUID gymEquipmentId, UUID reportedBy, EquipmentStatus reportedStatus, Instant reportedAt) {
        super(id);
        if (reportedStatus == EquipmentStatus.AVAILABLE) {
            throw new IllegalArgumentException("reportedStatus");
        }
        this.gymEquipmentId = Objects.requireNonNull(gymEquipmentId, "gymEquipmentId");
        this.reportedBy = reportedBy;
        this.reportedStatus = reportedStatus;
        this.reportedAt = Objects.requireNonNull(reportedAt, "reportedAt");
    }

    public UUID getGymEquipmentId() {
        return gymEquipmentId;
    }

    public UUID getReportedBy() {
        return reportedBy;
    }

    public EquipmentStatus getReportedStatus() {
        return reportedStatus;
    }

    /** Die meldende Person ändert ihre offene Meldung (z. B. erst „defekt“, dann „nicht mehr da“). */
    public void changeReportedStatus(EquipmentStatus status, Instant now) {
        this.reportedStatus = status;
        this.reportedAt = now;
    }

    public Instant getReportedAt() {
        return reportedAt;
    }

    public Instant getEffectiveAt() {
        return effectiveAt;
    }

    public int getConfirmations() {
        return confirmations;
    }

    public boolean isDisputed() {
        return disputed;
    }

    public Instant getClosedAt() {
        return closedAt;
    }

    /** Erledigt, z. B. weil das Gerät „wieder verfügbar“ ist. */
    public void close(Instant now) {
        this.closedAt = now;
    }

    /** Offen: weder wirksam noch geschlossen. */
    public boolean isOpen() {
        return effectiveAt == null && closedAt == null;
    }

    /** Wirksam für alle; {@code confirmations} = weitere Personen, die dasselbe gemeldet haben. */
    public void effective(Instant now, int confirmations) {
        this.effectiveAt = now;
        this.confirmations = confirmations;
    }

    /** Eine andere Person hat innerhalb der Frist widersprochen („Ja“, „Läuft wieder“, erfolgreiche Übung). */
    public void dispute(Instant now) {
        this.disputed = true;
        this.closedAt = now;
    }
}
