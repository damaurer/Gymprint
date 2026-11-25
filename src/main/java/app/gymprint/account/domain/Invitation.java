package app.gymprint.account.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Einladung per E-Mail (#46, FA-AUTH-02, FA-AUTH-09). Gehört keiner Person im Sinne des Eigentümerprinzips: Die
 * Administration sieht alle, ein einladendes Mitglied nur seine eigenen ({@code invitedBy}). Die E-Mail wird
 * kleingeschrieben gespeichert; Keycloak vergleicht ebenso.
 */
@Entity
@Table(name = "invitation")
public class Invitation extends AbstractEntity {

    @Column(name = "email", nullable = false, updatable = false, length = 320)
    private String email;

    /** Profil der einladenden Person; leer, wenn deren Konto gelöscht wurde. */
    @Column(name = "invited_by")
    private UUID invitedBy;

    /** Über die Administration statt über das Kontingent eines Mitglieds (FA-AUTH-10). */
    @Column(name = "by_admin", nullable = false, updatable = false)
    private boolean byAdmin;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 16)
    private InvitationStatus status;

    @Column(name = "keycloak_user_id", length = 64)
    private String keycloakUserId;

    @Column(name = "sent_at", nullable = false)
    private Instant sentAt;

    @Column(name = "expires_at", nullable = false)
    private Instant expiresAt;

    /** Wann die Einladung angenommen, abgelaufen oder widerrufen wurde. */
    @Column(name = "closed_at")
    private Instant closedAt;

    protected Invitation() {}

    public Invitation(UUID id, String email, UUID invitedBy, boolean byAdmin, Instant sentAt, Instant expiresAt) {
        super(id);
        this.email = Objects.requireNonNull(email, "email");
        this.invitedBy = invitedBy;
        this.byAdmin = byAdmin;
        this.status = InvitationStatus.OPEN;
        this.sentAt = Objects.requireNonNull(sentAt, "sentAt");
        this.expiresAt = Objects.requireNonNull(expiresAt, "expiresAt");
    }

    public String getEmail() {
        return email;
    }

    public UUID getInvitedBy() {
        return invitedBy;
    }

    public boolean isByAdmin() {
        return byAdmin;
    }

    /** Gespeicherter Status; eine offene Einladung nach Fristende zeigt {@link #statusAt(Instant)} als abgelaufen. */
    public InvitationStatus getStatus() {
        return status;
    }

    public InvitationStatus statusAt(Instant now) {
        return isOverdue(now) ? InvitationStatus.EXPIRED : status;
    }

    public boolean isOverdue(Instant now) {
        return status == InvitationStatus.OPEN && !now.isBefore(expiresAt);
    }

    public String getKeycloakUserId() {
        return keycloakUserId;
    }

    public Instant getSentAt() {
        return sentAt;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }

    public Instant getClosedAt() {
        return closedAt;
    }

    public void linkKeycloakUser(String keycloakUserId) {
        this.keycloakUserId = Objects.requireNonNull(keycloakUserId, "keycloakUserId");
    }

    /** Neuer Link mit neuer Frist; macht auch eine abgelaufene Einladung wieder offen. */
    public void resent(Instant now, Instant expiresAt) {
        requireStatus(InvitationStatus.OPEN, InvitationStatus.EXPIRED);
        this.status = InvitationStatus.OPEN;
        this.sentAt = now;
        this.expiresAt = expiresAt;
        this.closedAt = null;
    }

    public void accept(Instant now) {
        requireStatus(InvitationStatus.OPEN, InvitationStatus.EXPIRED);
        close(InvitationStatus.ACCEPTED, now);
    }

    public void expire(Instant now) {
        requireStatus(InvitationStatus.OPEN);
        close(InvitationStatus.EXPIRED, now);
    }

    public void revoke(Instant now) {
        requireStatus(InvitationStatus.OPEN, InvitationStatus.EXPIRED);
        close(InvitationStatus.REVOKED, now);
    }

    private void close(InvitationStatus closed, Instant now) {
        this.status = closed;
        this.closedAt = now;
    }

    private void requireStatus(InvitationStatus... allowed) {
        for (InvitationStatus candidate : allowed) {
            if (status == candidate) {
                return;
            }
        }
        throw new IllegalStateException("Einladung im Status " + status);
    }
}
