package app.gymprint.billing.service;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Hochrechnung der Zahlungsgebühr (#255, ADR 0112). Stripe berechnet die Gebühr vom eingezogenen Betrag, also auch von
 * sich selbst; damit nach Abzug genau die KI-Kosten bleiben, gilt
 * {@code Brutto = (Kosten + fester Betrag) / (1 − Prozentsatz)}, aufgerundet auf den Cent. Der Prozentsatz enthält
 * Zahlungsgebühr und Billing-Gebühr. Alle Beträge in Cent.
 */
public final class BillingFees {

    private static final BigDecimal HUNDRED = BigDecimal.valueOf(100);

    private BillingFees() {}

    /**
     * Eingezogener Betrag für {@code costCents} KI-Kosten.
     *
     * @param percent Zahlungsgebühr plus Billing-Gebühr in Prozent (z. B. 2,2 für 1,5 % + 0,7 %)
     * @param fixedCents fester Teil der Zahlungsgebühr in Cent
     * @return Bruttobetrag in Cent; 0 bei Kosten bis 0
     */
    public static long gross(long costCents, BigDecimal percent, long fixedCents) {
        if (costCents <= 0) {
            return 0;
        }
        BigDecimal share = BigDecimal.ONE.subtract(percent.divide(HUNDRED, 10, RoundingMode.HALF_UP));
        if (share.signum() <= 0) {
            throw new IllegalArgumentException("fee percent must be below 100");
        }
        return BigDecimal.valueOf(costCents + fixedCents).divide(share, 0, RoundingMode.CEILING).longValueExact();
    }

    /** Gebühr als eigene Position: Brutto minus Kosten. */
    public static long fee(long costCents, BigDecimal percent, long fixedCents) {
        long gross = gross(costCents, percent, fixedCents);
        return gross == 0 ? 0 : gross - costCents;
    }

    /** Billing-Gebühr auf einen Betrag in Cent, kaufmännisch gerundet. */
    public static long percentOf(long cents, BigDecimal percent) {
        return BigDecimal.valueOf(cents).multiply(percent).divide(HUNDRED, 0, RoundingMode.HALF_UP).longValueExact();
    }

    /** Euro als Cent. */
    public static long cents(BigDecimal euros) {
        return euros.movePointRight(2).setScale(0, RoundingMode.HALF_UP).longValueExact();
    }

    /**
     * Kosten in der Währung des Anbieters (Millionstel) in Millionstel Euro; {@code rate} = Einheiten der Währung je
     * Euro (Referenzkurs der EZB), kaufmännisch gerundet.
     */
    public static long toEurMicros(long micros, BigDecimal rate) {
        return BigDecimal.valueOf(micros).divide(rate, 0, RoundingMode.HALF_UP).longValueExact();
    }
}
