package archfixture.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Entity;

/** Korrekte Entität mit Eigentümer; Ziel der fehlerhaften Repositories (nur für ArchitectureRulesDetectViolationsTest). */
@Entity
public class OwnedFixtureEntity extends OwnedEntity {

    private String name;

    protected OwnedFixtureEntity() {}

    public String getName() {
        return name;
    }
}
