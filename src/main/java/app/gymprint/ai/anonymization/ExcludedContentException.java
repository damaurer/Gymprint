package app.gymprint.ai.anonymization;

import app.gymprint.ai.service.AiUnavailableException;

/**
 * Eine Anfrage enthielte Text aus dem Kontrahenten-Modus (FA-RIVAL-23): Sie geht nicht hinaus, der Aufrufer erhält
 * 503 {@code ai-unavailable} mit Grund {@code not_anonymized}. Welcher Text es war, steht nirgends.
 */
public class ExcludedContentException extends AiUnavailableException {

    ExcludedContentException() {
        super(Reason.NOT_ANONYMIZED);
    }
}
