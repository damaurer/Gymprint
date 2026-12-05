package app.gymprint.account.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/**
 * Die bestätigte Fassung ist nicht die aktuelle, z. B. weil während des Lesens eine neue aktiviert wurde. Der Client
 * lädt die Hinweise neu und fragt erneut (#45).
 */
public class ConsentOutdatedException extends GymprintException {

    public ConsentOutdatedException() {
        super(HttpStatus.CONFLICT, ProblemTypes.type("consent-outdated"), "error.privacy.consentOutdated");
    }
}
