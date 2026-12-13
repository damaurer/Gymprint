package app.gymprint.account.keycloak;

import app.gymprint.account.keycloak.KeycloakUnavailableException.Reason;
import app.gymprint.net.OutboundHttp;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.net.URI;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.util.UriComponentsBuilder;

/**
 * Schmale Anbindung an die Admin-REST-API des Realms für Einladungen (#46, ADR 0021): Benutzer suchen, anlegen,
 * Aktions-E-Mail auslösen, lesen und löschen. Bewusst ohne {@code keycloak-admin-client} (RESTEasy und Jackson 2
 * neben Jackson 3); es sind fünf Aufrufe.
 *
 * <p>Der Token des Service-Accounts (Client Credentials) wird bis kurz vor Ablauf wiederverwendet. E-Mail-Adressen
 * erscheinen nie in Logs oder Ausnahmetexten (TNFA-05). Scheitert ein Aufruf, steht im Log nur der Schritt, der
 * HTTP-Status und der {@link Reason}; die Oberfläche zeigt den Grund als eigenen Fehlerschlüssel.
 */
@Component
public class KeycloakAdminClient {

    private static final Logger LOG = LoggerFactory.getLogger(KeycloakAdminClient.class);

    public static final String UPDATE_PASSWORD = "UPDATE_PASSWORD";
    public static final String VERIFY_EMAIL = "VERIFY_EMAIL";

    /** Aktionen der Einladung: Passwort setzen und E-Mail bestätigen (docs/02 §3.5). */
    static final List<String> INVITATION_ACTIONS = List.of(UPDATE_PASSWORD, VERIFY_EMAIL);

    /** Abstand zum Ablauf, ab dem ein neuer Token geholt wird. */
    private static final Duration TOKEN_MARGIN = Duration.ofSeconds(30);

    private final RestClient http;
    private final RestClient admin;
    private final String tokenUri;
    private final String adminUri;
    private final KeycloakAdminProperties properties;
    private final Clock clock;

    private String token;
    private Instant tokenValidUntil = Instant.MIN;

    public KeycloakAdminClient(@Value("${gymprint.oidc.issuer-uri}") String issuerUri, KeycloakAdminProperties properties, Clock clock) {
        this.properties = properties;
        this.clock = clock;
        this.tokenUri = issuerUri + "/protocol/openid-connect/token";
        this.adminUri = properties.baseUrl() == null || properties.baseUrl().isBlank()
            ? adminUri(issuerUri)
            : adminUri(stripSlash(properties.baseUrl()) + issuerUri.substring(issuerUri.lastIndexOf("/realms/")));
        // Zentraler Keycloak liegt außerhalb: über den ausgehenden Proxy (#123)
        this.http = RestClient.builder().requestFactory(OutboundHttp.externalRequests(Duration.ofSeconds(10), Duration.ofSeconds(15))).build();
        // Jeder Aufruf der Admin-API mit dem Token des Service-Accounts
        this.admin = http
            .mutate()
            .requestInterceptor((request, body, execution) -> {
                request.getHeaders().setBearerAuth(token());
                return execution.execute(request, body);
            })
            .build();
    }

    /** {@code https://sso/realms/gymprint} wird zu {@code https://sso/admin/realms/gymprint}. */
    static String adminUri(String issuerUri) {
        int realms = issuerUri.lastIndexOf("/realms/");
        if (realms < 0) {
            throw new IllegalArgumentException("gymprint.oidc.issuer-uri endet nicht auf /realms/<realm>");
        }
        return issuerUri.substring(0, realms) + "/admin" + issuerUri.substring(realms);
    }

    private static String stripSlash(String url) {
        return url.endsWith("/") ? url.substring(0, url.length() - 1) : url;
    }

    /** Benutzer mit genau dieser E-Mail; Keycloak vergleicht ohne Groß- und Kleinschreibung. */
    public Optional<String> findUserIdByEmail(String email) {
        URI uri = UriComponentsBuilder.fromUriString(adminUri + "/users")
            .queryParam("email", "{email}")
            .queryParam("exact", true)
            .queryParam("briefRepresentation", true)
            // Vorlage zuerst kodieren, dann Werte streng: sonst bliebe „+“ stehen und Keycloak läse ein Leerzeichen
            .encode()
            .buildAndExpand(email)
            .toUri();
        UserRepresentation[] users = call(Step.SEARCH, () -> admin.get().uri(uri).retrieve().body(UserRepresentation[].class));
        if (users == null) {
            return Optional.empty();
        }
        for (UserRepresentation user : users) {
            if (email.equalsIgnoreCase(user.email())) {
                return Optional.of(user.id());
            }
        }
        return Optional.empty();
    }

