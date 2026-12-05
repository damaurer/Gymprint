package app.gymprint.gym.service;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Gewichtsschritte der Geräte auf dem Server (#107, FR-17, FA-PROG-02): dieselbe Rundung wie {@code roundToStep} im
 * Client (#86, {@code core/gyms/weight-steps.ts}), beide gegen {@code docs/formate/gewichtsschritte-fixtures.json}.
 * Ein Gewicht über 0 wird nie zu 0; zwei Nachkommastellen, wie Gewichte am Gerät geführt werden.
 */
public final class WeightSteps {

    private WeightSteps() {}

    public static BigDecimal round(BigDecimal valueKg, BigDecimal stepKg) {
        if (valueKg == null || stepKg == null || stepKg.signum() <= 0) {
            return valueKg;
        }
        double value = valueKg.doubleValue();
        double step = stepKg.doubleValue();
        // Wie Math.round in JavaScript: halbe Schritte nach oben
        double rounded = Math.floor(value / step + 0.5) * step;
        double result = value > 0 && rounded <= 0 ? step : rounded;
        return BigDecimal.valueOf(result).setScale(2, RoundingMode.HALF_UP).stripTrailingZeros();
    }

    /**
     * Zielgewicht am Gerät: gerundet auf den Schritt und in den Bereich des Geräts gezogen (über dem Höchstgewicht der
     * größte erreichbare Schritt). {@code min}/{@code max} leer = ohne Grenze.
     */
    public static BigDecimal fit(BigDecimal valueKg, BigDecimal stepKg, BigDecimal minKg, BigDecimal maxKg) {
        BigDecimal rounded = round(valueKg, stepKg);
        if (rounded == null) {
            return null;
        }
        if (maxKg != null && rounded.compareTo(maxKg) > 0) {
            rounded = maxKg;
            if (stepKg != null && stepKg.signum() > 0) {
                BigDecimal steps = maxKg.divide(stepKg, 0, RoundingMode.FLOOR);
                rounded = stepKg.multiply(steps).stripTrailingZeros();
            }
        }
        if (minKg != null && rounded.compareTo(minKg) < 0) {
            rounded = minKg.stripTrailingZeros();
        }
        return rounded;
    }
}
