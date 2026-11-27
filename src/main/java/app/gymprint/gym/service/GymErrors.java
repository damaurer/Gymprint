package app.gymprint.gym.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler der Gyms (#80) und der Geokodierung (#81); Schlüssel unter {@code error.gym.*} und {@code error.geo.*}. */
public final class GymErrors {

    public static final URI BANNED = ProblemTypes.type("gym-contribution-banned");
    public static final URI DAILY_LIMIT = ProblemTypes.type("gym-daily-limit");
    public static final URI DUPLICATE = ProblemTypes.type("gym-duplicate");
    public static final URI PROVIDER_UNAVAILABLE = ProblemTypes.type("gym-provider-unavailable");
    public static final URI GEO_UNAVAILABLE = ProblemTypes.type("geo-unavailable");

    private GymErrors() {}

    /** Die Person ist von der Gym-Pflege ausgeschlossen (403). */
    static GymprintException banned() {
        return new GymprintException(HttpStatus.FORBIDDEN, BANNED, "error.gym.banned");
    }

    /** Tageslimit erreicht (429); {@code Retry-After} bis zum nächsten Tag (UTC). */
    static GymprintException dailyLimit(long retryAfterSeconds) {
        return new GymprintException(HttpStatus.TOO_MANY_REQUESTS, DAILY_LIMIT, "error.gym.dailyLimit") {
            @Override
            public Long getRetryAfterSeconds() {
                return retryAfterSeconds;
            }

            @Override
            public Map<String, Object> getProperties() {
                return Map.of("reason", "dailyLimit");
            }
        };
    }

    /** Mögliche Dubletten ohne Bestätigung „trotzdem anlegen“ (409), mit den Kandidaten. */
    static GymprintException duplicate(List<GymDtos.DuplicateCandidateDto> candidates) {
        return new GymprintException(HttpStatus.CONFLICT, DUPLICATE, "error.gym.duplicate") {
            @Override
            public Map<String, Object> getProperties() {
                return Map.of("candidates", candidates);
            }
        };
    }

    /** Anbieter unbekannt oder nicht mehr aktiv. */
    static GymprintException providerUnavailable() {
        return new GymprintException(HttpStatus.BAD_REQUEST, PROVIDER_UNAVAILABLE, "error.gym.providerUnavailable");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }
}
