package app.gymprint.gym.repository;

import app.gymprint.gym.domain.Gym;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Limit;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

/**
 * Gyms als Entität (#80). {@link #findById} ist erlaubt, weil Gyms gemeinsame Daten sind; ob die Person ein Gym sehen
 * darf, prüft jeder Aufrufer über {@code GymAccessPolicy}, nie das Repository. Suche, Umkreis und Dubletten liegen in
 * {@link GymStore}.
 */
public interface GymRepository extends Repository<Gym, UUID> {
    Gym saveAndFlush(Gym gym);

    Optional<Gym> findById(UUID id);

    boolean existsById(UUID id);

    /** Für die Datenauskunft: von der Person angelegte Gyms (FA-GYM-01). */
    List<Gym> findAllByCreatedByOrderByIdAsc(UUID createdBy);

    long countByCreatedBy(UUID createdBy);

    /** Eigene, nicht gelöschte Homegyms (#89): Spiegel, Datenauskunft, Kontolöschung. */
    @Query("select g.id from Gym g where g.homeOwnerId = :ownerId and g.deletedAt is null order by g.id")
    List<UUID> findHomeIds(@Param("ownerId") UUID ownerId);

    List<Gym> findAllByHomeOwnerIdOrderByIdAsc(UUID homeOwnerId);

    /** Kontolöschung: Gyms bleiben, der Personenbezug geht (E-19). Ändert keine Version, nichts Synchronisiertes. */
    @Modifying
    @Query("update Gym g set g.createdBy = null where g.createdBy = :ownerId")
    int anonymize(@Param("ownerId") UUID ownerId);

    /** Gyms, deren fehlende Koordinaten jetzt aus der Adresse ermittelt werden sollen (#81), älteste Fälligkeit zuerst. */
    @Query("select g.id from Gym g where g.geocodeDueAt <= :now and g.latitude is null order by g.geocodeDueAt, g.id")
    List<UUID> findIdsDueForGeocoding(@Param("now") Instant now, Limit limit);
}
