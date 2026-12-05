package app.gymprint.nutrition.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Tagesziele einer Person (#93, docs/02 §3.3, FA-NUTR-05): genau ein Datensatz, die ID ist die Profil-ID. Fehlt er,
 * gelten {@link GoalValues#DEFAULTS}. Konfliktregel „neuester gewinnt“ je Feld ({@code fieldClock}).
 */
@Entity
@Table(name = "nutrition_goals")
public class NutritionGoals extends OwnedEntity {

    @Column(name = "kcal", nullable = false)
    private int kcal = GoalValues.DEFAULTS.kcal();

    @Column(name = "protein_g", nullable = false)
    private int proteinG = GoalValues.DEFAULTS.proteinG();

    @Column(name = "carbs_g", nullable = false)
    private int carbsG = GoalValues.DEFAULTS.carbsG();

    @Column(name = "fat_g", nullable = false)
    private int fatG = GoalValues.DEFAULTS.fatG();

    @Column(name = "water_ml", nullable = false)
    private int waterMl = GoalValues.DEFAULTS.waterMl();

    @Column(name = "field_clock")
    private String fieldClock;

    protected NutritionGoals() {}

    public NutritionGoals(UUID ownerId) {
        super(ownerId, ownerId);
    }

    public GoalValues values() {
        return new GoalValues(kcal, proteinG, carbsG, fatG, waterMl);
    }

    public void changeKcal(int kcal) {
        this.kcal = kcal;
    }

    public void changeProteinG(int proteinG) {
        this.proteinG = proteinG;
    }

    public void changeCarbsG(int carbsG) {
        this.carbsG = carbsG;
    }

    public void changeFatG(int fatG) {
        this.fatG = fatG;
    }

    public void changeWaterMl(int waterMl) {
        this.waterMl = waterMl;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
