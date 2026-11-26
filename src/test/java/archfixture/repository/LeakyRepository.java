package archfixture.repository;

import app.gymprint.repository.OwnedRepository;
import archfixture.domain.OwnedFixtureEntity;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Absichtliche Verstöße: Methoden ohne Eigentümer-Einschränkung (nur für ArchitectureRulesDetectViolationsTest). */
public interface LeakyRepository extends OwnedRepository<OwnedFixtureEntity> {
    Optional<OwnedFixtureEntity> findById(UUID id);

    List<OwnedFixtureEntity> findAllByOwnerIdOrName(UUID ownerId, String name);

    /** Eigentümer im Namen, aber verneint: alle Datensätze der anderen. */
    List<OwnedFixtureEntity> findAllByOwnerIdNot(UUID ownerId);

    /** Eigentümer nur in der Sortierung: alle Datensätze. */
    List<OwnedFixtureEntity> findTop10ByOrderByOwnerIdAsc();

    @Query("select e from OwnedFixtureEntity e where e.name = :name")
    List<OwnedFixtureEntity> byName(@Param("name") String name);
}
