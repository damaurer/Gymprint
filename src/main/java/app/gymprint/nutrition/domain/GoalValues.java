package app.gymprint.nutrition.domain;

/**
 * Tagesziele als Werte (FA-NUTR-05): Kalorien in kcal, Makronährstoffe in g, Wasser in ml. Startwerte wie in LOCALlift
 * ({@link #DEFAULTS}); gleich mit {@code DEFAULT_GOALS} im Client ({@code core/nutrition/nutrition.ts}).
 */
public record GoalValues(int kcal, int proteinG, int carbsG, int fatG, int waterMl) {
    public static final GoalValues DEFAULTS = new GoalValues(2500, 180, 280, 75, 3000);
}
