package app.gymprint.ai.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Erstgespräch (#111, docs/02 §3.3, §3.7.14): 1:1 an einer {@link Conversation} (Nachrichtenverlauf wie im Chat), mit
 * Status, Anzahl Rückfragen und dem Feldstand als JSON ({@code state}: je Feld Status, Wert, Sicherheit, Zitat; dazu
 * offene Frage, Widersprüche und Stellen mit Gesundheitsangaben ohne Einwilligung, nur als Position in der Nachricht).
 * Gesundheitsangaben stehen im Feldstand nur mit Einwilligung. Vor der Bestätigung schreibt das Gespräch nichts in
 * Profil oder Einstellungen. Zustand liegt auf dem Server, jedes Gerät setzt fort (FA-ONB-13).
 */
@Entity
@Table(name = "onboarding_conversation")
public class OnboardingConversation extends OwnedEntity {

    @Column(name = "conversation_id", nullable = false, updatable = false)
    private UUID conversationId;

    @Convert(converter = OnboardingStatusConverter.class)
    @Column(name = "status", nullable = false)
    private OnboardingStatus status;

    /** Erneutes Gespräch (FA-ONB-14): gespeicherte Werte vorbelegt, gefragt wird nur nach Änderungen. */
    @Column(name = "repeated", nullable = false, updatable = false)
    private boolean repeated;

    @Column(name = "questions", nullable = false)
    private int questions;

    @Column(name = "state", nullable = false)
    private String state;

    @Column(name = "started_at", nullable = false, updatable = false)
    private Instant startedAt;

    @Column(name = "ended_at")
    private Instant endedAt;

    /** Erster Planvorschlag nach der Bestätigung (FA-ONB-12); Rückfragen dazu laufen in diesem Gespräch. */
    @Column(name = "proposal_id")
    private UUID proposalId;

    protected OnboardingConversation() {}

    public OnboardingConversation(UUID id, UUID ownerId, UUID conversationId, boolean repeated, String state, Instant startedAt) {
        super(id, ownerId);
        this.conversationId = conversationId;
        this.repeated = repeated;
        this.state = state;
        this.startedAt = startedAt;
        this.status = OnboardingStatus.RUNNING;
    }

    public UUID getConversationId() {
        return conversationId;
    }

    public OnboardingStatus getStatus() {
        return status;
    }

    public boolean isRepeated() {
        return repeated;
    }

    public int getQuestions() {
        return questions;
    }

    public String getState() {
        return state;
    }

    public Instant getStartedAt() {
        return startedAt;
    }

    public Instant getEndedAt() {
        return endedAt;
    }

    public UUID getProposalId() {
        return proposalId;
    }

    public void changeState(String state, int questions) {
        this.state = state;
        this.questions = questions;
    }

    public void changeStatus(OnboardingStatus status, Instant at) {
        this.status = status;
        this.endedAt = status.open() ? null : at;
    }

    public void assignProposal(UUID proposalId) {
        this.proposalId = proposalId;
    }
}
