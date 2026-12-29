package app.gymprint.nutrition.service.reference;

/** Nährwerte je 100 g (bzw. 100 ml): kcal ganzzahlig, Makronährstoffe in g mit einer Nachkommastelle oder leer. */
public record FoodValues(int kcal, Double proteinG, Double carbsG, Double fatG) {

    /** Reines Fett hat 900 kcal je 100 g; mehr ist ein Fehler in den Daten. */
    static final double MAX_KCAL = 900;
    /** Etwas über 100 g, weil gerundete Werte sich aufaddieren. */
    static final double MAX_SUM = 105;

    /**
     * Prüft und rundet; {@code null}, wenn die Werte nicht stimmen können. Fehlen die Kalorien, ergeben sie sich aus
     * vollständigen Makronährstoffen (4/4/9 kcal je g).
     */
    public static FoodValues of(Double kcal, Double proteinG, Double carbsG, Double fatG) {
        Double protein = grams(proteinG);
        Double carbs = grams(carbsG);
        Double fat = grams(fatG);
        if ((protein == null ? 0 : protein) + (carbs == null ? 0 : carbs) + (fat == null ? 0 : fat) > MAX_SUM) {
            return null;
        }
        Double energy = kcal;
        if (energy == null && protein != null && carbs != null && fat != null) {
            energy = Math.min(MAX_KCAL, 4 * protein + 4 * carbs + 9 * fat);
        }
        if (energy == null || !Double.isFinite(energy) || energy < 0 || energy > MAX_KCAL + 5) {
            return null;
        }
        return new FoodValues((int) Math.round(energy), protein, carbs, fat);
    }

    private static Double grams(Double value) {
        return value == null || !Double.isFinite(value) || value < 0 || value > 100 ? null : Math.round(value * 10) / 10.0;
    }
}
