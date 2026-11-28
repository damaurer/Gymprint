package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Trainingstag einer Programmversion (#106, docs/02 §3.3): Bezeichnung (z. B. „Tag A Push“), Wochentag im Wochenplan
 * (1 = Montag bis 7 = Sonntag, leer ohne festen Tag), Reihenfolge und genau ein Trainingsplan. Den Wochentag ändert die
 * Person dauerhaft über die Synchronisation („Dauerhaft verschieben“, FA-DAY-02).
 */
@Entity
@Table(name = "program_day")
public class ProgramDay extends OwnedEntity {

    public static final int MAX_LABEL = 60;

    @Column(name = "version_id", nullable = false, updatable = false)
    private UUID versionId;

    @Column(name = "plan_id")
    private UUID planId;

    @Column(name = "label", nullable = false)
    private String label;

    @Column(name = "weekday")
    private Integer weekday;

    @Column(name = "position", nullable = false)
    private int position;

    @Column(name = "field_clock", nullable = false)
    private String fieldClock = "";

    protected ProgramDay() {}

    public ProgramDay(UUID id, UUID ownerId, UUID versionId) {
        super(id, ownerId);
        this.versionId = versionId;
    }

    public UUID getVersionId() {
        return versionId;
    }

    public UUID getPlanId() {
        return planId;
    }

    public void changePlanId(UUID planId) {
        this.planId = planId;
    }

    public String getLabel() {
        return label;
    }

    public void changeLabel(String label) {
        this.label = label;
    }

    public Integer getWeekday() {
        return weekday;
    }

    public void changeWeekday(Integer weekday) {
        this.weekday = weekday;
    }

    public int getPosition() {
        return position;
    }

    public void changePosition(int position) {
        this.position = position;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
