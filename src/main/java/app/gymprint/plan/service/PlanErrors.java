package app.gymprint.plan.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler der Pläne (#58); Schlüssel unter {@code error.plan.*} in {@code public/i18n}. */
public final class PlanErrors {

    public static final URI EXERCISE_UNAVAILABLE = ProblemTypes.type("plan-exercise-unavailable");

    private PlanErrors() {}

    /** Ungültiger Wert im Patch; ohne Angabe des Inhalts. */
    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    /** Die Übung gibt es für die Person nicht (fremde eigene Übung, unbekannte ID). */
    static GymprintException exerciseUnavailable() {
        return new GymprintException(HttpStatus.BAD_REQUEST, EXERCISE_UNAVAILABLE, "error.plan.exerciseUnavailable");
    }
}
