package app.gymprint.account.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Aktivierte Datenschutzhinweise lassen sich weder ändern noch erneut aktivieren (FA-ADM-03, #45). */
public class PrivacyNoticeLockedException extends GymprintException {

    public PrivacyNoticeLockedException() {
        super(HttpStatus.CONFLICT, ProblemTypes.type("privacy-notice-locked"), "error.privacy.noticeLocked");
    }
}
