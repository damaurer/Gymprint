package archfixture.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.UUID;

/** Absichtlicher Verstoß: Entität ohne AbstractEntity (nur für ArchitectureRulesDetectViolationsTest). */
@Entity
public class BadEntity {

    @Id
    private UUID id;
}
