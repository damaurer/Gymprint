package app.gymprint.account.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Das Kontingent für Einladungen durch Mitglieder ist ausgeschöpft oder 0 (FA-AUTH-10). */
public class InvitationQuotaExceededException extends GymprintException {

    public InvitationQuotaExceededException() {
        super(HttpStatus.FORBIDDEN, ProblemTypes.type("invitation-quota-exceeded"), "error.invitation.quotaExceeded");
    }
}
