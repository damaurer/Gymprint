package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.config.KeycloakTestcontainer;
import app.gymprint.config.PostgresTestcontainer;
import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.io.IOException;
import java.net.CookieHandler;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.keycloak.admin.client.resource.ClientResource;
import org.keycloak.representations.idm.ClientRepresentation;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.WebEnvironment;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;

/**
 * Vollständige Anmeldung über den Backend-for-Frontend gegen einen echten Keycloak: Weiterleitung, Anmeldeformular,
 * Rückruf mit Code, Sitzung, danach GET /api/account. Läuft ohne lokal gestartete Dienste.
 */
@SpringBootTest(webEnvironment = WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
@Import({ PostgresTestcontainer.class, KeycloakTestcontainer.class })
class KeycloakLoginIT {

    private static final Pattern FORM_ACTION = Pattern.compile("<form[^>]*action=\"([^\"]+)\"");

    @LocalServerPort
    private int port;

    @Autowired
    private KeycloakContainer keycloak;

    private final HttpClient http = HttpClient.newBuilder()
        .cookieHandler(new InsecureLocalCookies())
        .followRedirects(HttpClient.Redirect.NEVER)
        .proxy(HttpClient.Builder.NO_PROXY)
        .build();

    @BeforeEach
    void allowRedirectToRandomPort() {
        // Der Realm erlaubt nur die festen Ports 8080 und 4200; der Test läuft auf einem zufälligen Port
        ClientResource client = keycloak
            .getKeycloakAdminClient()
            .realm(KeycloakTestcontainer.REALM)
            .clients()
            .get(keycloak.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).clients().findByClientId("gymprint-web").getFirst().getId());
        ClientRepresentation representation = client.toRepresentation();
        List<String> redirectUris = new ArrayList<>(representation.getRedirectUris());
        String testUri = "http://localhost:" + port + "/*";
        if (!redirectUris.contains(testUri)) {
            redirectUris.add(testUri);
            representation.setRedirectUris(redirectUris);
            client.update(representation);
        }
    }

    @Test
    void sportler1CanSignIn() throws Exception {
        assertThat(signIn("sportler1", "sportler1")).contains("\"login\":\"sportler1\"").contains("\"ROLE_USER\"").doesNotContain("ROLE_ADMIN");
    }

    @Test
    void adminHasAdminRole() throws Exception {
        assertThat(signIn("admin", "admin")).contains("\"login\":\"admin\"").contains("\"ROLE_ADMIN\"");
    }

    @Test
    void wrongPasswordDoesNotSignIn() throws Exception {
        HttpResponse<String> loginPage = followToLoginPage();
        HttpResponse<String> result = submitLogin(loginPage.body(), "sportler2", "falsch");
        // Keycloak zeigt das Formular erneut statt zur App zurückzuleiten
        assertThat(result.statusCode()).isEqualTo(200);
        assertThat(get("/api/account").statusCode()).isEqualTo(401);
    }

    /** Meldet sich an und liefert die Antwort von GET /api/account. */
    private String signIn(String username, String password) throws Exception {
        HttpResponse<String> callback = submitLogin(followToLoginPage().body(), username, password);
        assertThat(callback.statusCode()).isEqualTo(302);
        String callbackUri = location(callback);
        assertThat(callbackUri).startsWith("http://localhost:" + port + "/login/oauth2/code/keycloak");
        HttpResponse<String> afterLogin = http.send(HttpRequest.newBuilder(URI.create(callbackUri)).build(), HttpResponse.BodyHandlers.ofString());
        assertThat(afterLogin.statusCode()).isEqualTo(302);
        HttpResponse<String> account = get("/api/account");
        assertThat(account.statusCode()).isEqualTo(200);
        return account.body();
    }

    private HttpResponse<String> followToLoginPage() throws IOException, InterruptedException {
        HttpResponse<String> toKeycloak = get("/oauth2/authorization/keycloak");
        assertThat(toKeycloak.statusCode()).isEqualTo(302);
        String authorizationUri = location(toKeycloak);
        assertThat(authorizationUri).startsWith(keycloak.getAuthServerUrl() + "/realms/gymprint/protocol/openid-connect/auth");
        HttpResponse<String> loginPage = http.send(HttpRequest.newBuilder(URI.create(authorizationUri)).build(), HttpResponse.BodyHandlers.ofString());
        assertThat(loginPage.statusCode()).isEqualTo(200);
        return loginPage;
    }

    private HttpResponse<String> submitLogin(String loginPage, String username, String password) throws IOException, InterruptedException {
        Matcher action = FORM_ACTION.matcher(loginPage);
        assertThat(action.find()).as("Anmeldeformular von Keycloak").isTrue();
        String form = "username=" + encode(username) + "&password=" + encode(password) + "&credentialId=";
        HttpRequest request = HttpRequest.newBuilder(URI.create(action.group(1).replace("&amp;", "&")))
            .header("Content-Type", "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString(form))
            .build();
        return http.send(request, HttpResponse.BodyHandlers.ofString());
    }

    private HttpResponse<String> get(String path) throws IOException, InterruptedException {
        return http.send(HttpRequest.newBuilder(URI.create("http://localhost:" + port + path)).build(), HttpResponse.BodyHandlers.ofString());
    }

    private static String location(HttpResponse<?> response) {
        return response.headers().firstValue("Location").orElseThrow();
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    /**
     * Minimaler Cookie-Speicher je Host und Port. Keycloak setzt seine Sitzungs-Cookies mit {@code Secure}; Browser senden
     * sie an localhost auch über HTTP, {@link java.net.CookieManager} nicht. Pfade und Ablauf spielen im Test keine Rolle.
     */
    private static final class InsecureLocalCookies extends CookieHandler {

        private final Map<String, Map<String, String>> cookies = new ConcurrentHashMap<>();

        @Override
        public Map<String, List<String>> get(URI uri, Map<String, List<String>> requestHeaders) {
            Map<String, String> stored = cookies.getOrDefault(key(uri), Map.of());
            if (stored.isEmpty()) {
                return Map.of();
            }
            List<String> pairs = stored.entrySet().stream().map(cookie -> cookie.getKey() + "=" + cookie.getValue()).toList();
            return Map.of("Cookie", List.of(String.join("; ", pairs)));
        }

        @Override
        public void put(URI uri, Map<String, List<String>> responseHeaders) {
            Map<String, String> stored = cookies.computeIfAbsent(key(uri), host -> new LinkedHashMap<>());
            responseHeaders.forEach((name, values) -> {
                if ("Set-Cookie".equalsIgnoreCase(name)) {
                    for (String value : values) {
                        String pair = value.split(";", 2)[0];
                        int separator = pair.indexOf('=');
                        String cookieName = pair.substring(0, separator).trim();
                        String cookieValue = pair.substring(separator + 1).trim();
                        boolean expired = value.toLowerCase().contains("max-age=0");
                        if (expired || cookieValue.isEmpty()) {
                            stored.remove(cookieName);
                        } else {
                            stored.put(cookieName, cookieValue);
                        }
                    }
                }
            });
        }

        private static String key(URI uri) {
            return uri.getHost() + ":" + uri.getPort();
        }
    }
}
