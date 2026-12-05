package app.gymprint.ai.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Instant;
import java.util.Map;
import org.springframework.http.HttpStatus;

/**
 * Tageskontingent aufgebraucht (#98, FA-AI-16): 429 mit {@code Retry-After} und dem Zeitpunkt der Freigabe
 * ({@code resetAt}, Mitternacht in der Zeitzone der Person).
 */
public class CoachQuotaExceededException extends GymprintException {

    private final Instant resetAt;
    private final long retryAfterSeconds;

    public CoachQuotaExceededException(Instant resetAt, long retryAfterSeconds) {
        super(HttpStatus.TOO_MANY_REQUESTS, ProblemTypes.type("ai-quota-exceeded"), "error.ai.quotaExceeded");
        this.resetAt = resetAt;
        this.retryAfterSeconds = Math.max(1, retryAfterSeconds);
    }

    @Override
    public Map<String, Object> getProperties() {
        return Map.of("resetAt", resetAt.toString());
    }

    @Override
    public Long getRetryAfterSeconds() {
        return retryAfterSeconds;
    }
}
