package app.gymprint.billing.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** Hochrechnung der Zahlungsgebühr (#255, ADR 0112): Formel, Rundung und Grenzfälle. */
class BillingFeesTest {

    private static final BigDecimal BILLING = new BigDecimal("0.7");

    @ParameterizedTest(name = "{0} ct + {2} ct bei {1} % → {3} ct")
    @CsvSource(
        {
            // Beispiele aus #255: SEPA (2,50 + 0,35) / 0,993 = 2,8701 → aufgerundet 2,88 (im Issue gerundet als 2,87)
            "250, 0.7, 35, 288",
            // Standardkarte (2,50 + 0,25) / 0,978 = 2,8119 → 2,82
            "250, 2.2, 25, 282",
            // Premiumkarte (2,50 + 0,25) / 0,965 = 2,8497 → 2,85
            "250, 3.5, 25, 285",
            // PayPal über Stripe inkl. PayPal-Gebühr (2,50 + 0,49) / 0,9611 = 3,1110 → 3,12
            "250, 3.89, 49, 312",
            // genau aufgehend: (98 + 0) / 0,98 = 100
            "98, 2.0, 0, 100",
            // nichts zu zahlen
            "0, 2.2, 25, 0",
            "-10, 2.2, 25, 0",
            // ein Cent
            "1, 2.2, 25, 27",
        }
    )
    void grossIsTheCostsPlusFixedFeeDividedByTheRemainingShareRoundedUp(long cost, String percent, long fixed, long gross) {
        assertThat(BillingFees.gross(cost, new BigDecimal(percent), fixed)).isEqualTo(gross);
    }

    @Test
    void afterTheFeesExactlyTheCostsRemainOrAtMostOneCentMore() {
        for (long cost = 1; cost <= 20_000; cost += 7) {
            for (String[] kind : new String[][] { { "1.5", "25" }, { "0", "35" }, { "3.19", "49" } }) {
                BigDecimal payment = new BigDecimal(kind[0]);
                long fixed = Long.parseLong(kind[1]);
                long gross = BillingFees.gross(cost, payment.add(BILLING), fixed);
                // Stripe rechnet jede Gebühr selbst kaufmännisch
                long fees = fixed + BillingFees.percentOf(gross, payment) + BillingFees.percentOf(gross, BILLING);
                assertThat(gross - fees).as("Kosten %d ct, Art %s", cost, kind[0]).isBetween(cost - 1, cost + 1);
            }
        }
    }

    @Test
    void theAdjustmentKeepsTheCostSharingNeutralOverTheMonths() {
        // Hinterlegt ist eine Standardkarte, belastet wird eine Premiumkarte: Der Ausgleich geht in den nächsten Monat
        BigDecimal assumed = new BigDecimal("1.5").add(BILLING);
        BigDecimal actual = new BigDecimal("2.8");
        long[] aiCosts = { 812, 1_405, 990, 2_250, 640, 1_999 };
        long carried = 0;
        long kept = 0;
        long total = 0;
        for (long ai : aiCosts) {
            long due = ai + carried;
            long gross = BillingFees.gross(due, assumed, 25);
            long charged = gross - due;
            long actualFee = 25 + BillingFees.percentOf(gross, actual) + BillingFees.percentOf(gross, BILLING);
            kept += gross - actualFee;
            total += ai;
            carried = actualFee - charged;
        }
        // Was nach allen Gebühren beim Betreiber bleibt, sind die KI-Kosten bis auf den offenen Ausgleich des letzten Monats
        assertThat(kept + carried).isEqualTo(total);
    }

    @Test
    void convertsUsdMicrosToEuroMicrosWithTheReferenceRate() {
        // 2,00 USD bei 1,0500 USD je Euro = 1,904762 EUR
        assertThat(BillingFees.toEurMicros(2_000_000, new BigDecimal("1.0500"))).isEqualTo(1_904_762);
        assertThat(BillingFees.cents(new BigDecimal("0.35"))).isEqualTo(35);
        assertThat(BillingFees.percentOf(288, BILLING)).isEqualTo(2);
    }
}
