package app.gymprint.account.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Ausstehendes Löschen eines Keycloak-Kontos (#52, Outbox). Entsteht in derselben Transaktion, in der die Fachdaten
 * der Person gelöscht werden, und verschwindet, sobald Keycloak den Benutzer gelöscht hat. Gehört keiner Person mehr:
 * Das Profil gibt es zu diesem Zeitpunkt nicht mehr.
 */
@Entity
@Table(name = "account_deletion")
public class AccountDeletion extends AbstractEntity {

    @Column(name = "keycloak_user_id", nullable = false, updatable = false, length = 64)
    private String keycloakUserId;

    @Column(name = "attempts", nullable = false)
    private int attempts;

    @Column(name = "next_attempt_at", nullable = false)
    private Instant nextAttemptAt;

    @Column(name = "last_error", length = 128)
    private String lastError;

    protected AccountDeletion() {}

    public AccountDeletion(UUID id, String keycloakUserId, Instant now) {
        super(id);
        this.keycloakUserId = Objects.requireNonNull(keycloakUserId, "keycloakUserId");
        this.nextAttemptAt = Objects.requireNonNull(now, "now");
    }

    public String getKeycloakUserId() {
        return keycloakUserId;
    }

    public int getAttempts() {
        return attempts;
    }

    public Instant getNextAttemptAt() {
        return nextAttemptAt;
    }

    public String getLastError() {
        return lastError;
    }

    /** Ein Versuch ist gescheitert; der nächste kommt nach {@code delay}. */
    public void failed(String error, Instant now, Duration delay) {
        attempts++;
        lastError = error;
        nextAttemptAt = now.plus(delay);
    }
}
