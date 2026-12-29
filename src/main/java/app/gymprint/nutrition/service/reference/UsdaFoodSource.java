package app.gymprint.nutrition.service.reference;

import java.net.URI;
import java.net.http.HttpRequest;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * USDA FoodData Central ({@code POST /fdc/v1/foods/search}, Daten gemeinfrei, CC0): Grundlebensmittel (Foundation, SR
 * Legacy) und verzehrfertige Gerichte (Survey), alle Werte je 100 g. Markenprodukte des US-Markts bleiben weg.
 */
@Component
@Order(2)
class UsdaFoodSource implements FoodSource {

    private static final List<String> TYPES = List.of("Foundation", "SR Legacy", "Survey (FNDDS)");

    private final FoodReferenceProperties properties;
    private final JsonMapper json;

    UsdaFoodSource(FoodReferenceProperties properties, JsonMapper json) {
        this.properties = properties;
        this.json = json;
    }

    @Override
    public String key() {
        return FoodReference.USDA;
    }

    @Override
    public String term(FoodQuery query) {
        return properties.usda().enabled() ? query.food() : null;
    }

    @Override
    public HttpRequest request(String term) {
        String body = json.writeValueAsString(Map.of("query", term, "dataType", TYPES, "pageSize", 25));
        // Schlüssel im Kopf statt in der Adresse, damit er in keinem Zugriffsprotokoll steht
        return HttpRequest.newBuilder(URI.create(FoodReferenceService.base(properties.usda().url()) + "/fdc/v1/foods/search"))
            .header("X-Api-Key", properties.usda().apiKey())
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body))
            .build();
    }

    @Override
    public List<FoodReference> parse(JsonNode body) {
        List<FoodReference> result = new ArrayList<>();
        for (JsonNode food : body.path("foods")) {
            JsonNode nutrients = food.path("foodNutrients");
            Double kcal = nutrient(nutrients, "208", 1008);
            // Neuere Foundation-Einträge nennen nur die Energie nach Atwater (spezifisch, sonst allgemein)
            if (kcal == null) {
                kcal = nutrient(nutrients, "958", 2048);
            }
            if (kcal == null) {
                kcal = nutrient(nutrients, "957", 2047);
            }
            Double carbs = nutrient(nutrients, "205", 1005);
            Double fibre = nutrient(nutrients, "291", 1079);
            // Die USDA zählt Ballaststoffe zu den Kohlenhydraten, Angaben in der EU nicht
            if (carbs != null && fibre != null) {
                carbs = Math.max(0, carbs - fibre);
            }
            FoodValues values = FoodValues.of(kcal, nutrient(nutrients, "203", 1003), carbs, nutrient(nutrients, "204", 1004));
            String name = FoodReferenceService.clean(food.path("description").asString(""));
            long id = food.path("fdcId").asLong(0);
            if (values != null && name != null && id > 0) {
                result.add(new FoodReference(key(), name, "https://fdc.nal.usda.gov/food-details/" + id + "/nutrients", values));
            }
        }
        return result;
    }

    private static Double nutrient(JsonNode nutrients, String number, int id) {
        for (JsonNode nutrient : nutrients) {
            if (nutrient.path("nutrientId").asInt(0) == id || number.equals(nutrient.path("nutrientNumber").asString(""))) {
                return FoodSource.number(nutrient.path("value"));
            }
        }
        return null;
    }
}
