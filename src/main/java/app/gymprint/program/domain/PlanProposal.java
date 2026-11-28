package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Planvorschlag des Trainers (#107, docs/02 §3.3, §3.7.9, ADR 0080): Status, Auslöser, Art (neues Programm,
 * Intensitätsanpassung oder Umbau), Gym des Programms, Gesamterklärung, vorgeschlagene Version und Momentaufnahme
 * (beides JSON). Je Person höchstens einer offen (FR-12) und höchstens einer in Erstellung. Schreibt nur der Server.
 */
@Entity
@Table(name = "plan_proposal")
public class PlanProposal extends OwnedEntity {

    public static final String GENERATING = "generating";
    public static final String OPEN = "open";
    public static final String SUPERSEDED = "superseded";
    public static final String FAILED = "failed";
    public static final String ACCEPTED = "accepted";
    public static final String PARTIALLY_ACCEPTED = "partially_accepted";
    public static final String REJECTED = "rejected";
    public static final String EXPIRED = "expired";

    public static final int MAX_FEEDBACK = 500;
    public static final int MAX_EXPLANATION = 4000;

    @Column(name = "program_id")
    private UUID programId;

    @Column(name = "previous_proposal_id")
    private UUID previousProposalId;

    @Column(name = "status", nullable = false)
    private String status = GENERATING;

    @Column(name = "trigger_kind", nullable = false, updatable = false)
    private String trigger;

    @Column(name = "trigger_rule")
    private String triggerRule;

    @Column(name = "kind", nullable = false)
    private String kind;

    @Column(name = "gym_id")
    private UUID gymId;

    @Column(name = "feedback", updatable = false)
    private String feedback;

    @Column(name = "valid_until")
    private Instant validUntil;

    @Column(name = "explanation")
    private String explanation;

    @Column(name = "proposed_version", nullable = false)
    private String proposedVersion = "{}";

    @Column(name = "basis", nullable = false)
    private String basis = "{}";

    @Column(name = "failure_reason")
    private String failureReason;

    @Column(name = "rejection_reason")
    private String rejectionReason;

    @Column(name = "requested_kind")
    private String requestedKind;

    @Column(name = "reminded_at")
    private Instant remindedAt;

    @Column(name = "decided_at")
    private Instant decidedAt;

    @Column(name = "started_at", nullable = false, updatable = false)
    private Instant startedAt;

    @Column(name = "finished_at")
    private Instant finishedAt;

    protected PlanProposal() {}

    public PlanProposal(UUID id, UUID ownerId, String trigger, String kind, Instant startedAt) {
        super(id, ownerId);
        this.trigger = trigger;
        this.kind = kind;
        this.startedAt = startedAt;
    }

    public UUID getProgramId() {
        return programId;
    }

    public void changeProgramId(UUID programId) {
        this.programId = programId;
    }

    public UUID getPreviousProposalId() {
        return previousProposalId;
    }

    public void changePreviousProposalId(UUID previousProposalId) {
        this.previousProposalId = previousProposalId;
    }

    public String getStatus() {
        return status;
    }

    public void changeStatus(String status) {
        this.status = status;
    }

    public String getTrigger() {
        return trigger;
    }

    public String getTriggerRule() {
        return triggerRule;
    }

    public void changeTriggerRule(String triggerRule) {
        this.triggerRule = triggerRule;
    }

    public String getKind() {
        return kind;
    }

    public void changeKind(String kind) {
        this.kind = kind;
    }

    public UUID getGymId() {
        return gymId;
    }

    public void changeGymId(UUID gymId) {
        this.gymId = gymId;
    }

    public String getFeedback() {
        return feedback;
    }

    public void changeFeedback(String feedback) {
        this.feedback = feedback;
    }

    public Instant getValidUntil() {
        return validUntil;
    }

    public void changeValidUntil(Instant validUntil) {
        this.validUntil = validUntil;
    }

    public String getExplanation() {
        return explanation;
    }

    public void changeExplanation(String explanation) {
        this.explanation = explanation;
    }

    public String getProposedVersion() {
        return proposedVersion;
    }

    public void changeProposedVersion(String proposedVersion) {
        this.proposedVersion = proposedVersion;
    }

    public String getBasis() {
        return basis;
    }

    public void changeBasis(String basis) {
        this.basis = basis;
    }

    public String getFailureReason() {
        return failureReason;
    }

    public void changeFailureReason(String failureReason) {
        this.failureReason = failureReason;
    }

    public String getRejectionReason() {
        return rejectionReason;
    }

    public void changeRejectionReason(String rejectionReason) {
        this.rejectionReason = rejectionReason;
    }

    /** Gewünschte Art aus der nächtlichen Entscheidung ({@code intensity} oder {@code rebuild}, #109); sonst leer. */
    public String getRequestedKind() {
        return requestedKind;
    }

    public void changeRequestedKind(String requestedKind) {
        this.requestedKind = requestedKind;
    }

    /** Erinnerung „läuft bald ab“ verschickt (FA-PROG-15, genau einmal). */
    public Instant getRemindedAt() {
        return remindedAt;
    }

    public Instant getDecidedAt() {
        return decidedAt;
    }

    /** Entscheidung der Person (#108): angenommen, teilweise angenommen oder abgelehnt. */
    public void decide(String status, Instant at) {
        this.status = status;
        this.decidedAt = at;
    }

    public Instant getStartedAt() {
        return startedAt;
    }

    public Instant getFinishedAt() {
        return finishedAt;
    }

    public void finish(Instant at) {
        this.finishedAt = at;
    }
}
