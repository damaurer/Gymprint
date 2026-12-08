package app.gymprint.security;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.web.authentication.AuthenticationFailureHandler;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;
import org.springframework.security.web.authentication.SavedRequestAwareAuthenticationSuccessHandler;
import org.springframework.security.web.authentication.SimpleUrlAuthenticationFailureHandler;

/**
 * Anmeldungen über Keycloak zählen (#124, docs/03 B6 „Keycloak“: Login-Fehlerrate): {@code gymprint.auth.logins} mit
 * {@code outcome} ({@code success}, {@code failure}) und bei Fehlern {@code error} (OAuth-Fehlercode wie
 * {@code invalid_token_response}, sonst {@code other}). Nie Person, Login-Name oder Adresse. Die Handler verhalten sich
 * wie die Vorgaben von Spring Security (gespeichertes Ziel, sonst {@code /}). Fehler leiten auf die Startseite
 * {@link #FAILURE_URL} (die Vorgabe {@code /login?error} gibt es in Gymprint nicht) und stehen mit Fehlercode als WARN im
 * Log, damit eine fehlgeschlagene Anmeldung (etwa falsches Client-Geheimnis) nicht unsichtbar bleibt.
 */
public final class LoginMetrics {

    public static final String METER = "gymprint.auth.logins";

    /** Ziel nach einer fehlgeschlagenen Anmeldung: die Startseite zeigt einen Hinweis und bietet die Anmeldung erneut an. */
    public static final String FAILURE_URL = "/welcome?login=failed";

    private static final Logger LOG = LoggerFactory.getLogger(LoginMetrics.class);

    private final ObjectProvider<MeterRegistry> meters;

    public LoginMetrics(ObjectProvider<MeterRegistry> meters) {
        this.meters = meters;
    }

    public AuthenticationSuccessHandler successHandler() {
        AuthenticationSuccessHandler delegate = new SavedRequestAwareAuthenticationSuccessHandler();
        return (request, response, authentication) -> {
            count("success", "none");
            delegate.onAuthenticationSuccess(request, response, authentication);
        };
    }

    public AuthenticationFailureHandler failureHandler() {
        AuthenticationFailureHandler delegate = new SimpleUrlAuthenticationFailureHandler(FAILURE_URL);
        return (request, response, exception) -> {
            String error = exception instanceof OAuth2AuthenticationException oauth ? errorCode(oauth.getError().getErrorCode()) : "other";
            // Nur der Fehlercode (begrenzt wie das Tag), nie Beschreibung, Person oder Login-Name
            LOG.warn("Anmeldung fehlgeschlagen: {}", error);
            count("failure", error);
            delegate.onAuthenticationFailure(request, response, exception);
        };
    }

    /** Nur bekannte Fehlercodes als Tag, alles andere {@code other} (begrenzte Kardinalität). */
    static String errorCode(String code) {
        return code != null && code.matches("[a-z_]{1,40}") ? code : "other";
    }

    private void count(String outcome, String error) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder(METER).description("Anmeldungen über Keycloak").tag("outcome", outcome).tag("error", error).register(registry).increment();
        }
    }
}
