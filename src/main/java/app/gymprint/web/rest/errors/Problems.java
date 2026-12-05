package app.gymprint.web.rest.errors;

import app.gymprint.web.filter.CorrelationIdFilter;
import java.net.URI;
import org.slf4j.MDC;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;

/** Baut Problem Details im einheitlichen Format: Typ, Status, Titel, i18n-Schlüssel, Korrelations-ID. */
public final class Problems {

    private Problems() {}

    public static ProblemDetail of(HttpStatusCode status, URI type, String errorKey) {
        ProblemDetail problem = ProblemDetail.forStatus(status);
        problem.setType(type);
        problem.setProperty(ProblemTypes.ERROR_KEY, errorKey);
        String correlationId = MDC.get(CorrelationIdFilter.MDC_KEY);
        if (correlationId != null) {
            problem.setProperty(ProblemTypes.CORRELATION_ID, correlationId);
        }
        return problem;
    }
}
