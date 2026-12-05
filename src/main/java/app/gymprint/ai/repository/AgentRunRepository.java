package app.gymprint.ai.repository;

import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.repository.OwnedRepository;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Agentenläufe (#98). */
public interface AgentRunRepository extends OwnedRepository<AgentRun> {
    List<AgentRun> findAllByOwnerIdOrderByQueuedAtAscIdAsc(UUID ownerId);

    Optional<AgentRun> findFirstByOwnerIdAndStatusIn(UUID ownerId, Collection<AgentRunStatus> statuses);

    Optional<AgentRun> findFirstByOwnerIdAndMessageId(UUID ownerId, UUID messageId);

    boolean existsByOwnerIdAndConversationIdAndStatusIn(UUID ownerId, UUID conversationId, Collection<AgentRunStatus> statuses);
}
