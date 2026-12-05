package app.gymprint.exercise.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler eigener Übungen (#56); Schlüssel unter {@code error.exercise.*} in {@code public/i18n}. */
public final class ExerciseErrors {

    public static final URI IN_USE = ProblemTypes.type("exercise-in-use");
    public static final URI PROPOSED = ProblemTypes.type("exercise-proposed");
    public static final URI SIMILAR_EXISTS = ProblemTypes.type("exercise-similar-exists");

    private ExerciseErrors() {}

    /** Löschschutz (FA-EXER-06): Die Übung steckt noch in einem Plan oder einem anderen Objekt der Person. */
    static GymprintException inUse() {
        return new GymprintException(HttpStatus.CONFLICT, IN_USE, "error.exercise.inUse");
    }

    /** Eine vorgeschlagene Übung gehört allen und ist für die Person nicht mehr änderbar (FA-EXER-07). */
    static GymprintException proposed() {
        return new GymprintException(HttpStatus.CONFLICT, PROPOSED, "error.exercise.proposed");
    }

    /** Beim Vorschlagen gibt es ähnliche Übungen für alle; der Client zeigt sie mit {@code GET …/similar}. */
    static GymprintException similarExists() {
        return new GymprintException(HttpStatus.CONFLICT, SIMILAR_EXISTS, "error.exercise.similarExists");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }
}
