package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Kurzes Training nur für heute (#106, docs/07 7.1): Variante des fälligen Programmtags (oder ohne Programm des
 * vorgeschlagenen Plans) für ein Zeitbudget. Plan und Programm bleiben unverändert; beim Start übernimmt das Gerät nur
 * Auswahl, Reihenfolge, Satzzahl und Pausen aus {@code exercises} (JSON-Liste mit {@code planExerciseId}, {@code sets},
 * {@code restSeconds}). Je Person und Tag höchstens eine; der Server schreibt sie, Geräte spiegeln sie.
 */
@Entity
@Table(name = "today_workout")
public class TodayWorkout extends OwnedEntity {

    @Column(name = "plan_id", nullable = false)
    private UUID planId;

    @Column(name = "program_day_id")
    private UUID programDayId;

    @Column(name = "for_date", nullable = false)
    private LocalDate forDate;

    @Column(name = "budget_minutes", nullable = false)
    private int budgetMinutes;

    @Column(name = "estimated_seconds", nullable = false)
    private int estimatedSeconds;

    @Column(name = "exercises", nullable = false)
    private String exercises = "[]";

    protected TodayWorkout() {}

    public TodayWorkout(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getPlanId() {
        return planId;
    }

    public UUID getProgramDayId() {
        return programDayId;
    }

    public LocalDate getForDate() {
        return forDate;
    }

    public int getBudgetMinutes() {
        return budgetMinutes;
    }

    public int getEstimatedSeconds() {
        return estimatedSeconds;
    }

    public String getExercises() {
        return exercises;
    }

    public void change(UUID planId, UUID programDayId, LocalDate forDate, int budgetMinutes, int estimatedSeconds, String exercises) {
        this.planId = planId;
        this.programDayId = programDayId;
        this.forDate = forDate;
        this.budgetMinutes = budgetMinutes;
        this.estimatedSeconds = estimatedSeconds;
        this.exercises = exercises;
    }
}
