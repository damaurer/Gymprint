package archfixture.repository;

import app.gymprint.repository.OwnedRepository;
import archfixture.domain.OwnedFixtureEntity;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Gegenbeispiel ohne Verstoß: eigentümergebundene eigene Methoden (nur für ArchitectureRulesDetectViolationsTest). */
public interface GoodOwnedRepository extends OwnedRepository<OwnedFixtureEntity> {
    List<OwnedFixtureEntity> findAllByOwnerIdAndNameOrderByCreatedAtAsc(UUID ownerId, String name);

    @Query("select e from OwnedFixtureEntity e where e.ownerId = :ownerId and e.name like :prefix%")
    List<OwnedFixtureEntity> byPrefix(@Param("ownerId") UUID ownerId, @Param("prefix") String prefix);

    default List<OwnedFixtureEntity> named(UUID ownerId, String name) {
        return findAllByOwnerIdAndNameOrderByCreatedAtAsc(ownerId, name);
    }
}
