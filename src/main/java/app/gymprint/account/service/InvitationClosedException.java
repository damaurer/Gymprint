package app.gymprint.account.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Angenommene oder widerrufene Einladungen lassen sich weder erneut senden noch widerrufen (#46). */
public class InvitationClosedException extends GymprintException {

    public InvitationClosedException() {
        super(HttpStatus.CONFLICT, ProblemTypes.type("invitation-closed"), "error.invitation.closed");
    }
}
