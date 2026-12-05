package app.gymprint.ai.repository;

import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Nachrichten im Chat (#98). */
public interface ChatMessageRepository extends OwnedRepository<ChatMessage> {
    List<ChatMessage> findAllByOwnerIdOrderBySentAtAscIdAsc(UUID ownerId);

    List<ChatMessage> findAllByOwnerIdAndConversationIdOrderBySentAtAscIdAsc(UUID ownerId, UUID conversationId);

    /** Jüngste Nachrichten einer Konversation, neueste zuerst (Verlauf für das Modell). */
    List<ChatMessage> findByOwnerIdAndConversationIdOrderBySentAtDescIdDesc(UUID ownerId, UUID conversationId, Pageable page);

    /**
     * Zwischenstand einer entstehenden Antwort (alle 500 ms): ohne Version und ohne Änderungsfolge, damit der Strom
     * nicht jedes Mal alle Geräte weckt. Den Endstand schreibt der Lauf über die Entität.
     */
    @Modifying
    @Query("update ChatMessage m set m.content = :content where m.id = :id and m.ownerId = :ownerId")
    int saveDraft(@Param("ownerId") UUID ownerId, @Param("id") UUID id, @Param("content") String content);
}
