package app.gymprint.workout.web.rest;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import org.springframework.http.HttpStatus;

/** Unbekannte Zeitzonen-Kennung im Dashboard-Aufruf (keine IANA-Zone). */
class InvalidTimeZoneException extends GymprintException {

    InvalidTimeZoneException() {
        super(HttpStatus.BAD_REQUEST, ProblemTypes.type("invalid-time-zone"), "error.account.invalidTimeZone");
    }
}
