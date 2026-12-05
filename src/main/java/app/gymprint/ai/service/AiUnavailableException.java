package app.gymprint.ai.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import java.util.Map;
import org.springframework.http.HttpStatus;

/**
 * Der KI-Trainer steht für diese Anfrage nicht zur Verfügung (#96); es ist nichts an einen Anbieter gegangen. 503 mit
 * {@code error.ai.unavailable} und dem Grund ({@code reason}) für den Client.
 */
public class AiUnavailableException extends GymprintException {

    public static final URI TYPE = ProblemTypes.type("ai-unavailable");

    private final Reason reason;

    public AiUnavailableException(Reason reason) {
        super(HttpStatus.SERVICE_UNAVAILABLE, TYPE, "error.ai.unavailable");
        this.reason = reason;
    }

    public Reason reason() {
        return reason;
    }

    @Override
    public Map<String, Object> getProperties() {
        return Map.of("reason", reason.wire());
    }

    /** Warum nicht. */
    public enum Reason implements app.gymprint.exercise.domain.WireValue {
        /** „KI-Trainer verwenden“ ist für die Person aus (#51). */
        USER_DISABLED,
        /** „Trainer für alle aus“ in der Administration. */
        GLOBALLY_DISABLED,
        /** Für den Zweck ist keine Konfiguration aktiv. */
        NOT_CONFIGURED,
        /** Der Anbieter der aktiven Konfiguration ist gesperrt ({@code gymprint.ai.allowed-providers}). */
        PROVIDER_BLOCKED,
        /** Ausfallschutz offen oder Anbieter nicht erreichbar. */
        PROVIDER_FAILING,
        /**
         * Die Anfrage wäre nicht anonymisiert hinausgegangen (#97): ohne Anonymisierung in der Kette, ohne Lauf, mit
         * Ton oder Bildern oder mit Text aus dem Kontrahenten-Modus.
         */
        NOT_ANONYMIZED,
        /**
         * Für die Person werden die Kosten weitergegeben, aber es ist kein Zahlungsmittel bei Stripe hinterlegt (#255);
         * die Einstellungen bieten „Zahlungsmittel hinterlegen“ an.
         */
        PAYMENT_REQUIRED,
        /** Eine Rechnung ist nach dem letzten Einzugsversuch offen (#255); frei, sobald sie bezahlt ist. */
        PAYMENT_OVERDUE,
    }
}
