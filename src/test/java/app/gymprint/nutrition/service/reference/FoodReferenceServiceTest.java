package app.gymprint.nutrition.service.reference;

import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Auswahl der Treffer und Lesen der Antworten von USDA und Open Food Facts (ADR 0128). */
class FoodReferenceServiceTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final FoodReferenceProperties PROPERTIES = new FoodReferenceProperties(
        Duration.ofSeconds(1),
        new FoodReferenceProperties.Usda(URI.create("https://usda.example"), "geheim"),
        new FoodReferenceProperties.OpenFoodFacts(URI.create("https://off.example/"), "Gymprint", 2)
    );

    private static FoodReference hit(String name, int kcal) {
        return new FoodReference(FoodReference.USDA, name, "https://usda.example/1", new FoodValues(kcal, null, null, null));
    }

    @Test
    void prefersMatchingWordsAndSortsOutImplausibleValues() {
        List<FoodReference> ranked = FoodReferenceService.rank(
            "rice, white, cooked",
            130,
            List.of(hit("Rice, white, raw", 365), hit("Rice crackers", 416), hit("Rice, white, cooked, with butter and herbs", 160), hit("Rice, white, cooked", 129), hit("RICE, WHITE, COOKED", 129), hit("Potatoes, cooked", 87))
        );
        assertThat(ranked).extracting(FoodReference::name).containsExactly("Rice, white, cooked", "Rice, white, cooked, with butter and herbs");
    }

    @Test
    void singularAndSmallValuesStillMatch() {
        assertThat(FoodReferenceService.rank("tomato, raw", 40, List.of(hit("Tomatoes, raw", 18)))).hasSize(1);
        assertThat(FoodReferenceService.rank("crème brûlée", null, List.of(hit("Creme brulee", 330)))).hasSize(1);
        assertThat(FoodReferenceService.rank("??", null, List.of(hit("Apple", 52)))).isEmpty();
    }

    @Test
    void readsUsdaValuesWithoutFibreAndWithAtwaterEnergy() {
        List<FoodReference> found = new UsdaFoodSource(PROPERTIES, JSON).parse(
            JSON.readTree(
                """
                {"foods": [
                  {"fdcId": 1, "description": "Broccoli, cooked", "foodNutrients": [
                    {"nutrientId": 1008, "nutrientNumber": "208", "unitName": "KCAL", "value": 35},
                    {"nutrientId": 1062, "nutrientNumber": "268", "unitName": "kJ", "value": 146},
                    {"nutrientId": 1003, "nutrientNumber": "203", "value": 2.38},
                    {"nutrientId": 1005, "nutrientNumber": "205", "value": 7.18},
                    {"nutrientId": 1079, "nutrientNumber": "291", "value": 3.3},
                    {"nutrientId": 1004, "nutrientNumber": "204", "value": 0.41}]},
                  {"fdcId": 2, "description": "Broccoli, raw", "foodNutrients": [{"nutrientId": 2047, "nutrientNumber": "957", "value": 39}, {"nutrientId": 2048, "nutrientNumber": "958", "value": 31}]},
                  {"fdcId": 3, "description": "Ohne Werte", "foodNutrients": []},
                  {"fdcId": 4, "description": "Unmöglich", "foodNutrients": [{"nutrientId": 1008, "value": 4000}]}
                ]}"""
            )
        );
        assertThat(found).hasSize(2);
        assertThat(found.getFirst().per100()).isEqualTo(new FoodValues(35, 2.4, 3.9, 0.4));
        assertThat(found.getFirst().url()).isEqualTo("https://fdc.nal.usda.gov/food-details/1/nutrients");
        assertThat(found.get(1).per100().kcal()).isEqualTo(31);
    }

    @Test
    void readsOpenFoodFactsWithBrandAndKilojoules() {
        List<FoodReference> found = source(Clock.systemUTC()).parse(
            JSON.readTree(
                """
                {"products": [
                  {"code": "4001234567890", "product_name": "Skyr Natur", "brands": "Musterhof,Andere", "nutriments": {"energy-kcal_100g": "63", "proteins_100g": 11, "carbohydrates_100g": 4, "fat_100g": 0.2}},
                  {"code": "4001234567891", "product_name": "Musterhof Quark", "brands": "Musterhof", "nutriments": {"energy_100g": 418.4}},
                  {"code": "../x", "product_name": "Falscher Code", "nutriments": {"energy-kcal_100g": 10}},
                  {"code": "4001234567892", "product_name": "Ohne Energie", "nutriments": {}}
                ]}"""
            )
        );
        assertThat(found).extracting(FoodReference::name).containsExactly("Musterhof Skyr Natur", "Musterhof Quark");
        assertThat(found.getFirst().per100()).isEqualTo(new FoodValues(63, 11.0, 4.0, 0.2));
        assertThat(found.get(1).per100().kcal()).isEqualTo(100);
    }

    @Test
    void openFoodFactsStaysBelowItsLimitPerMinute() {
        Instant start = Instant.parse("2026-12-29T08:00:00Z");
        Instant[] now = { start };
        Clock clock = new Clock() {
            @Override
            public java.time.ZoneId getZone() {
                return ZoneOffset.UTC;
            }

            @Override
            public Clock withZone(java.time.ZoneId zone) {
                return this;
            }

            @Override
            public Instant instant() {
                return now[0];
            }
        };
        OpenFoodFactsSource source = source(clock);
        assertThat(source.acquire()).isTrue();
        assertThat(source.acquire()).isTrue();
        assertThat(source.acquire()).isFalse();
        now[0] = start.plusSeconds(60);
        assertThat(source.acquire()).isTrue();
    }

    @Test
    void keyTravelsInTheHeaderAndMissingKeySwitchesTheSourceOff() {
        UsdaFoodSource usda = new UsdaFoodSource(PROPERTIES, JSON);
        assertThat(usda.request("apple").uri().toString()).isEqualTo("https://usda.example/fdc/v1/foods/search");
        assertThat(usda.request("apple").headers().firstValue("X-Api-Key")).contains("geheim");
        assertThat(PROPERTIES.toString()).doesNotContain("geheim");
        FoodReferenceProperties without = new FoodReferenceProperties(Duration.ofSeconds(1), new FoodReferenceProperties.Usda(URI.create("https://usda.example"), ""), PROPERTIES.openFoodFacts());
        assertThat(new UsdaFoodSource(without, JSON).term(new FoodQuery("apple", null, 52))).isNull();
        assertThat(source(Clock.systemUTC()).request("Müsli & Co").uri().getRawQuery()).endsWith("search_terms=M%C3%BCsli+%26+Co");
    }

    @Test
    void valuesAreCheckedAndEnergyCompletedFromMacros() {
        assertThat(FoodValues.of(null, 10.0, 20.0, 5.0)).isEqualTo(new FoodValues(165, 10.0, 20.0, 5.0));
        assertThat(FoodValues.of(null, 10.0, null, 5.0)).isNull();
        assertThat(FoodValues.of(300.0, 60.0, 60.0, 0.0)).isNull();
        assertThat(FoodValues.of(52.4, -1.0, null, null)).isEqualTo(new FoodValues(52, null, null, null));
    }

    private static OpenFoodFactsSource source(Clock clock) {
        return new OpenFoodFactsSource(PROPERTIES, clock);
    }
}
