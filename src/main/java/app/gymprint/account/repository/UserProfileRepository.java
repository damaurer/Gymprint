package app.gymprint.account.repository;

import app.gymprint.account.domain.UserProfile;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

/**
 * Profile sind selbst der Eigentümer: Die ID ist die {@code ownerId}, deshalb ist {@link #findById} hier
 * eigentümergebunden. Eine Liste aller Profile gibt es nicht (Benutzer verwaltet Keycloak, FA-ADM-06).
 */
public interface UserProfileRepository extends Repository<UserProfile, UUID> {
    UserProfile save(UserProfile profile);

    UserProfile saveAndFlush(UserProfile profile);

    /** Nur mit der {@code ownerId} aus dem Sicherheitskontext aufrufen. */
    Optional<UserProfile> findById(UUID ownerId);

    Optional<UserProfile> findByKeycloakSubject(String keycloakSubject);

    @Query("select p.id from UserProfile p where p.keycloakSubject = :subject")
    Optional<UUID> findIdByKeycloakSubject(@Param("subject") String keycloakSubject);

    /**
     * Legt das Profil an, falls es noch keines gibt. Gleichzeitige erste Anfragen derselben Person (mehrere Tabs,
     * Warteschlange) scheitern so nicht am eindeutigen Index.
     */
    @Modifying
    @Query(
        value = """
        insert into user_profile (id, version, created_at, updated_at, keycloak_subject)
        values (:id, 0, now(), now(), :subject)
        on conflict (keycloak_subject) do nothing
        """,
        nativeQuery = true
    )
    int insertIfAbsent(@Param("id") UUID id, @Param("subject") String keycloakSubject);

    void deleteById(UUID ownerId);

    /** Anzeigenamen einladender Personen für die Liste der Einladungen (#46); keine weiteren Angaben. */
    @Query("select p.id as id, p.displayName as displayName from UserProfile p where p.id in :ids")
    List<ProfileName> findNamesByIdIn(@Param("ids") Collection<UUID> ids);

    interface ProfileName {
        UUID getId();

        String getDisplayName();
    }

    /**
     * Nur für den Abgleich nach einer Wiederherstellung (#125): ID und Keycloak-Subject aller Profile, ohne weitere
     * Angaben. Nach außen gibt es weiter keine Liste der Profile.
     */
    @Query("select p.id as id, p.keycloakSubject as subject from UserProfile p order by p.id")
    List<ProfileSubject> findAllSubjects();

    interface ProfileSubject {
        UUID getId();

        String getSubject();
    }
}
