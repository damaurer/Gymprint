package app.gymprint.ai.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.util.StringUtils;

/**
 * Preise der Modellaufrufe (#124, #254, ADR 0110): je Modell und Gültig-ab-Datum die Preise je Million Tokens für
 * Eingabe, Cache-Schreiben, Cache-Treffer und Ausgabe in einer Währung (Standard USD, wie der Anbieter abrechnet), dazu
 * das Monatsbudget für den Alarm. Kosten werden beim Erfassen mit dem dann gültigen Preis berechnet und gespeichert;
 * eine spätere Preisänderung ändert vergangene Werte nicht. Ein Modell ohne Preis zählt nur Tokens
 * ({@code gymprint.ai.tokens.unpriced}), seine Kosten gelten als unbekannt.
 *
 * @param currency Währung aller Preise und des Budgets (ISO 4217), Standard USD
 * @param monthlyBudget Monatsbudget über alle Zwecke; leer = kein Budgetalarm
 * @param prices Preise je Modellname (wie in der Modellkonfiguration), ein Modell auch mehrfach mit {@code valid-from}
 */
@ConfigurationProperties(prefix = "gymprint.ai.costs")
public record AiCostProperties(String currency, BigDecimal monthlyBudget, List<ModelPrice> prices) {
    public static final String DEFAULT_CURRENCY = "USD";

    public AiCostProperties {
        currency = StringUtils.hasText(currency) ? currency.strip().toUpperCase(java.util.Locale.ROOT) : DEFAULT_CURRENCY;
        prices = prices == null ? List.of() : List.copyOf(prices);
    }

    /** Ohne Preise und Budget (Tests). */
    public static AiCostProperties none() {
        return new AiCostProperties(DEFAULT_CURRENCY, null, List.of());
    }

    /** Am Tag gültiger Preis eines Modells: der mit dem spätesten {@code validFrom} bis zu diesem Tag. */
    public Optional<ModelPrice> price(String model, LocalDate day) {
        return prices
            .stream()
            .filter(price -> price.model() != null && price.model().equals(model))
            .filter(price -> price.validFrom() == null || !price.validFrom().isAfter(day))
            .max(Comparator.comparing(price -> price.validFrom() == null ? LocalDate.MIN : price.validFrom()));
    }

    /**
     * Preis eines Modells ab einem Tag, je Million Tokens in {@link #currency()}.
     *
     * @param model Modellname wie in der Modellkonfiguration, z. B. {@code claude-opus-5-5}
     * @param validFrom gilt ab diesem Tag (UTC); leer = immer
     * @param input Eingabe ohne Cache
     * @param cacheWrite Schreiben in den Cache; leer = wie {@code input}
     * @param cacheRead Treffer im Cache; leer = wie {@code input}
     * @param output Ausgabe (bei Claude mit den Denk-Tokens)
     */
    public record ModelPrice(String model, LocalDate validFrom, BigDecimal input, BigDecimal cacheWrite, BigDecimal cacheRead, BigDecimal output) {
        /**
         * Kosten in Millionstel der Währung (Mikro-USD), kaufmännisch gerundet. Ein Preis je Million Tokens mal Tokens
         * ergibt genau Millionstel.
         */
        public long costMicros(AiTokens tokens) {
            BigDecimal in = orZero(input);
            BigDecimal sum = in
                .multiply(BigDecimal.valueOf(tokens.input()))
                .add((cacheWrite == null ? in : cacheWrite).multiply(BigDecimal.valueOf(tokens.cacheWrite())))
                .add((cacheRead == null ? in : cacheRead).multiply(BigDecimal.valueOf(tokens.cacheRead())))
                .add(orZero(output).multiply(BigDecimal.valueOf(tokens.output())));
            return sum.setScale(0, RoundingMode.HALF_UP).longValueExact();
        }

        private static BigDecimal orZero(BigDecimal value) {
            return value == null ? BigDecimal.ZERO : value;
        }
    }
}
