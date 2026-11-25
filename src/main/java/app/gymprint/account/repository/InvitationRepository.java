package app.gymprint.account.repository;

import app.gymprint.account.domain.Invitation;
import app.gymprint.account.domain.InvitationStatus;
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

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

    long countByInvitedByAndByAdminFalseAndStatusIn(UUID invitedBy, Collection<InvitationStatus> statuses);
}
