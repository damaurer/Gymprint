package app.gymprint.ai.service;

import java.io.IOException;
import java.net.URI;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.ResponseErrorHandler;

/**
 * Fehler eines Anbieters (#96): 429 und 5xx gelten als vorübergehend und werden wiederholt, andere 4xx nicht. Die
 * Meldung enthält nur den Status, nie den Antworttext des Anbieters (der Teile der Anfrage wiedergeben könnte, TNFA-05).
 */
final class AiHttpErrors implements ResponseErrorHandler {

    static final AiHttpErrors INSTANCE = new AiHttpErrors();

    private AiHttpErrors() {}

    @Override
    public boolean hasError(ClientHttpResponse response) throws IOException {
        return response.getStatusCode().isError();
    }

    @Override
    public void handleError(URI url, HttpMethod method, ClientHttpResponse response) throws IOException {
        HttpStatusCode status = response.getStatusCode();
        String message = "AI provider responded " + status.value();
        if (status.value() == 429 || status.is5xxServerError()) {
            throw new TransientAiException(message);
        }
        throw new ProviderRejected(message, status.value());
    }

    /** Status einer Ablehnung ({@link ProviderRejected}) in der Ursachenkette, sonst 0. */
    static int rejectedStatus(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause() == cause ? null : cause.getCause()) {
            if (cause instanceof ProviderRejected rejected) {
                return rejected.status();
            }
        }
        return 0;
    }

    /** 4xx außer 429, z. B. 401 bei falschem Schlüssel; mit Status für den Verbindungstest. */
    static final class ProviderRejected extends NonTransientAiException {

        private final int status;

        ProviderRejected(String message, int status) {
            super(message);
            this.status = status;
        }

        int status() {
            return status;
        }
    }
}
