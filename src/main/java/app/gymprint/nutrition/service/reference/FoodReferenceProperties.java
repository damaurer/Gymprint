package app.gymprint.nutrition.service.reference;

import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Referenzwerte für Lebensmittel (ADR 0128, docs/03 B4).
 *
 * @param timeout Zeitlimit je Anfrage an eine Quelle
 * @param usda USDA FoodData Central; ohne Schlüssel aus
 * @param openFoodFacts Open Food Facts; ohne Adresse aus
 */
@ConfigurationProperties(prefix = "gymprint.nutrition.references")
public record FoodReferenceProperties(@DefaultValue("5s") Duration timeout, @DefaultValue Usda usda, @DefaultValue OpenFoodFacts openFoodFacts) {

    /** @param apiKey kostenloser Schlüssel von api.data.gov, nur aus dem Geheimnisspeicher */
    public record Usda(@DefaultValue("https://api.nal.usda.gov") URI url, String apiKey) {
        public boolean enabled() {
            return url != null && !url.toString().isBlank() && apiKey != null && !apiKey.isBlank();
        }

        @Override
        public String toString() {
            return "Usda[url=" + url + ", enabled=" + enabled() + "]";
        }
    }

    /**
     * @param userAgent Kennung der App, die Open Food Facts verlangt
     * @param perMinute höchstens so viele Suchen je Minute (Open Food Facts erlaubt 10 je Adresse)
     */
    public record OpenFoodFacts(@DefaultValue("https://world.openfoodfacts.org") URI url, @DefaultValue("Gymprint") String userAgent, @DefaultValue("8") int perMinute) {
        public boolean enabled() {
            return url != null && !url.toString().isBlank();
        }
    }
}
