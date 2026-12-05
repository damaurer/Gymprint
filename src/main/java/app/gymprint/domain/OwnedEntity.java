package app.gymprint.domain;

import jakarta.persistence.Column;
import jakarta.persistence.MappedSuperclass;
import java.util.Objects;
import java.util.UUID;

/**
 * Basis aller Entitäten, die genau einer Person gehören (Eigentümerprinzip, docs/02 §3.2, #43).
 *
 * <p>{@code ownerId} ist die ID des {@code UserProfile} und wird beim Anlegen einmal gesetzt; danach ändert sie sich
 * nie. Der Wert kommt immer aus dem Sicherheitskontext ({@code CurrentUserService}), nie aus dem Request-Inhalt.
 * Repositories dieser Entitäten erweitern {@link app.gymprint.repository.OwnedRepository}; in Liquibase bekommt die
 * Tabelle die Spalte {@code owner_id} mit Fremdschlüssel {@code fk_<tabelle>_user_profile} und Index
 * {@code ix_<tabelle>_owner_id}.
 */
@MappedSuperclass
public abstract class OwnedEntity extends AbstractEntity implements Owned {

    @Column(name = "owner_id", nullable = false, updatable = false)
    private UUID ownerId;

    /** Nur für JPA. */
    protected OwnedEntity() {}

    protected OwnedEntity(UUID id, UUID ownerId) {
        super(id);
        this.ownerId = Objects.requireNonNull(ownerId, "ownerId");
    }

    @Override
    public UUID getOwnerId() {
        return ownerId;
    }
}
