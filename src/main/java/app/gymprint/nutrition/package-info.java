/**
 * Fachmodul {@code nutrition}: Ernährung (#93, FA-NUTR-01 bis 07, ADR 0066). Tage mit Wasser und der Momentaufnahme
 * der Tagesziele ({@code NutritionDay}), Einträge je Mahlzeit ({@code FoodEntry}) und die Tagesziele
 * ({@code NutritionGoals}), alles über die Synchronisation; Tageswerte gegen das damals gültige Ziel für die Statistik
 * über {@link app.gymprint.nutrition.service.NutritionStatistics}.
 * Referenzwerte je 100 g aus dem Internet liefert {@code service.reference} (ADR 0128).
 *
 * <p>Hängt von {@code account}, {@code exercise} (nur {@code WireValue}) und {@code sync} ab.
 */
package app.gymprint.nutrition;
