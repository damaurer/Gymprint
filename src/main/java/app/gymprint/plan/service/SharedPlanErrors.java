package app.gymprint.plan.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fehler beim Öffnen geteilter Pläne (#62); Schlüssel unter {@code error.share.*} in {@code public/i18n}. */
public final class SharedPlanErrors {

    public static final URI UNAVAILABLE = ProblemTypes.type("shared-plan-unavailable");

    private SharedPlanErrors() {}

    /**
     * Unbekanntes, abgelaufenes oder widerrufenes Token: dieselbe neutrale Antwort, damit niemand erfährt, ob es einen
     * Link je gab oder wem er gehört.
     */
    static GymprintException unavailable() {
        return new GymprintException(HttpStatus.NOT_FOUND, UNAVAILABLE, "error.share.unavailable");
    }
}
