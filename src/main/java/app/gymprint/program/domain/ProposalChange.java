package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Eine Änderung eines Planvorschlags (#107, docs/02 §3.3): Art ({@code exercise_replaced}, {@code exercise_added},
 * {@code exercise_removed}, {@code sets_reps_changed}, {@code weight_changed}, {@code day_added}, {@code day_removed}),
 * betroffener Tag und Position, alte und neue Übung, Grund aus der festen Liste (FR-15), Erklärung und die Fakten der
 * Momentaufnahme, auf die sie sich stützt (JSON-Liste der IDs, TNFA-12). Entscheidung ({@code open}, {@code accepted}, {@code rejected}) trifft die Person in #108.
 */
@Entity
@Table(name = "proposal_change")
public class ProposalChange extends OwnedEntity {

    public static final String DECISION_OPEN = "open";
    public static final String DECISION_ACCEPTED = "accepted";
    public static final String DECISION_REJECTED = "rejected";

    @Column(name = "proposal_id", nullable = false, updatable = false)
    private UUID proposalId;

    @Column(name = "position", nullable = false)
    private int position;

    @Column(name = "kind", nullable = false)
    private String kind;

    @Column(name = "day_index")
    private Integer dayIndex;

    @Column(name = "day_label")
    private String dayLabel;

    @Column(name = "slot_key")
    private String slotKey;

    @Column(name = "old_exercise_id")
    private UUID oldExerciseId;

    @Column(name = "new_exercise_id")
    private UUID newExerciseId;

    @Column(name = "reason", nullable = false)
    private String reason;

    @Column(name = "explanation", nullable = false)
    private String explanation;

    @Column(name = "facts", nullable = false)
    private String facts = "[]";

    @Column(name = "decision", nullable = false)
    private String decision = DECISION_OPEN;

    protected ProposalChange() {}

    public ProposalChange(UUID id, UUID ownerId, UUID proposalId, int position) {
        super(id, ownerId);
        this.proposalId = proposalId;
        this.position = position;
    }

    public UUID getProposalId() {
        return proposalId;
    }

    public int getPosition() {
        return position;
    }

    public String getKind() {
        return kind;
    }

    public void changeKind(String kind) {
        this.kind = kind;
    }

    public Integer getDayIndex() {
        return dayIndex;
    }

    public String getDayLabel() {
        return dayLabel;
    }

    public void changeDay(Integer dayIndex, String dayLabel) {
        this.dayIndex = dayIndex;
        this.dayLabel = dayLabel;
    }

    public String getSlotKey() {
        return slotKey;
    }

    public void changeSlotKey(String slotKey) {
        this.slotKey = slotKey;
    }

    public UUID getOldExerciseId() {
        return oldExerciseId;
    }

    public UUID getNewExerciseId() {
        return newExerciseId;
    }

    public void changeExercises(UUID oldExerciseId, UUID newExerciseId) {
        this.oldExerciseId = oldExerciseId;
        this.newExerciseId = newExerciseId;
    }

    public String getReason() {
        return reason;
    }

    public void changeReason(String reason) {
        this.reason = reason;
    }

    public String getExplanation() {
        return explanation;
    }

    public void changeExplanation(String explanation) {
        this.explanation = explanation;
    }

    public String getFacts() {
        return facts;
    }

    public void changeFacts(String facts) {
        this.facts = facts;
    }

    public String getDecision() {
        return decision;
    }

    public void decide(String decision) {
        this.decision = decision;
    }
}