    /**
     * Legt einen aktiven Benutzer ohne Zugangsdaten an, der nur noch Passwort setzen und E-Mail bestätigen kann
     * (ADR 0021: deaktivierte Benutzer bekommen keinen Aktions-Link). Ohne Passwort ist keine Anmeldung möglich.
     *
     * @return Benutzer-ID in Keycloak
     */
    public String createInvitedUser(String email) {
        Map<String, Object> user = Map.of(
            "username",
            email,
            "email",
            email,
            "enabled",
            true,
            "emailVerified",
            false,
            "requiredActions",
            INVITATION_ACTIONS
        );
        try {
            URI location = call(Step.CREATE, () ->
                admin.post().uri(adminUri + "/users").contentType(MediaType.APPLICATION_JSON).body(user).retrieve().toBodilessEntity()
            )
                .getHeaders()
                .getLocation();
            if (location == null) {
                throw new KeycloakUnavailableException(new IllegalStateException("Keycloak lieferte keine Benutzeradresse"));
            }
            String path = location.getPath();
            return path.substring(path.lastIndexOf('/') + 1);
        } catch (HttpClientErrorException.Conflict exists) {
            throw new KeycloakUserExistsException();
        }
    }

    /**
     * Keycloak verschickt den Link zum Passwort setzen und E-Mail bestätigen. Er ist {@code lifespan} gültig und nur
     * einmal verwendbar; danach führt er auf {@code redirectUri} (Willkommensseite von Gymprint).
     */
    public void sendInvitationEmail(String userId, String clientId, String redirectUri, Duration lifespan) {
        URI uri = UriComponentsBuilder.fromUriString(adminUri + "/users/{id}/execute-actions-email")
            .queryParam("client_id", "{client}")
            .queryParam("redirect_uri", "{redirect}")
            .queryParam("lifespan", lifespan.toSeconds())
            .encode()
            .buildAndExpand(userId, clientId, redirectUri)
            .toUri();
        call(Step.ACTIONS_EMAIL, () -> admin.put().uri(uri).contentType(MediaType.APPLICATION_JSON).body(INVITATION_ACTIONS).retrieve().toBodilessEntity());
    }

    public Optional<KeycloakUser> findUser(String userId) {
        try {
            UserRepresentation user = call(Step.READ, () -> admin.get().uri(adminUri + "/users/{id}", userId).retrieve().body(UserRepresentation.class));
            return Optional.ofNullable(user).map(found -> new KeycloakUser(found.id(), Boolean.TRUE.equals(found.emailVerified()), found.requiredActions()));
        } catch (HttpClientErrorException.NotFound missing) {
            return Optional.empty();
        }
    }

    /** Löscht den Benutzer; schon gelöscht zählt als Erfolg. */
    public void deleteUser(String userId) {
        try {
            call(Step.DELETE, () -> admin.delete().uri(adminUri + "/users/{id}", userId).retrieve().toBodilessEntity());
        } catch (HttpClientErrorException.NotFound alreadyGone) {
            // nichts zu tun
        }
    }

    /**
     * IDs aller Benutzer des Realms, seitenweise (#125, Abgleich nach einer Wiederherstellung). Weicht die Zahl der
     * gelesenen von {@code /users/count} ab oder scheitert eine Seite, ist die Antwort unvollständig: Dann darf niemand
     * deshalb gelöscht werden.
     *
     * @throws KeycloakUnavailableException bei Netz- oder Serverfehlern und bei unvollständiger Antwort
     */
    public java.util.Set<String> allUserIds(int pageSize) {
        Integer expected = call(Step.COUNT, () -> admin.get().uri(adminUri + "/users/count").retrieve().body(Integer.class));
        if (expected == null) {
            throw new KeycloakUnavailableException(new IllegalStateException("Keycloak lieferte keine Anzahl"));
        }
        java.util.Set<String> ids = new java.util.HashSet<>();
        for (int first = 0; ; first += pageSize) {
            int offset = first;
            UserRepresentation[] page = call(Step.LIST, () ->
                admin
                    .get()
                    .uri(adminUri + "/users?briefRepresentation=true&first={first}&max={max}", offset, pageSize)
                    .retrieve()
                    .body(UserRepresentation[].class)
            );
            if (page == null) {
                throw new KeycloakUnavailableException(new IllegalStateException("Keycloak lieferte keine Seite"));
            }
            for (UserRepresentation user : page) {
                if (user.id() != null) {
                    ids.add(user.id());
                }
            }
            if (page.length < pageSize) {
                break;
            }
        }
        if (ids.size() < expected) {
            throw new KeycloakUnavailableException(new IllegalStateException("Keycloak lieferte " + ids.size() + " von " + expected + " Benutzern"));
        }
        return ids;
    }

