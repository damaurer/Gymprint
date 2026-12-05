package app.gymprint.workout.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.workout.domain.PersonalRecord;
import java.util.Collection;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Aktuelle Bestwerte einer Person (#67); nur eigentümergebundene Methoden (ADR 0018). */
public interface PersonalRecordRepository extends OwnedRepository<PersonalRecord> {
    List<PersonalRecord> findAllByOwnerIdOrderByExerciseIdAscKindAscRepsAsc(UUID ownerId);

    /** Sofort in der Datenbank, damit neue Bestwerte danach den eindeutigen Index nicht verletzen. */
    @Modifying(flushAutomatically = true, clearAutomatically = false)
    @Query("delete from PersonalRecord r where r.ownerId = :ownerId and r.exerciseId in :exerciseIds")
    int deleteForExercises(@Param("ownerId") UUID ownerId, @Param("exerciseIds") Collection<UUID> exerciseIds);
}
