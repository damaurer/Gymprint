package app.gymprint.web.rest.errors;

import java.net.URI;
import org.springframework.http.HttpStatus;

/**
 * Fachlicher Fehler mit HTTP-Status, Problemtyp und i18n-Schlüssel. Fachmodule leiten eigene Ausnahmen davon ab,
 * z. B. {@code new GymprintException(HttpStatus.CONFLICT, ProblemTypes.type("workout-already-active"),
 * "error.workout.alreadyActive")}. Die Meldung ist nur für Entwickler und enthält nie Inhalte (TNFA-05).
 */
public class GymprintException extends RuntimeException {

    private final HttpStatus status;
    private final URI type;
    private final String errorKey;

    public GymprintException(HttpStatus status, URI type, String errorKey) {
        super(errorKey);
        this.status = status;
        this.type = type;
        this.errorKey = errorKey;
    }

    public HttpStatus getStatus() {
        return status;
    }

    public URI getType() {
        return type;
    }

    public String getErrorKey() {
        return errorKey;
    }
}
