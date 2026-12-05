package app.gymprint.web.rest.errors;

import org.springframework.http.HttpStatus;

/** Unbekannte oder fremde ID; beide Fälle sehen für den Client gleich aus (docs/02 §3.2). */
public class NotFoundException extends GymprintException {

    public NotFoundException() {
        super(HttpStatus.NOT_FOUND, ProblemTypes.NOT_FOUND, "error.notFound");
    }
}
