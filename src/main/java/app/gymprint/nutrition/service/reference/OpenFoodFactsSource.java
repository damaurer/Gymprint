package app.gymprint.nutrition.service.reference;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;

/**
 * Open Food Facts (Volltextsuche {@code /cgi/search.pl}, Daten unter ODbL mit Nennung der Quelle): verpackte Produkte
 * mit Marke, Werte je 100 g bzw. 100 ml. Die Grenze der Quelle gilt je Serveradresse, deshalb zählt der Server mit.
 */
@Component
@Order(1)
class OpenFoodFactsSource implements FoodSource {

    private final FoodReferenceProperties properties;
    private final Clock clock;
    private final Deque<Instant> recent = new ArrayDeque<>();

    OpenFoodFactsSource(FoodReferenceProperties properties, Clock clock) {
        this.properties = properties;
        this.clock = clock;
    }

    @Override
    public String key() {
        return FoodReference.OPEN_FOOD_FACTS;
    }

    @Override
    public String term(FoodQuery query) {
        return properties.openFoodFacts().enabled() ? query.product() : null;
    }

    @Override
    public synchronized boolean acquire() {
        Instant now = clock.instant();
        while (!recent.isEmpty() && !recent.peekFirst().isAfter(now.minus(Duration.ofMinutes(1)))) {
            recent.removeFirst();
        }
        if (recent.size() >= properties.openFoodFacts().perMinute()) {
            return false;
        }
        recent.addLast(now);
        return true;
    }

    @Override
    public HttpRequest request(String term) {
        URI uri = URI.create(
            FoodReferenceService.base(properties.openFoodFacts().url()) +
            "/cgi/search.pl?action=process&search_simple=1&json=1&page_size=10&fields=code,product_name,brands,nutriments&search_terms=" +
            URLEncoder.encode(term, StandardCharsets.UTF_8)
        );
        return HttpRequest.newBuilder(uri).header("User-Agent", properties.openFoodFacts().userAgent()).GET().build();
    }

    @Override
    public List<FoodReference> parse(JsonNode body) {
        List<FoodReference> result = new ArrayList<>();
        for (JsonNode product : body.path("products")) {
            JsonNode nutriments = product.path("nutriments");
            Double kcal = FoodSource.number(nutriments.path("energy-kcal_100g"));
            Double kilojoules = FoodSource.number(nutriments.path("energy_100g"));
            if (kcal == null && kilojoules != null) {
                kcal = kilojoules / 4.184;
            }
            FoodValues values = FoodValues.of(
                kcal,
                FoodSource.number(nutriments.path("proteins_100g")),
                FoodSource.number(nutriments.path("carbohydrates_100g")),
                FoodSource.number(nutriments.path("fat_100g"))
            );
            String name = product.path("product_name").asString("").strip();
            // Mehrere Marken sind mit Komma getrennt, die erste reicht
            String brand = product.path("brands").asString("").split(",")[0].strip();
            String full = FoodReferenceService.clean(brand.isEmpty() || name.toLowerCase(java.util.Locale.ROOT).contains(brand.toLowerCase(java.util.Locale.ROOT)) ? name : brand + " " + name);
            String code = product.path("code").asString("");
            if (values != null && !name.isEmpty() && full != null && code.matches("\\d{4,24}")) {
                result.add(new FoodReference(key(), full, "https://world.openfoodfacts.org/product/" + code, values));
            }
        }
        return result;
    }
}
