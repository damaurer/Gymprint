package app.gymprint.ai.repository;

import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Werkzeugaufrufe des Agenten (#98, geschrieben ab #99). */
public interface ToolInvocationRepository extends OwnedRepository<ToolInvocation> {
    List<ToolInvocation> findAllByOwnerIdOrderByCreatedAtAscIdAsc(UUID ownerId);

    List<ToolInvocation> findAllByOwnerIdAndMessageIdOrderByCreatedAtAscIdAsc(UUID ownerId, UUID messageId);
}
