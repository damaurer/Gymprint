package app.gymprint.ai.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Vorschau einer Übung, die der Trainer im Web recherchiert hat (#102, FA-EXER-11 bis FA-EXER-14, docs/02 §3.7.7a): die
 * geprüften Felder als JSON ({@code definition}, Felder wie im Sync-Protokoll der Übungen), die Links der Quellen als
 * JSON-Liste. Erst {@link #accept} nach „Übernehmen“ führt zur Übung; nach {@code expiresAt} gilt sie als abgelaufen.
 */
@Entity
@Table(name = "exercise_proposal")
public class ExerciseProposal extends OwnedEntity {

    /** Antwort des Trainers, zu der die Karte gehört; leer bei Vorschlägen ohne Chat. */
    @Column(name = "message_id", updatable = false)
    private UUID messageId;

    @Convert(converter = ExerciseProposalStatusConverter.class)
    @Column(name = "status", nullable = false)
    private ExerciseProposalStatus status;

    @Column(name = "definition", nullable = false, updatable = false)
    private String definition;

    @Column(name = "source_links", nullable = false, updatable = false)
    private String sourceLinks;

    @Column(name = "expires_at", nullable = false, updatable = false)
    private Instant expiresAt;

    @Column(name = "decided_at")
    private Instant decidedAt;

    /** Angelegte Übung nach „Übernehmen“. */
    @Column(name = "exercise_id")
    private UUID exerciseId;

    protected ExerciseProposal() {}

    public ExerciseProposal(UUID id, UUID ownerId, UUID messageId, String definition, String sourceLinks, Instant expiresAt) {
        super(id, ownerId);
        this.messageId = messageId;
        this.definition = definition;
        this.sourceLinks = sourceLinks;
        this.expiresAt = expiresAt;
        this.status = ExerciseProposalStatus.OPEN;
    }

    public UUID getMessageId() {
        return messageId;
    }

    /** Gespeicherter Status; {@link #statusAt} rechnet den Ablauf ein. */
    public ExerciseProposalStatus getStatus() {
        return status;
    }

    /** Status zum Zeitpunkt {@code now}: offen nach {@code expiresAt} heißt abgelaufen. */
    public ExerciseProposalStatus statusAt(Instant now) {
        return status == ExerciseProposalStatus.OPEN && !now.isBefore(expiresAt) ? ExerciseProposalStatus.EXPIRED : status;
    }

    public String getDefinition() {
        return definition;
    }

    public String getSourceLinks() {
        return sourceLinks;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }

    public Instant getDecidedAt() {
        return decidedAt;
    }

    public UUID getExerciseId() {
        return exerciseId;
    }

    public void accept(UUID exerciseId, Instant now) {
        requireOpen(now);
        this.status = ExerciseProposalStatus.ACCEPTED;
        this.exerciseId = exerciseId;
        this.decidedAt = now;
    }

    public void discard(Instant now) {
        requireOpen(now);
        this.status = ExerciseProposalStatus.DISCARDED;
        this.decidedAt = now;
    }

    private void requireOpen(Instant now) {
        if (statusAt(now) != ExerciseProposalStatus.OPEN) {
            throw new IllegalStateException("Vorschlag nicht mehr offen");
        }
    }
}
