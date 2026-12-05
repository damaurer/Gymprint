package app.gymprint.billing.domain;

import app.gymprint.exercise.domain.WireValue;
import java.util.Locale;

/** Art des Zahlungsmittels, nur für die Gebühr (#255): keine Zahlungsmitteldaten. */
public enum PaymentKind implements WireValue {
    CARD,
    SEPA_DEBIT,
    PAYPAL,
    /** Andere oder unbekannte Art: Gebühr wie Karte; der Ausgleich korrigiert die Abweichung. */
    OTHER;

    /** Art aus dem {@code type} eines Stripe-PaymentMethod. */
    public static PaymentKind ofStripe(String type) {
        if (type == null) {
            return OTHER;
        }
        return switch (type.toLowerCase(Locale.ROOT)) {
            case "card" -> CARD;
            case "sepa_debit" -> SEPA_DEBIT;
            case "paypal" -> PAYPAL;
            default -> OTHER;
        };
    }
}
