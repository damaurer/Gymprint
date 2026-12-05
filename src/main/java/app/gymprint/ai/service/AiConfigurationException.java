package app.gymprint.ai.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Eine Modellkonfiguration lässt sich so nicht verwenden oder speichern (#96), 400 bzw. 409 mit Schlüssel. */
public class AiConfigurationException extends GymprintException {

    public static final URI TYPE = ProblemTypes.type("ai-configuration");

    public AiConfigurationException(HttpStatus status, String errorKey) {
        super(status, TYPE, errorKey);
    }
}
