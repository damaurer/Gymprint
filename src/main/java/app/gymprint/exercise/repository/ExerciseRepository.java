package app.gymprint.exercise.repository;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseVisibility;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

/**
 * Übungen als Entität (#54, #56). Kein freies {@code findById}: Eine fremde eigene Übung darf nie über ihre ID
 * erreichbar sein. Übungen für alle liest {@link #findByIdAndVisibility}, eigene Übungen nur Methoden mit
 * {@code OwnerId} (Eigentümerprinzip wie bei {@code OwnedRepository}, ADR 0031).
 */
public interface ExerciseRepository extends Repository<Exercise, UUID> {
    Optional<Exercise> findByIdAndVisibility(UUID id, ExerciseVisibility visibility);

    /** Für alle sichtbar oder eine eigene Übung der Person; sonst leer (404). */
    @Query("select e from Exercise e where e.id = :id and (e.visibility = :visibility or e.ownerId = :ownerId)")
    Optional<Exercise> findVisible(@Param("id") UUID id, @Param("ownerId") UUID ownerId, @Param("visibility") ExerciseVisibility publicVisibility);

    Optional<Exercise> findByIdAndOwnerId(UUID id, UUID ownerId);

    /** Ist die ID schon vergeben, auch im Grundbestand oder bei einer anderen Person? Dringt nie nach außen. */
    boolean existsById(UUID id);

    List<Exercise> findAllByOwnerIdOrderByIdAsc(UUID ownerId);

    long countByOwnerId(UUID ownerId);

    <S extends Exercise> S saveAndFlush(S exercise);

    void delete(Exercise exercise);

    long deleteAllByOwnerIdAndVisibility(UUID ownerId, ExerciseVisibility visibility);

    /**
     * Kontolöschung: Vorschläge für alle bleiben, weil andere sie in Plänen nutzen, aber ohne Eigentümer (Klärung #23
     * Punkt 11). Die Version steigt mit, damit Geräte den neuen Stand erkennen.
     */
    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update Exercise e set e.ownerId = null, e.fieldClock = null, e.version = e.version + 1 where e.ownerId = :ownerId and e.visibility = :visibility")
    int anonymize(@Param("ownerId") UUID ownerId, @Param("visibility") ExerciseVisibility publicVisibility);
}
