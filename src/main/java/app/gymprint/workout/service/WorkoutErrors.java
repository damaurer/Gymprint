package app.gymprint.workout.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler des Trainings (#64); Schlüssel unter {@code error.workout.*} in {@code public/i18n}. */
public final class WorkoutErrors {

    public static final URI ALREADY_ACTIVE = ProblemTypes.type("workout-already-active");
    public static final URI EXERCISE_UNAVAILABLE = ProblemTypes.type("workout-exercise-unavailable");

    private WorkoutErrors() {}

    /** Ungültiger Wert; ohne Angabe des Inhalts. */
    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    /** FR-01: Es läuft schon ein anderes Training; der Client fragt, ob es fortgesetzt oder verworfen wird. */
    static GymprintException alreadyActive() {
        return new GymprintException(HttpStatus.CONFLICT, ALREADY_ACTIVE, "error.workout.alreadyActive");
    }

    /** Die Übung gibt es für die Person nicht (fremde eigene Übung, unbekannte ID). */
    static GymprintException exerciseUnavailable() {
        return new GymprintException(HttpStatus.BAD_REQUEST, EXERCISE_UNAVAILABLE, "error.workout.exerciseUnavailable");
    }
}
