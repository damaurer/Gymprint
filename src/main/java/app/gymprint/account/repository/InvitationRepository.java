package app.gymprint.account.repository;

import app.gymprint.account.domain.Invitation;
import app.gymprint.account.domain.InvitationStatus;
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

/**
 * Einladungen (#46). Die Administration sieht alle; Mitglieder nur über die Methoden mit {@code InvitedBy}, die
 * Profil-ID kommt dabei immer aus dem Sicherheitskontext.
 */
public interface InvitationRepository extends Repository<Invitation, UUID> {
    Invitation saveAndFlush(Invitation invitation);

    /** Nur für die Administration. */
    Optional<Invitation> findById(UUID id);

    Optional<Invitation> findByIdAndInvitedBy(UUID id, UUID invitedBy);

    /** Nur für die Administration. */
    List<Invitation> findAllByOrderBySentAtDesc();

    List<Invitation> findAllByInvitedByAndByAdminFalseOrderBySentAtDesc(UUID invitedBy);

    Optional<Invitation> findFirstByEmailAndStatus(String email, InvitationStatus status);

    List<Invitation> findAllByKeycloakUserIdAndStatusIn(String keycloakUserId, Collection<InvitationStatus> statuses);

    List<Invitation> findAllByStatusAndExpiresAtLessThanEqual(InvitationStatus status, Instant now);

    /** Datenauskunft (#52): alle Einladungen, die die Person verschickt hat. */
    List<Invitation> findAllByInvitedByOrderBySentAtAsc(UUID invitedBy);

    long countByInvitedBy(UUID invitedBy);

    /** Kontolöschung (#52): die Einladung, mit der die Person selbst gekommen ist (enthält ihre E-Mail). */
    long deleteAllByKeycloakUserId(String keycloakUserId);

    long countByInvitedByAndByAdminFalseAndStatusIn(UUID invitedBy, Collection<InvitationStatus> statuses);

    /**
     * Aufbewahrung (#125): höchstens {@code limit} abgelaufene oder widerrufene Einladungen, die vor {@code before}
     * geschlossen wurden. Eigene Transaktion je Stapel.
     */
    @Modifying
    @Transactional
    @Query(
        value = "delete from invitation where ctid = any(array(select ctid from invitation where status in ('EXPIRED', 'REVOKED') and closed_at < :before limit :limit))",
        nativeQuery = true
    )
    int deleteClosedBefore(@Param("before") Instant before, @Param("limit") int limit);
}
