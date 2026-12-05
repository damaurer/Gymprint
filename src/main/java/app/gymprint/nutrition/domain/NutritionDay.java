package app.gymprint.nutrition.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Ein Ernährungstag (#93, docs/02 §3.3): Kalendertag in der Zeitzone der Person, eindeutig je Person und Datum; die ID
 * ist aus beiden abgeleitet ({@code NutritionIds}). Wasser ist ein Zähler (nie unter 0). Die Tagesziele stehen als
 * Momentaufnahme am Tag ({@code goal*}, leer = damals unbekannt); sie schreibt nur der Server.
 */
@Entity
@Table(name = "nutrition_day")
public class NutritionDay extends OwnedEntity {

    /** Obergrenze des Wasserzählers je Tag, gegen Tippfehler und Missbrauch. */
    public static final int MAX_WATER_ML = 50_000;

    @Column(name = "calendar_date", nullable = false, updatable = false)
    private LocalDate date;

    @Column(name = "water_ml", nullable = false)
    private int waterMl;

    @Column(name = "goal_kcal")
    private Integer goalKcal;

    @Column(name = "goal_protein_g")
    private Integer goalProteinG;

    @Column(name = "goal_carbs_g")
    private Integer goalCarbsG;

    @Column(name = "goal_fat_g")
    private Integer goalFatG;

    @Column(name = "goal_water_ml")
    private Integer goalWaterMl;

    protected NutritionDay() {}

    public NutritionDay(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public LocalDate getDate() {
        return date;
    }

    public void changeDate(LocalDate date) {
        this.date = date;
    }

    public int getWaterMl() {
        return waterMl;
    }

    /** Addiert eine Differenz; der Zähler bleibt zwischen 0 und {@link #MAX_WATER_ML}. */
    public void addWater(int deltaMl) {
        this.waterMl = Math.clamp((long) waterMl + deltaMl, 0, MAX_WATER_ML);
    }

    public void changeWaterMl(int waterMl) {
        this.waterMl = Math.clamp(waterMl, 0, MAX_WATER_ML);
    }

    /** Momentaufnahme der Ziele; leer, wenn der Tag älter ist als die Aufzeichnung. */
    public GoalValues goals() {
        if (goalKcal == null || goalProteinG == null || goalCarbsG == null || goalFatG == null || goalWaterMl == null) {
            return null;
        }
        return new GoalValues(goalKcal, goalProteinG, goalCarbsG, goalFatG, goalWaterMl);
    }

    /** Liefert {@code true}, wenn sich die Momentaufnahme geändert hat. */
    public boolean snapshotGoals(GoalValues goals) {
        if (goals == null || goals.equals(goals())) {
            return false;
        }
        goalKcal = goals.kcal();
        goalProteinG = goals.proteinG();
        goalCarbsG = goals.carbsG();
        goalFatG = goals.fatG();
        goalWaterMl = goals.waterMl();
        return true;
    }
}
