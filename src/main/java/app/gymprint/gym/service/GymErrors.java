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
    public static final URI CHANGE_NOT_REVERTIBLE = ProblemTypes.type("gym-change-not-revertible");
    public static final URI CHANGE_REVERTED = ProblemTypes.type("gym-change-reverted");
    public static final URI CHANGE_CONFLICT = ProblemTypes.type("gym-change-conflict");
    public static final URI READ_ONLY = ProblemTypes.type("gym-read-only");
    public static final URI SHARE_UNAVAILABLE = ProblemTypes.type("gym-share-unavailable");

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

    /** Diese Art lässt sich nicht rückgängig machen (Anlegen eines Gyms, Statusmeldungen, Gerätedatensätze; 409). */
    static GymprintException changeNotRevertible() {
        return new GymprintException(HttpStatus.CONFLICT, CHANGE_NOT_REVERTIBLE, "error.gym.changeNotRevertible");
    }

    /** Die Änderung ist schon rückgängig gemacht (409). */
    static GymprintException changeReverted() {
        return new GymprintException(HttpStatus.CONFLICT, CHANGE_REVERTED, "error.gym.changeReverted");
    }

    /**
     * Der Wert hat sich seit der Änderung erneut geändert (409, #88): {@code change} ist der Eintrag, {@code later} die
     * Änderungen dazwischen (ohne Person). „Trotzdem rückgängig“ sendet {@code force: true}.
     */
    public static GymprintException changeConflict(GymChangeService.GymChangeDto change, List<GymChangeService.GymChangeDto> later) {
        return new GymprintException(HttpStatus.CONFLICT, CHANGE_CONFLICT, "error.gym.changeConflict") {
            @Override
            public Map<String, Object> getProperties() {
                return Map.of("change", change, "later", later);
            }
        };
    }

    /** Mitnutzung mit „Nur ansehen“: Pflegen ist nicht erlaubt, nur „Defekt“ melden (403, #89). */
    static GymprintException readOnly() {
        return new GymprintException(HttpStatus.FORBIDDEN, READ_ONLY, "error.gym.readOnly");
    }

    /**
     * Unbekannter, abgelaufener oder widerrufener Link auf ein Homegym, oder das Homegym gibt es nicht mehr (404, #89):
     * dieselbe neutrale Antwort, damit niemand erfährt, ob es einen Link je gab oder wem er gehört.
     */
    static GymprintException shareUnavailable() {
        return new GymprintException(HttpStatus.NOT_FOUND, SHARE_UNAVAILABLE, "error.gym.shareUnavailable");
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }
}
