package app.gymprint.gym.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Ausschluss einer Person von der Gym-Pflege (#80, docs/02 §3.3): Solange er gilt, ergibt jeder Gym-Schreibzugriff 403
 * ({@code GymWriteGuard}). Angelegt und aufgehoben von der Administration (#90). {@code until} leer heißt unbefristet.
 */
@Entity
@Table(name = "gym_contribution_ban")
public class GymContributionBan extends OwnedEntity {

    @Column(name = "reason", length = 500)
    private String reason;

    @Column(name = "until")
    private Instant until;

    /** Nur für JPA. */
    protected GymContributionBan() {}

    public GymContributionBan(UUID id, UUID ownerId, String reason, Instant until) {
        super(id, ownerId);
        this.reason = reason;
        this.until = until;
    }

    public String getReason() {
        return reason;
    }

    public Instant getUntil() {
        return until;
    }

    public boolean activeAt(Instant now) {
        return until == null || until.isAfter(now);
    }

    /** Aufheben (#90): endet sofort, bleibt als Eintrag erhalten. */
    public void lift(Instant now) {
        this.until = now;
    }
}
