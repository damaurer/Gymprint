package app.gymprint.gym.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Mitnutzung eines Homegyms (#89, docs/02 §3.3, FA-GYM-18a): Eigentümer ist die mitnutzende Person. Entsteht nur über
 * einen Teilen-Link und trägt dessen Berechtigung; der Eigentümer des Homegyms sieht nur die Anzahl.
 */
@Entity
@Table(name = "gym_member")
public class GymMember extends OwnedEntity {

    @Column(name = "gym_id", nullable = false, updatable = false)
    private UUID gymId;

    @Convert(converter = GymPermission.PermissionConverter.class)
    @Column(name = "permission", nullable = false, length = 16)
    private GymPermission permission;

    @Column(name = "joined_at", nullable = false, updatable = false)
    private Instant joinedAt;

    /** Nur für JPA. */
    protected GymMember() {}

    public GymMember(UUID id, UUID ownerId, UUID gymId, GymPermission permission, Instant joinedAt) {
        super(id, ownerId);
        this.gymId = Objects.requireNonNull(gymId, "gymId");
        this.permission = Objects.requireNonNull(permission, "permission");
        this.joinedAt = Objects.requireNonNull(joinedAt, "joinedAt");
    }

    public UUID getGymId() {
        return gymId;
    }

    public GymPermission getPermission() {
        return permission;
    }

    /** Ein weiterer Link mit „Mitpflegen“ hebt die Berechtigung an; zurück auf „ansehen“ geht es so nicht. */
    public void changePermission(GymPermission permission) {
        this.permission = Objects.requireNonNull(permission, "permission");
    }

    public Instant getJoinedAt() {
        return joinedAt;
    }
}
