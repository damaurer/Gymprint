package app.gymprint.settings.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler der Übungseinstellungen (#71). */
final class SettingErrors {

    static final URI EXERCISE_UNAVAILABLE = ProblemTypes.type("settings-exercise-unavailable");

    private SettingErrors() {}

    /** Die Übung ist für die Person nicht verwendbar (fremd, unbekannt oder zusammengeführt). */
    static GymprintException exerciseUnavailable() {
        return new GymprintException(HttpStatus.BAD_REQUEST, EXERCISE_UNAVAILABLE, "error.settings.exerciseUnavailable");
    }
}
