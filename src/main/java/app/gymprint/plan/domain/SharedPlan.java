package app.gymprint.plan.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Link auf einen geteilten Plan (#62, docs/02 §3.3, ADR 0036). Das Token erzeugt das Gerät; gespeichert ist nur seine
 * SHA-256-Prüfsumme. Die Momentaufnahme hält den Plan beim Registrieren samt Definitionen der verwendeten eigenen
 * Übungen, als JSON-Text; spätere Änderungen am Plan wirken nicht auf sie (FR-10). Nach dem Anlegen ändert sich nur
 * noch {@code revoked}, und nur von {@code false} nach {@code true}.
 */
@Entity
@Table(name = "shared_plan")
public class SharedPlan extends OwnedEntity {

    public static final int MAX_NOTE = 200;

    @Column(name = "plan_id", nullable = false, updatable = false)
    private UUID planId;

    @Column(name = "token_hash", nullable = false, updatable = false)
    private String tokenHash;

    @Column(name = "snapshot", nullable = false, updatable = false)
    private String snapshot;

    @Column(name = "note", updatable = false)
    private String note;

    @Column(name = "expires_at", updatable = false)
    private Instant expiresAt;

    @Column(name = "revoked", nullable = false)
    private boolean revoked;

    /** Nur für JPA. */
    protected SharedPlan() {}

    public SharedPlan(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getPlanId() {
        return planId;
    }

    public String getTokenHash() {
        return tokenHash;
    }

    public String getSnapshot() {
        return snapshot;
    }

    public String getNote() {
        return note;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }

    public boolean isRevoked() {
        return revoked;
    }

    public void changePlanId(UUID planId) {
        this.planId = planId;
    }

    public void changeTokenHash(String tokenHash) {
        this.tokenHash = tokenHash;
    }

    public void changeSnapshot(String snapshot) {
        this.snapshot = snapshot;
    }

    public void changeNote(String note) {
        this.note = note;
    }

    public void changeExpiresAt(Instant expiresAt) {
        this.expiresAt = expiresAt;
    }

    public void revoke() {
        this.revoked = true;
    }

    /** Für andere nutzbar: nicht widerrufen und nicht abgelaufen. */
    public boolean isUsable(Instant now) {
        return !revoked && (expiresAt == null || now.isBefore(expiresAt));
    }
}
