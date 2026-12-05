package app.gymprint.billing.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Stripe ist nicht eingerichtet oder nicht erreichbar (#255): 503 {@code error.billing.unavailable}, ohne Ursache. */
public class BillingUnavailableException extends GymprintException {

    public static final URI TYPE = ProblemTypes.type("billing-unavailable");

    public BillingUnavailableException() {
        super(HttpStatus.SERVICE_UNAVAILABLE, TYPE, "error.billing.unavailable");
    }
}
