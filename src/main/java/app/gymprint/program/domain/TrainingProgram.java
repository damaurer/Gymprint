package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Trainingsprogramm einer Person (#106, docs/02 §3.3): Name, Status und aktive Version. Höchstens ein aktives Programm
 * je Person (FR-12, Teilindex {@code ux_training_program_owner_id_active}). Programme entstehen nur über
 * {@code ProgramService.activate} (Annahme eines Vorschlags #108, Rückkehr zu einer Version #110, Testdaten).
 */
@Entity
@Table(name = "training_program")
public class TrainingProgram extends OwnedEntity {

    public static final String ACTIVE = "active";
    public static final String ENDED = "ended";
    public static final int MAX_NAME = 100;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "status", nullable = false)
    private String status = ACTIVE;

    @Column(name = "active_version_id")
    private UUID activeVersionId;

    @Column(name = "ended_at")
    private Instant endedAt;

    protected TrainingProgram() {}

    public TrainingProgram(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public String getName() {
        return name;
    }

    public void changeName(String name) {
        this.name = name;
    }

    public String getStatus() {
        return status;
    }

    public boolean isActive() {
        return ACTIVE.equals(status);
    }

    public UUID getActiveVersionId() {
        return activeVersionId;
    }

    public void changeActiveVersionId(UUID activeVersionId) {
        this.activeVersionId = activeVersionId;
    }

    public Instant getEndedAt() {
        return endedAt;
    }

    public void end(Instant at) {
        this.status = ENDED;
        this.endedAt = at;
    }
}
