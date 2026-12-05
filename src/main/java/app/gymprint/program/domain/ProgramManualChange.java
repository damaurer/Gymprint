package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Protokoll manueller Änderungen an Programmtagen (#106, FA-PROG-19): Übung bzw. Tag, Feld, vorher, nachher und
 * Zeitpunkt. Entsteht beim Bearbeiten des Plans eines Programmtags und bei dauerhaften Verschiebungen; die
 * Momentaufnahme eines Vorschlags (#107) liest es, damit der Agent bewusste Entscheidungen respektiert. Die Werte sind
 * kurze, normierte Angaben (Übungs-ID, Zahl der Sätze, Wochentag), nie Freitext.
 */
@Entity
@Table(name = "program_manual_change")
public class ProgramManualChange extends OwnedEntity {

    public static final int MAX_VALUE = 200;

    @Column(name = "program_day_id")
    private UUID programDayId;

    @Column(name = "exercise_id")
    private UUID exerciseId;

    @Column(name = "field", nullable = false)
    private String field;

    @Column(name = "before_value")
    private String beforeValue;

    @Column(name = "after_value")
    private String afterValue;

    @Column(name = "changed_at", nullable = false)
    private Instant changedAt;

    protected ProgramManualChange() {}

    public ProgramManualChange(UUID id, UUID ownerId, UUID programDayId, UUID exerciseId, String field, String beforeValue, String afterValue, Instant changedAt) {
        super(id, ownerId);
        this.programDayId = programDayId;
        this.exerciseId = exerciseId;
        this.field = field;
        this.beforeValue = beforeValue;
        this.afterValue = afterValue;
        this.changedAt = changedAt;
    }

    public UUID getProgramDayId() {
        return programDayId;
    }

    public UUID getExerciseId() {
        return exerciseId;
    }

    public String getField() {
        return field;
    }

    public String getBeforeValue() {
        return beforeValue;
    }

    public String getAfterValue() {
        return afterValue;
    }

    public Instant getChangedAt() {
        return changedAt;
    }
}
