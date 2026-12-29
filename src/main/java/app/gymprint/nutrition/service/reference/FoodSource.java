package app.gymprint.nutrition.service.reference;

import java.net.http.HttpRequest;
import java.util.List;
import tools.jackson.databind.JsonNode;

/** Eine Quelle für Nährwerte: baut die Anfrage und liest die Antwort; senden und zwischenspeichern macht der Dienst. */
interface FoodSource {
    String key();

    /** Suchbegriff dieser Quelle für die Anfrage; {@code null}, wenn sie dafür nicht zuständig oder nicht eingerichtet ist. */
    String term(FoodQuery query);

    /** Darf jetzt gefragt werden (Grenze der Quelle)? Zählt die Anfrage. */
    default boolean acquire() {
        return true;
    }

    HttpRequest request(String term);

    List<FoodReference> parse(JsonNode body);

    /** Zahl aus einem Feld, auch als Text geschrieben; sonst {@code null}. */
    static Double number(JsonNode node) {
        if (node.isNumber()) {
            return node.asDouble();
        }
        if (node.isString()) {
            try {
                return Double.valueOf(node.asString().strip());
            } catch (NumberFormatException e) {
                return null;
            }
        }
        return null;
    }
}
