package app.gymprint.ai.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Ein Agentenlauf (#98, docs/02 §3.3, §3.7.1): Status, Zeitpunkte, Iterationen, Tokens und ein Fehlergrund. Er schreibt
 * die Assistentennachricht {@code messageId} und läuft unabhängig von jeder Verbindung. Enthält nie Inhalte außer der
 * anonymisierten Debug-Fassung, wenn die Konfiguration Debug erlaubt und ein Administrator den Lauf gestartet hat (#103). Nach 90 Tagen gelöscht (TNFA-05).
 */
@Entity
@Table(name = "agent_run")
public class AgentRun extends OwnedEntity {

    /** Priorität des Chats; Hintergrundaufgaben wie Programmvorschläge (#107) haben größere Werte. */
    public static final int PRIORITY_CHAT = 0;

    public static final int PRIORITY_BACKGROUND = 10;

    @Column(name = "conversation_id", nullable = false, updatable = false)
    private UUID conversationId;

    @Column(name = "message_id", nullable = false, updatable = false)
    private UUID messageId;

    @Convert(converter = AiTaskConverter.class)
    @Column(name = "task", nullable = false, updatable = false)
    private AiTask task;

    @Column(name = "priority", nullable = false, updatable = false)
    private int priority;

    @Convert(converter = AgentRunStatusConverter.class)
    @Column(name = "status", nullable = false)
    private AgentRunStatus status;

    @Column(name = "queued_at", nullable = false, updatable = false)
    private Instant queuedAt;

    @Column(name = "started_at")
    private Instant startedAt;

    @Column(name = "finished_at")
    private Instant finishedAt;

    @Column(name = "first_token_ms")
    private Integer firstTokenMs;

    @Column(name = "iterations", nullable = false)
    private int iterations;

    @Column(name = "prompt_tokens", nullable = false)
    private long promptTokens;

    @Column(name = "completion_tokens", nullable = false)
    private long completionTokens;

    @Column(name = "error_key")
    private String errorKey;

    @Column(name = "debug")
    private String debug;

    /** Beim Absenden entschieden (#103): Debug in der Konfiguration erlaubt und die Person hat ROLE_ADMIN. */
    @Column(name = "debug_enabled", nullable = false, updatable = false)
    private boolean debugEnabled;

    protected AgentRun() {}

    public AgentRun(UUID id, UUID ownerId, UUID conversationId, UUID messageId, AiTask task, int priority, Instant queuedAt) {
        super(id, ownerId);
        this.conversationId = conversationId;
        this.messageId = messageId;
        this.task = task;
        this.priority = priority;
        this.queuedAt = queuedAt;
        this.status = AgentRunStatus.QUEUED;
    }

    public UUID getConversationId() {
        return conversationId;
    }

    public UUID getMessageId() {
        return messageId;
    }

    public AiTask getTask() {
        return task;
    }

    public int getPriority() {
        return priority;
    }

    public AgentRunStatus getStatus() {
        return status;
    }

    public boolean isActive() {
        return status == AgentRunStatus.QUEUED || status == AgentRunStatus.RUNNING;
    }

    public Instant getQueuedAt() {
        return queuedAt;
    }

    public Instant getStartedAt() {
        return startedAt;
    }

    public Instant getFinishedAt() {
        return finishedAt;
    }

    public Integer getFirstTokenMs() {
        return firstTokenMs;
    }

    public int getIterations() {
        return iterations;
    }

    public long getPromptTokens() {
        return promptTokens;
    }

    public long getCompletionTokens() {
        return completionTokens;
    }

    public String getErrorKey() {
        return errorKey;
    }

    /** Schreibt dieser Lauf Debug-Daten (nur vor dem Speichern zu setzen)? */
    public void enableDebug() {
        this.debugEnabled = true;
    }

    public boolean isDebugEnabled() {
        return debugEnabled;
    }

    public String getDebug() {
        return debug;
    }

    public void start(Instant at) {
        this.status = AgentRunStatus.RUNNING;
        this.startedAt = at;
    }

    /**
     * Endet mit {@code status} (nicht aktiv) und den Kennzahlen des Laufs.
     *
     * @param errorKey Grund bei {@link AgentRunStatus#ERROR}, sonst {@code null}
     */
    public void finish(AgentRunStatus status, Instant at, String errorKey, Integer firstTokenMs, int iterations, long promptTokens, long completionTokens, String debug) {
        if (status == AgentRunStatus.QUEUED || status == AgentRunStatus.RUNNING) {
            throw new IllegalArgumentException("status");
        }
        this.status = status;
        this.finishedAt = at;
        this.errorKey = errorKey;
        this.firstTokenMs = firstTokenMs;
        this.iterations = iterations;
        this.promptTokens = promptTokens;
        this.completionTokens = completionTokens;
        this.debug = debug;
    }

    /** Widerruf der Einwilligung in Gesundheitsangaben (#105): Die Debug-Spur kann Gesundheitsangaben enthalten. */
    public void redactDebug() {
        this.debug = null;
    }
}
