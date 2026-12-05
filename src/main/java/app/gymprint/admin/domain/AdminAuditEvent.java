package app.gymprint.admin.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Eintrag im Protokoll der Administration (#57, FA-ADM-01, ADR 0032): wer ({@code actorId}, Profil-ID) hat wann
 * ({@code createdAt}) was ({@code action}) an welchem Objekt getan. {@code detail} enthält nur Verweise und Zählungen,
 * nie Inhalte oder personenbezogene Trainingsdaten (TNFA-05). Einträge werden nie geändert.
 */
@Entity
@Table(name = "admin_audit_event")
public class AdminAuditEvent extends AbstractEntity {

    public static final int MAX_DETAIL = 500;

    @Column(name = "actor_id", nullable = false, updatable = false)
    private UUID actorId;

    @Column(name = "action", nullable = false, updatable = false)
    private String action;

    @Column(name = "target_type", nullable = false, updatable = false)
    private String targetType;

    @Column(name = "target_id", updatable = false)
    private UUID targetId;

    @Column(name = "detail", updatable = false)
    private String detail;

    /** Nur für JPA. */
    protected AdminAuditEvent() {}

    public AdminAuditEvent(UUID id, UUID actorId, String action, String targetType, UUID targetId, String detail) {
        super(id);
        this.actorId = java.util.Objects.requireNonNull(actorId, "actorId");
        this.action = java.util.Objects.requireNonNull(action, "action");
        this.targetType = java.util.Objects.requireNonNull(targetType, "targetType");
        this.targetId = targetId;
        this.detail = detail == null || detail.length() <= MAX_DETAIL ? detail : detail.substring(0, MAX_DETAIL);
    }

    public UUID getActorId() {
        return actorId;
    }

    public String getAction() {
        return action;
    }

    public String getTargetType() {
        return targetType;
    }

    public UUID getTargetId() {
        return targetId;
    }

    public String getDetail() {
        return detail;
    }
}
