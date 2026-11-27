package app.gymprint.gym.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Teilen-Link eines Homegyms (#89, docs/02 §3.3, ADR 0062). Eigentümer ist der Eigentümer des Homegyms. Das Token
 * erzeugt das Gerät; gespeichert ist nur seine SHA-256-Prüfsumme. Nach dem Anlegen ändert sich nur noch
 * {@code revoked}, und nur von {@code false} nach {@code true}.
 */
@Entity
@Table(name = "gym_share")
public class GymShare extends OwnedEntity {

    @Column(name = "gym_id", nullable = false, updatable = false)
    private UUID gymId;

    @Column(name = "token_hash", nullable = false, updatable = false)
    private String tokenHash;

    @Convert(converter = GymPermission.PermissionConverter.class)
    @Column(name = "permission", nullable = false, updatable = false, length = 16)
    private GymPermission permission = GymPermission.VIEW;

    @Column(name = "expires_at", updatable = false)
    private Instant expiresAt;

    @Column(name = "revoked", nullable = false)
    private boolean revoked;

    /** Nur für JPA. */
    protected GymShare() {}

    public GymShare(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getGymId() {
        return gymId;
    }

    public void changeGymId(UUID gymId) {
        this.gymId = gymId;
    }

    public String getTokenHash() {
        return tokenHash;
    }

    public void changeTokenHash(String tokenHash) {
        this.tokenHash = tokenHash;
    }

    public GymPermission getPermission() {
        return permission;
    }

    public void changePermission(GymPermission permission) {
        this.permission = permission;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }

    public void changeExpiresAt(Instant expiresAt) {
        this.expiresAt = expiresAt;
    }

    public boolean isRevoked() {
        return revoked;
    }

    public void revoke() {
        this.revoked = true;
    }

    /** Für andere nutzbar: nicht widerrufen und nicht abgelaufen. */
    public boolean isUsable(Instant now) {
        return !revoked && (expiresAt == null || now.isBefore(expiresAt));
    }
}
