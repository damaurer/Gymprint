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
    public static final URI REJECTED = ProblemTypes.type("exercise-rejected");
    public static final URI NOT_REVIEWABLE = ProblemTypes.type("exercise-not-reviewable");
    public static final URI MERGE_TARGET = ProblemTypes.type("exercise-merge-target");
    public static final URI IMPORT_INVALID = ProblemTypes.type("exercise-import-invalid");
    public static final URI IMPORT_OUTDATED = ProblemTypes.type("exercise-import-outdated");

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

    /** Die Administration hat den Vorschlag abgelehnt; erneut vorschlagen geht nicht (#57). */
    static GymprintException rejected() {
        return new GymprintException(HttpStatus.CONFLICT, REJECTED, "error.exercise.rejected");
    }

    /** Die Aktion passt nicht zum Zustand der Übung, z. B. Freigeben einer zusammengeführten (#57). */
    static GymprintException notReviewable() {
        return new GymprintException(HttpStatus.CONFLICT, NOT_REVIEWABLE, "error.exercise.notReviewable");
    }

    /** Ziel einer Zusammenführung ist dieselbe, keine Übung für alle oder selbst nicht mehr auswählbar (#57). */
    static GymprintException mergeTarget() {
        return new GymprintException(HttpStatus.CONFLICT, MERGE_TARGET, "error.exercise.mergeTarget");
    }

    /** Die hochgeladene Übungsdatei entspricht nicht dem Schema; nur der Grund ohne Inhalte (#57). */
    static GymprintException importInvalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, IMPORT_INVALID, "error.exercise.importInvalid");
    }

    /** Seit der Vorschau hat sich die Bibliothek geändert; die Zahlen stimmen nicht mehr (#57). */
    static GymprintException importOutdated() {
        return new GymprintException(HttpStatus.CONFLICT, IMPORT_OUTDATED, "error.exercise.importOutdated");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }
}
