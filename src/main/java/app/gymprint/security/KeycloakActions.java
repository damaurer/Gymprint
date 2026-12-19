package app.gymprint.security;

import jakarta.servlet.http.HttpServletRequest;
import java.util.Set;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.DefaultOAuth2AuthorizationRequestResolver;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestRedirectFilter;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizationRequestResolver;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationRequest;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;
import org.springframework.web.util.UriComponentsBuilder;

/**
 * Von der App angestoßene Aktionen in Keycloak (Application Initiated Actions, ADR 0120): Die App leitet über
 * {@code /oauth2/authorization/keycloak?kc_action=…} zur Anmeldung, Keycloak führt die Aktion aus und kehrt mit
 * {@code kc_action} und {@code kc_action_status} zum Rückruf zurück. Erlaubt ist nur, was in {@link #ALLOWED} steht;
 * alles andere geht als gewöhnliche Anmeldung durch.
 *
 * <p>Einzige Aktion ist bisher „Passkey einrichten“ ({@link #REGISTER_PASSKEY}): Anmelden mit Fingerabdruck, Face ID
 * oder der Displaysperre des Geräts. Nach der Rückkehr geht es zu den Einstellungen mit {@code ?passkey=<status>}.
 */
public final class KeycloakActions {

    /** Parameter der App und von Keycloak beim Rückruf. */
    public static final String PARAMETER = "kc_action";

    /** Ergebnis beim Rückruf: {@code success}, {@code cancelled} oder {@code error}. */
    public static final String STATUS_PARAMETER = "kc_action_status";

    /** Required Action von Keycloak für Passkeys (WebAuthn ohne Passwort). */
    public static final String REGISTER_PASSKEY = "webauthn-register-passwordless";

    static final Set<String> ALLOWED = Set.of(REGISTER_PASSKEY);

    static final Set<String> STATUSES = Set.of("success", "cancelled", "error");

    /** Ziel nach „Passkey einrichten“; die Einstellungen zeigen das Ergebnis. */
    public static final String PASSKEY_RETURN = "/settings?passkey=";

    private KeycloakActions() {}

    /** Wie die Vorgabe von Spring Security, nur mit erlaubtem {@code kc_action} in der Anfrage an Keycloak. */
    public static OAuth2AuthorizationRequestResolver requestResolver(ClientRegistrationRepository clientRegistrations) {
        var delegate = new DefaultOAuth2AuthorizationRequestResolver(
            clientRegistrations,
            OAuth2AuthorizationRequestRedirectFilter.DEFAULT_AUTHORIZATION_REQUEST_BASE_URI
        );
        return new OAuth2AuthorizationRequestResolver() {
            @Override
            public OAuth2AuthorizationRequest resolve(HttpServletRequest request) {
                return withAction(request, delegate.resolve(request));
            }

            @Override
            public OAuth2AuthorizationRequest resolve(HttpServletRequest request, String clientRegistrationId) {
                return withAction(request, delegate.resolve(request, clientRegistrationId));
            }
        };
    }

    static OAuth2AuthorizationRequest withAction(HttpServletRequest request, OAuth2AuthorizationRequest authorization) {
        String action = request.getParameter(PARAMETER);
        if (authorization == null || action == null || !ALLOWED.contains(action)) {
            return authorization;
        }
        // Die Adresse ist schon fertig gebaut; Aktion anhängen (nur Werte aus ALLOWED, kein Escaping nötig)
        String uri = UriComponentsBuilder.fromUriString(authorization.getAuthorizationRequestUri())
            .queryParam(PARAMETER, action)
            .build(true)
            .toUriString();
        return OAuth2AuthorizationRequest.from(authorization)
            .additionalParameters(parameters -> parameters.put(PARAMETER, action))
            .authorizationRequestUri(uri)
            .build();
    }

    /**
     * Nach einer Aktion zurück zu den Einstellungen mit dem Ergebnis, sonst wie {@code delegate}. Keycloak meldet die
     * Aktion beim Rückruf selbst; fehlt sie dort, war es die einzige erlaubte.
     */
    public static AuthenticationSuccessHandler successHandler(AuthenticationSuccessHandler delegate) {
        return (request, response, authentication) -> {
            String status = request.getParameter(STATUS_PARAMETER);
            String action = request.getParameter(PARAMETER);
            if (status != null && (action == null || REGISTER_PASSKEY.equals(action))) {
                response.sendRedirect(request.getContextPath() + PASSKEY_RETURN + (STATUSES.contains(status) ? status : "error"));
                return;
            }
            delegate.onAuthenticationSuccess(request, response, authentication);
        };
    }
}
