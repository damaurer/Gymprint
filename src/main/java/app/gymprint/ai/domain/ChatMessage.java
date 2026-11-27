package app.gymprint.ai.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Eine Nachricht im Chat (#98, docs/02 §3.3): Rolle, Inhalt, Zeitpunkt und Status. Eine Antwort des Trainers entsteht
 * leer im Status {@link ChatMessageStatus#STREAMING}; ihr Lauf ({@code runId}) schreibt den Inhalt gebündelt fort.
 * Inhalte gehören nie in Logs (TNFA-05).
 */
@Entity
@Table(name = "chat_message")
public class ChatMessage extends OwnedEntity {

    /** Höchstlänge einer Nachricht der Person. */
    public static final int MAX_USER_TEXT = 4_000;

    @Column(name = "conversation_id", nullable = false, updatable = false)
    private UUID conversationId;

    @Convert(converter = ChatRoleConverter.class)
    @Column(name = "role", nullable = false, updatable = false)
    private ChatRole role;

    @Column(name = "content", nullable = false)
    private String content = "";

    @Column(name = "sent_at", nullable = false, updatable = false)
    private Instant sentAt;

    @Convert(converter = ChatMessageStatusConverter.class)
    @Column(name = "status", nullable = false)
    private ChatMessageStatus status;

    @Column(name = "error_key")
    private String errorKey;

    @Column(name = "run_id")
    private UUID runId;

    protected ChatMessage() {}

    public ChatMessage(UUID id, UUID ownerId, UUID conversationId, ChatRole role, Instant sentAt) {
        super(id, ownerId);
        this.conversationId = conversationId;
        this.role = role;
        this.sentAt = sentAt;
        this.status = role == ChatRole.USER ? ChatMessageStatus.DONE : ChatMessageStatus.STREAMING;
    }

    public UUID getConversationId() {
        return conversationId;
    }

    public ChatRole getRole() {
        return role;
    }

    public String getContent() {
        return content;
    }

    public void changeContent(String content) {
        this.content = content == null ? "" : content;
    }

    public Instant getSentAt() {
        return sentAt;
    }

    public ChatMessageStatus getStatus() {
        return status;
    }

    public String getErrorKey() {
        return errorKey;
    }

    public UUID getRunId() {
        return runId;
    }

    public void assignRun(UUID runId) {
        this.runId = runId;
    }

    public void finish(String content) {
        changeContent(content);
        this.status = ChatMessageStatus.DONE;
        this.errorKey = null;
    }

    public void fail(String content, String errorKey) {
        changeContent(content);
        this.status = ChatMessageStatus.ERROR;
        this.errorKey = errorKey;
    }
}
