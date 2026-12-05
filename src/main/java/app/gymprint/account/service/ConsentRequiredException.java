package app.gymprint.account.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/**
 * Fachendpunkte ohne Einwilligung in die aktuelle Fassung (FA-AUTH-06, #45). Der Client erkennt den Problemtyp und
 * leitet auf die Datenschutzhinweise um.
 */
public class ConsentRequiredException extends GymprintException {

    public ConsentRequiredException() {
        super(HttpStatus.FORBIDDEN, ProblemTypes.CONSENT_REQUIRED, "error.privacy.consentRequired");
    }
}
