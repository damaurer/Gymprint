package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Änderung des Wochenplans nur für eine Woche (#106, FA-DAY-02): ein Trainingstag verschoben oder getauscht (neues
 * Datum) oder ausgelassen. Je Trainingstag und Woche höchstens eine; die ID ist aus Person, Tag und Woche abgeleitet
 * ({@code ProgramIds.scheduleOverride}), damit zwei Geräte offline denselben Datensatz anlegen.
 */
@Entity
@Table(name = "schedule_override")
public class ScheduleOverride extends OwnedEntity {

    @Column(name = "program_day_id", nullable = false, updatable = false)
    private UUID programDayId;

    @Column(name = "week_start", nullable = false, updatable = false)
    private LocalDate weekStart;

    @Column(name = "kind", nullable = false)
    private String kind;

    @Column(name = "new_date")
    private LocalDate newDate;

    @Column(name = "field_clock", nullable = false)
    private String fieldClock = "";

    protected ScheduleOverride() {}

    public ScheduleOverride(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getProgramDayId() {
        return programDayId;
    }

    public void changeProgramDayId(UUID programDayId) {
        this.programDayId = programDayId;
    }

    public LocalDate getWeekStart() {
        return weekStart;
    }

    public void changeWeekStart(LocalDate weekStart) {
        this.weekStart = weekStart;
    }

    public String getKind() {
        return kind;
    }

    public void changeKind(String kind) {
        this.kind = kind;
    }

    public LocalDate getNewDate() {
        return newDate;
    }

    public void changeNewDate(LocalDate newDate) {
        this.newDate = newDate;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
