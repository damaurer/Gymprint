package archfixture.repository;

import archfixture.domain.OwnedFixtureEntity;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/** Absichtlicher Verstoß: Entität mit Eigentümer ohne OwnedRepository (nur für ArchitectureRulesDetectViolationsTest). */
public interface PlainOwnedRepository extends Repository<OwnedFixtureEntity, UUID> {}
