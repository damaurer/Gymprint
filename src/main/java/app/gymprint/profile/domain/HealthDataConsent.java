package app.gymprint.profile.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Einwilligung in die Verarbeitung von Gesundheitsangaben (#105, FA-FIT-09, Art. 9 DSGVO): je Erteilung ein Datensatz
 * mit Fassung und Zeitpunkt, der Widerruf setzt {@code revokedAt}. Maßgeblich ist der jüngste; gültig nur in der
 * aktuellen Fassung ({@link #CURRENT_VERSION}) und ohne Widerruf.
 */
@Entity
@Table(name = "health_data_consent")
public class HealthDataConsent extends OwnedEntity {

    /** Fassung des Einwilligungstexts ({@code profile.consent.*} in den Übersetzungen); bei neuem Text erhöhen. */
    public static final int CURRENT_VERSION = 1;

    @Column(name = "consent_version", nullable = false, updatable = false)
    private int consentVersion;

    @Column(name = "granted_at", nullable = false, updatable = false)
    private Instant grantedAt;

    @Column(name = "revoked_at")
    private Instant revokedAt;

    protected HealthDataConsent() {}

    public HealthDataConsent(UUID id, UUID ownerId, int consentVersion, Instant grantedAt) {
        super(id, ownerId);
        this.consentVersion = consentVersion;
        this.grantedAt = Objects.requireNonNull(grantedAt, "grantedAt");
    }

    public int getConsentVersion() {
        return consentVersion;
    }

    public Instant getGrantedAt() {
        return grantedAt;
    }

    public Instant getRevokedAt() {
        return revokedAt;
    }

    public void revoke(Instant at) {
        if (revokedAt == null) {
            revokedAt = at;
        }
    }

    public boolean isValid() {
        return revokedAt == null && consentVersion == CURRENT_VERSION;
    }
}
