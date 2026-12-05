package app.gymprint.ai.repository;

import app.gymprint.ai.domain.Conversation;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Konversationen mit dem KI-Trainer (#98). */
public interface ConversationRepository extends OwnedRepository<Conversation> {
    List<Conversation> findAllByOwnerIdOrderByLastActivityAtDescIdAsc(UUID ownerId);
}
