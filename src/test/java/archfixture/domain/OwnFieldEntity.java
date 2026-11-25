package archfixture.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Entity;
import java.util.UUID;

/** Absichtlicher Verstoß: eigenes Feld ownerId statt OwnedEntity (nur für ArchitectureRulesDetectViolationsTest). */
@Entity
public class OwnFieldEntity extends AbstractEntity {

    private UUID ownerId;

    protected OwnFieldEntity() {}

    public UUID getOwnerId() {
        return ownerId;
    }
}
