package app.gymprint.gym.repository;

import app.gymprint.gym.domain.GymContributionBan;
import app.gymprint.repository.OwnedRepository;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Ausschlüsse von der Gym-Pflege (#80); angelegt von der Administration (#90). */
public interface GymContributionBanRepository extends OwnedRepository<GymContributionBan> {
    /** Gilt zum Zeitpunkt {@code now} ein Ausschluss? Unbefristete gelten immer. */
    @Query("select count(b) > 0 from GymContributionBan b where b.ownerId = :ownerId and (b.until is null or b.until > :now)")
    boolean isBanned(@Param("ownerId") UUID ownerId, @Param("now") Instant now);

    List<GymContributionBan> findAllByOwnerIdOrderByIdAsc(UUID ownerId);
}
