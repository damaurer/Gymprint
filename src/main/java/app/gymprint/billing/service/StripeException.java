package app.gymprint.billing.service;

/**
 * Stripe hat eine Anfrage abgelehnt oder war nicht erreichbar (#255). Enthält nur Status und Pfad, nie Antwortinhalt,
 * Schlüssel oder Beträge (TNFA-05).
 */
public class StripeException extends RuntimeException {

    private final int status;

    public StripeException(int status, String message, Throwable cause) {
        super(message, cause);
        this.status = status;
    }

    /** HTTP-Status; 0 = keine Antwort. */
    public int status() {
        return status;
    }
}
