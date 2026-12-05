package app.gymprint.account.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Es gibt schon einen Entwurf; erst aktivieren, dann die nächste Fassung anlegen (#45). */
public class PrivacyDraftExistsException extends GymprintException {

    public PrivacyDraftExistsException() {
        super(HttpStatus.CONFLICT, ProblemTypes.type("privacy-draft-exists"), "error.privacy.draftExists");
    }
}
