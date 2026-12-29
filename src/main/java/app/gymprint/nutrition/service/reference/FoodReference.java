package app.gymprint.nutrition.service.reference;

/**
 * Ein Treffer mit Nährwerten je 100 g.
 *
 * @param source Quelle: {@link #USDA} oder {@link #OPEN_FOOD_FACTS}
 * @param name Bezeichnung in der Quelle (USDA nur englisch)
 * @param url Seite des Lebensmittels bei der Quelle, zum Nachsehen
 */
public record FoodReference(String source, String name, String url, FoodValues per100) {
    public static final String USDA = "usda";
    public static final String OPEN_FOOD_FACTS = "open_food_facts";
}
