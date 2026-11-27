package app.gymprint.nutrition.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Ein Ernährungseintrag (#93, docs/02 §3.3, FA-NUTR-02): Bezeichnung, Kalorien, Makronährstoffe in g (eine
 * Nachkommastelle, leer = nicht angegeben), Mahlzeit und Zeitpunkt. Gehört zu genau einem {@link NutritionDay} der
 * Person; das Datum kommt vom Gerät (Kalendertag in der Zeitzone der Person), der Tag folgt ihm. „Favorit“ markiert
 * Einträge für die Liste „Häufig“ (FA-NUTR-07). Konfliktregel „neuester gewinnt“ je Feld.
 */
@Entity
@Table(name = "food_entry")
public class FoodEntry extends OwnedEntity {

    @Column(name = "nutrition_day_id", nullable = false)
    private UUID nutritionDayId;

    @Column(name = "calendar_date", nullable = false)
    private LocalDate date;

    @Column(name = "name", nullable = false, length = 80)
    private String name;

    @Column(name = "kcal", nullable = false)
    private int kcal;

    @Column(name = "protein_g", precision = 5, scale = 1)
    private BigDecimal proteinG;

    @Column(name = "carbs_g", precision = 5, scale = 1)
    private BigDecimal carbsG;

    @Column(name = "fat_g", precision = 5, scale = 1)
    private BigDecimal fatG;

    @Convert(converter = MealTypeConverter.class)
    @Column(name = "meal", nullable = false, length = 20)
    private MealType meal;

    @Column(name = "eaten_at")
    private Instant eatenAt;

    @Column(name = "favorite", nullable = false)
    private boolean favorite;

    @Column(name = "field_clock")
    private String fieldClock;

    protected FoodEntry() {}

    public FoodEntry(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getNutritionDayId() {
        return nutritionDayId;
    }

    public void changeNutritionDayId(UUID nutritionDayId) {
        this.nutritionDayId = nutritionDayId;
    }

    public LocalDate getDate() {
        return date;
    }

    public void changeDate(LocalDate date) {
        this.date = date;
    }

    public String getName() {
        return name;
    }

    public void changeName(String name) {
        this.name = name;
    }

    public int getKcal() {
        return kcal;
    }

    public void changeKcal(int kcal) {
        this.kcal = kcal;
    }

    public BigDecimal getProteinG() {
        return proteinG;
    }

    public void changeProteinG(BigDecimal proteinG) {
        this.proteinG = proteinG;
    }

    public BigDecimal getCarbsG() {
        return carbsG;
    }

    public void changeCarbsG(BigDecimal carbsG) {
        this.carbsG = carbsG;
    }

    public BigDecimal getFatG() {
        return fatG;
    }

    public void changeFatG(BigDecimal fatG) {
        this.fatG = fatG;
    }

    public MealType getMeal() {
        return meal;
    }

    public void changeMeal(MealType meal) {
        this.meal = meal;
    }

    public Instant getEatenAt() {
        return eatenAt;
    }

    public void changeEatenAt(Instant eatenAt) {
        this.eatenAt = eatenAt;
    }

    public boolean isFavorite() {
        return favorite;
    }

    public void changeFavorite(boolean favorite) {
        this.favorite = favorite;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
