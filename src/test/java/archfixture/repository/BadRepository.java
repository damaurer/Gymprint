package archfixture.repository;

import archfixture.domain.BadEntity;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

/** Absichtlicher Verstoß: generisches CRUD-Repository (nur für ArchitectureRulesDetectViolationsTest). */
public interface BadRepository extends JpaRepository<BadEntity, UUID> {}