    private synchronized String token() {
        Instant now = clock.instant();
        if (token != null && now.isBefore(tokenValidUntil)) {
            return token;
        }
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("grant_type", "client_credentials");
        form.add("client_id", properties.clientId());
        form.add("client_secret", properties.clientSecret() == null ? "" : properties.clientSecret());
        TokenResponse response = call(Step.TOKEN, () -> http.post().uri(tokenUri).contentType(MediaType.APPLICATION_FORM_URLENCODED).body(form).retrieve().body(TokenResponse.class));
        if (response == null || response.access_token() == null) {
            throw new KeycloakUnavailableException(new IllegalStateException("Keycloak lieferte keinen Token"));
        }
        token = response.access_token();
        tokenValidUntil = now.plusSeconds(response.expires_in()).minus(TOKEN_MARGIN);
        return token;
    }

    /** Schritte der Admin-API, für Log und Zuordnung der Fehler. */
    enum Step {
        TOKEN,
        SEARCH,
        CREATE,
        ACTIONS_EMAIL,
        READ,
        DELETE,
        COUNT,
        LIST;

        /** Bei Lesen und Löschen eines Benutzers heißt 404 „nicht vorhanden“; das behandeln die Aufrufer. */
        boolean notFoundExpected() {
            return this == READ || this == DELETE;
        }
    }

    /**
     * 409 und (bei Lesen und Löschen) 404 behandeln die Aufrufer; alles andere wird zu 503 mit Grund. Ein 404 beim
     * Suchen, Anlegen oder Zählen heißt: Die Admin-API ist unter dieser Adresse nicht erreichbar (z. B. vor dem Keycloak
     * gesperrt), also {@link Reason#ADMIN_API_DENIED}.
     */
    private <T> T call(Step step, Supplier<T> request) {
        try {
            return request.get();
        } catch (HttpClientErrorException.Conflict expected) {
            throw expected;
        } catch (HttpClientErrorException.NotFound missing) {
            if (step.notFoundExpected()) {
                throw missing;
            }
            throw unavailable(step, missing.getStatusCode().value(), Reason.ADMIN_API_DENIED, missing);
        } catch (HttpStatusCodeException rejected) {
            int status = rejected.getStatusCode().value();
            if (status == 401) {
                synchronized (this) {
                    token = null;
                }
            }
            throw unavailable(step, status, reason(step, rejected), rejected);
        } catch (RestClientException failed) {
            throw unavailable(step, 0, Reason.UNREACHABLE, failed);
        }
    }

    static Reason reason(Step step, HttpStatusCodeException rejected) {
        int status = rejected.getStatusCode().value();
        if (step == Step.TOKEN) {
            // invalid_client (401) oder unauthorized_client (400): Geheimnis oder Client passt nicht
            return status == 400 || status == 401 ? Reason.CLIENT_REJECTED : Reason.UNREACHABLE;
        }
        if (status == 401 || status == 403) {
            return Reason.ADMIN_API_DENIED;
        }
        if (step == Step.ACTIONS_EMAIL) {
            if (status == 400) {
                // „Invalid redirect uri“ oder „Client doesn't exist“
                return Reason.REDIRECT_REJECTED;
            }
            if (rejected instanceof HttpServerErrorException) {
                // „Failed to send execute actions email“: SMTP des Realms fehlt oder lehnt ab
                return Reason.EMAIL_FAILED;
            }
        }
        return Reason.UNREACHABLE;
    }

    private static KeycloakUnavailableException unavailable(Step step, int status, Reason reason, Exception cause) {
        // Nie die Adresse (enthält Benutzer-IDs bzw. E-Mail) oder den Antworttext ins Log
        if (status == 0) {
            LOG.warn("Keycloak-Admin-API {}: nicht erreichbar ({})", step, cause.getClass().getSimpleName());
        } else {
            LOG.warn("Keycloak-Admin-API {}: HTTP {} ({})", step, status, reason);
        }
        return new KeycloakUnavailableException(reason, cause);
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    record UserRepresentation(String id, String email, Boolean emailVerified, List<String> requiredActions) {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    record TokenResponse(String access_token, long expires_in) {}
}
