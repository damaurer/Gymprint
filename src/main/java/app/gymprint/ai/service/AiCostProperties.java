package app.gymprint.ai.service;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Kosten der Modellaufrufe für die Überwachung (#124, docs/03 B6 „LLM-Anbieter“): Preise je Modell in Euro je Million
 * Tokens und das Monatsbudget. Daraus entsteht der Zähler {@code gymprint.ai.cost} (Tokens mal Preis); der Alarm
 * vergleicht ihn mit {@code gymprint.ai.budget.monthly}. Ein Modell ohne Preis zählt {@code gymprint.ai.tokens.unpriced}.
 *
 * @param monthlyBudget Monatsbudget in Euro über alle Zwecke; leer = kein Budgetalarm
 * @param prices Preise je Modellname (wie in der Modellkonfiguration)
 */
@ConfigurationProperties(prefix = "gymprint.ai.costs")
public record AiCostProperties(BigDecimal monthlyBudget, List<ModelPrice> prices) {
    public AiCostProperties {
        prices = prices == null ? List.of() : List.copyOf(prices);
    }

    /** Ohne Preise und Budget (Tests). */
    public static AiCostProperties none() {
        return new AiCostProperties(null, List.of());
    }

    /** Preis eines Modells, wenn konfiguriert. */
    public Optional<ModelPrice> price(String model) {
        return prices.stream().filter(price -> price.model() != null && price.model().equals(model)).findFirst();
    }

    /**
     * Preis eines Modells.
     *
     * @param model Modellname wie in der Modellkonfiguration, z. B. {@code mistral-small-latest}
     * @param prompt Euro je Million Eingabe-Tokens
     * @param completion Euro je Million Ausgabe-Tokens
     */
    public record ModelPrice(String model, BigDecimal prompt, BigDecimal completion) {
        /** Kosten in Euro. */
        public double cost(long promptTokens, long completionTokens) {
            double in = prompt == null ? 0 : prompt.doubleValue() * promptTokens;
            double out = completion == null ? 0 : completion.doubleValue() * completionTokens;
            return (in + out) / 1_000_000d;
        }
    }
}
