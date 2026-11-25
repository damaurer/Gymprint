package app.gymprint.account.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Für die E-Mail gibt es schon eine offene Einladung; erneut senden statt neu einladen (#46). */
public class InvitationPendingException extends GymprintException {

    public InvitationPendingException() {
        super(HttpStatus.CONFLICT, ProblemTypes.type("invitation-pending"), "error.invitation.pending");
    }
}
