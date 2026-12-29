package app.gymprint.nutrition.service.reference;

/**
 * Wonach gesucht wird.
 *
 * @param food englische allgemeine Bezeichnung, z. B. „rice, white, cooked“
 * @param product Marke und Produktname einer Packung oder {@code null}; nur dann wird bei Open Food Facts gesucht
 * @param estimateKcal geschätzte Kalorien je 100 g oder {@code null}: sortiert unpassende Treffer aus (roher statt
 *     gekochter Reis)
 */
public record FoodQuery(String food, String product, Integer estimateKcal) {}
