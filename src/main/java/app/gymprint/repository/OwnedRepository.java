package app.gymprint.repository;

import app.gymprint.domain.OwnedEntity;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

/**
 * Basis für Repositories von Entitäten mit Eigentümer (docs/02 §3.2, #43). Bietet nur Methoden mit
 * Eigentümer-Einschränkung; ein {@code findById} oder {@code findAll} gibt es bewusst nicht.
 *
 * <p>Eigene Methoden müssen ebenfalls eigentümergebunden sein: abgeleitete Namen enthalten {@code OwnerId}
 * (ohne {@code Or…} danach), {@code @Query}-Methoden haben einen Parameter {@code @Param("ownerId")}. Die Regel
 * prüft {@code ArchitectureRules.OWNED_REPOSITORY_METHODS_ARE_OWNER_BOUND}.
 *
 * @param <T> Entität mit Eigentümer
 */
@NoRepositoryBean
public interface OwnedRepository<T extends OwnedEntity> extends Repository<T, UUID> {
    <S extends T> S save(S entity);

    /** Schreibt sofort, damit Version und {@code updatedAt} in der Antwort schon den neuen Stand zeigen. */
    <S extends T> S saveAndFlush(S entity);

    Optional<T> findByIdAndOwnerId(UUID id, UUID ownerId);

    boolean existsByIdAndOwnerId(UUID id, UUID ownerId);

    /**
     * Ist die ID schon vergeben, auch bei einer anderen Person? Nur für den Import (#94): Eine fremde UUID wird nie
     * übernommen, sondern ersetzt. Liefert keine Daten; das Ergebnis darf nie nach außen dringen (404 bleibt 404).
     */
    boolean existsById(UUID id);

    List<T> findAllByOwnerId(UUID ownerId);

    long countByOwnerId(UUID ownerId);

    long deleteByIdAndOwnerId(UUID id, UUID ownerId);

    /** Alle Datensätze der Person, z. B. für die Kontolöschung über den {@code UserDataContributor}. */
    long deleteAllByOwnerId(UUID ownerId);

    /**
     * Die Entität der Person oder {@link NotFoundException} (404). Fremde und unbekannte IDs sehen gleich aus, damit
     * keine Existenz preisgegeben wird.
     */
    default T requireOwned(UUID id, UUID ownerId) {
        return findByIdAndOwnerId(id, ownerId).orElseThrow(NotFoundException::new);
    }
}
