package app.gymprint.ai.repository;

import app.gymprint.ai.domain.OnboardingConversation;
import app.gymprint.ai.domain.OnboardingStatus;
import app.gymprint.repository.OwnedRepository;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Erstgespräche (#111). */
public interface OnboardingConversationRepository extends OwnedRepository<OnboardingConversation> {
    Optional<OnboardingConversation> findFirstByOwnerIdAndStatusInOrderByStartedAtDescIdDesc(UUID ownerId, Collection<OnboardingStatus> statuses);

    Optional<OnboardingConversation> findByOwnerIdAndConversationId(UUID ownerId, UUID conversationId);

    boolean existsByOwnerIdAndConversationId(UUID ownerId, UUID conversationId);

    boolean existsByOwnerIdAndStatus(UUID ownerId, OnboardingStatus status);

    List<OnboardingConversation> findAllByOwnerIdOrderByStartedAtAscIdAsc(UUID ownerId);
}
