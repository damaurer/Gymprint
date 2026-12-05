package app.gymprint.ai.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Ein Werkzeugaufruf des Agenten (#98, docs/02 §3.3): Name, Argumente und gekürztes Ergebnis als JSON, Erfolg und
 * Dauer, dazu der betroffene Plan (#101). Die Agentenschleife (#99) schreibt sie; nach 90 Tagen löscht sie der Aufbewahrungsjob (TNFA-05).
 */
@Entity
@Table(name = "tool_invocation")
public class ToolInvocation extends OwnedEntity {

    /** So viele Zeichen eines Ergebnisses bleiben gespeichert. */
    public static final int RESULT_LENGTH = 4_000;

    @Column(name = "message_id", nullable = false, updatable = false)
    private UUID messageId;

    @Column(name = "tool_name", nullable = false, updatable = false)
    private String toolName;

    @Column(name = "arguments")
    private String arguments;

    @Column(name = "result")
    private String result;

    @Column(name = "success", nullable = false)
    private boolean success;

    @Column(name = "duration_ms")
    private Integer durationMs;

    /** Plan, den der Aufruf erstellt oder geändert hat (#101: Chip öffnet ihn). */
    @Column(name = "plan_id")
    private UUID planId;

    /** Fester Ausgang des Aufrufs aus dem Ergebnis ({@code "outcome"}, #102), z. B. {@code proposed}; sonst leer. */
    @Column(name = "outcome")
    private String outcome;

    protected ToolInvocation() {}

    public ToolInvocation(UUID id, UUID ownerId, UUID messageId, String toolName) {
        super(id, ownerId);
        this.messageId = messageId;
        this.toolName = toolName;
    }

    public UUID getMessageId() {
        return messageId;
    }

    public String getToolName() {
        return toolName;
    }

    public String getArguments() {
        return arguments;
    }

    public String getResult() {
        return result;
    }

    public boolean isSuccess() {
        return success;
    }

    public Integer getDurationMs() {
        return durationMs;
    }

    public UUID getPlanId() {
        return planId;
    }

    public void target(UUID planId) {
        this.planId = planId;
    }

    public String getOutcome() {
        return outcome;
    }

    public void outcome(String outcome) {
        this.outcome = outcome;
    }

    public void record(String arguments, String result, boolean success, Integer durationMs) {
        this.arguments = arguments;
        this.result = result == null || result.length() <= RESULT_LENGTH ? result : result.substring(0, RESULT_LENGTH);
        this.success = success;
        this.durationMs = durationMs;
    }

    /** Widerruf der Einwilligung in Gesundheitsangaben (#105): ersetzt das gespeicherte Ergebnis durch eine geschwärzte Fassung. */
    public void redactResult(String redacted) {
        this.result = redacted;
    }
}
