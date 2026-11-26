package app.gymprint.test;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Ein Browser ohne JavaScript für Integrationstests gegen echten Keycloak: folgt der Anmeldung über den
 * Backend-for-Frontend, hält Cookies und schickt Formulare ab. Weiterleitungen folgt er nicht selbst.
 */
public final class KeycloakBrowser {

    private static final Pattern FORM_ACTION = Pattern.compile("<form[^>]*action=\"([^\"]+)\"");

    /** „Klicken Sie hier, um fortzufahren“ auf der Hinweisseite eines Aktions-Links. */
    private static final Pattern PROCEED_LINK = Pattern.compile("href=\"([^\"]*/login-actions/action-token[^\"]*)\"");

    private final String app;
    private final String keycloak;
    private final InsecureLocalCookies cookies = new InsecureLocalCookies();
    private final HttpClient http;

    /** Seiten, die {@link #completeActions} gezeigt bekam, z. B. für Prüfungen der Texte (#47). */
    private final List<String> actionPages = new ArrayList<>();

    public KeycloakBrowser(int port, String keycloakUrl) {
        this.app = "http://localhost:" + port;
        this.keycloak = keycloakUrl;
        this.http = HttpClient.newBuilder().cookieHandler(cookies).followRedirects(HttpClient.Redirect.NEVER).proxy(HttpClient.Builder.NO_PROXY).build();
    }

    /** Meldet sich an und liefert die Antwort des Rückrufs (/login/oauth2/code/keycloak) mit dem Sitzungscookie. */
    public HttpResponse<String> signIn(String username, String password) throws IOException, InterruptedException {
        HttpResponse<String> callback = submitLogin(loginPage().body(), username, password);
        assertThat(callback.statusCode()).isEqualTo(302);
        String callbackUri = location(callback);
        assertThat(callbackUri).startsWith(app + "/login/oauth2/code/keycloak");
        HttpResponse<String> afterLogin = send(HttpRequest.newBuilder(URI.create(callbackUri)).build());
        assertThat(afterLogin.statusCode()).isEqualTo(302);
        return afterLogin;
    }

    public HttpResponse<String> loginPage() throws IOException, InterruptedException {
        HttpResponse<String> toKeycloak = get("/oauth2/authorization/keycloak");
        assertThat(toKeycloak.statusCode()).isEqualTo(302);
        String authorizationUri = location(toKeycloak);
        assertThat(authorizationUri).startsWith(keycloak + "/realms/gymprint/protocol/openid-connect/auth");
        HttpResponse<String> loginPage = send(HttpRequest.newBuilder(URI.create(authorizationUri)).build());
        assertThat(loginPage.statusCode()).isEqualTo(200);
        return loginPage;
    }

    public HttpResponse<String> submitLogin(String loginPage, String username, String password) throws IOException, InterruptedException {
        Matcher action = FORM_ACTION.matcher(loginPage);
        assertThat(action.find()).as("Anmeldeformular von Keycloak").isTrue();
        String form = "username=" + encode(username) + "&password=" + encode(password) + "&credentialId=";
        return send(
            HttpRequest.newBuilder(URI.create(action.group(1).replace("&amp;", "&")))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .POST(HttpRequest.BodyPublishers.ofString(form))
                .build()
        );
    }

    /** Abmelden wie die App: Formular-POST an /logout mit maskiertem CSRF-Token aus dem Cookie XSRF-TOKEN. */
    public HttpResponse<String> logout() throws IOException, InterruptedException {
        String token = cookie("XSRF-TOKEN");
        assertThat(token).as("CSRF-Cookie").isNotNull();
        return send(
            HttpRequest.newBuilder(URI.create(app + "/logout"))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .POST(HttpRequest.BodyPublishers.ofString("_csrf=" + encode(mask(token))))
                .build()
        );
    }

    /**
     * Folgt einem Aktions-Link aus einer Keycloak-E-Mail wie eine Person: Hinweisseite bestätigen, neues Passwort
     * setzen, fehlende Profilangaben ergänzen (#46). Liefert die letzte Seite, z. B. „Konto aktualisiert“.
     */
    public HttpResponse<String> completeActions(String link, String email, String password, String firstName, String lastName) throws IOException, InterruptedException {
        HttpResponse<String> page = get(link);
        for (int step = 0; step < 12; step++) {
            if (page.statusCode() == 302 || page.statusCode() == 303) {
                String target = location(page);
                if (!target.startsWith(keycloak)) {
                    // Zurück zur App (redirect_uri): fertig
                    return page;
                }
                page = get(target);
                continue;
            }
            actionPages.add(page.body());
            Matcher form = FORM_ACTION.matcher(page.body());
            if (form.find()) {
                String body;
                if (page.body().contains("name=\"password-new\"")) {
                    body = "password-new=" + encode(password) + "&password-confirm=" + encode(password);
                } else if (page.body().contains("name=\"firstName\"")) {
                    // Keycloak verlangt die übrigen Felder des Profils mit
                    body = "username=" + encode(email) + "&email=" + encode(email) + "&firstName=" + encode(firstName) + "&lastName=" + encode(lastName);
                } else {
                    return page;
                }
                page = send(
                    HttpRequest.newBuilder(URI.create(form.group(1).replace("&amp;", "&")))
                        .header("Content-Type", "application/x-www-form-urlencoded")
                        .POST(HttpRequest.BodyPublishers.ofString(body))
                        .build()
                );
                continue;
            }
            Matcher proceed = PROCEED_LINK.matcher(page.body());
            if (proceed.find()) {
                page = get(proceed.group(1).replace("&amp;", "&"));
                continue;
            }
            return page;
        }
        throw new AssertionError("Aktions-Link nicht in 12 Schritten abgeschlossen");
    }

    /**
     * Aufruf wie die App: CSRF-Token unverändert im Header X-XSRF-TOKEN ({@code csrf.spa()}), Inhalt als JSON.
     * Nicht nach MockMvc mit {@code csrf()} im selben Kontext verwenden: Das ersetzt das Token-Repository des Filters.
     */
    public HttpResponse<String> send(String method, String path, String json) throws IOException, InterruptedException {
        String token = cookie("XSRF-TOKEN");
        assertThat(token).as("CSRF-Cookie").isNotNull();
        HttpRequest.BodyPublisher body = json == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(json);
        return send(
            HttpRequest.newBuilder(URI.create(app + path)).header("X-XSRF-TOKEN", token).header("Content-Type", "application/json").method(method, body).build()
        );
    }

    /** Alle Seiten aus Keycloak, die {@link #completeActions} bisher angezeigt bekam (ohne Weiterleitungen). */
    public List<String> actionPages() {
        return List.copyOf(actionPages);
    }

    public HttpResponse<String> get(String path) throws IOException, InterruptedException {
        return send(HttpRequest.newBuilder(URI.create(path.startsWith("http") ? path : app + path)).build());
    }

    public HttpResponse<String> send(HttpRequest request) throws IOException, InterruptedException {
        return http.send(request, HttpResponse.BodyHandlers.ofString());
    }

    /** Wert eines Cookies der App. */
    public String cookie(String name) {
        return cookies
            .get(URI.create(app), java.util.Map.of())
            .getOrDefault("Cookie", List.of(""))
            .stream()
            .flatMap(header -> java.util.Arrays.stream(header.split("; ")))
            .filter(pair -> pair.startsWith(name + "="))
            .map(pair -> pair.substring(name.length() + 1))
            .findFirst()
            .orElse(null);
    }

    /** Maskierung wie frontend/src/app/core/auth/csrf.ts (und XorCsrfTokenRequestAttributeHandler). */
    static String mask(String token) {
        byte[] tokenBytes = token.getBytes(StandardCharsets.UTF_8);
        byte[] random = new byte[tokenBytes.length];
        new SecureRandom().nextBytes(random);
        byte[] combined = new byte[tokenBytes.length * 2];
        System.arraycopy(random, 0, combined, 0, random.length);
        for (int i = 0; i < tokenBytes.length; i++) {
            combined[tokenBytes.length + i] = (byte) (tokenBytes[i] ^ random[i]);
        }
        return Base64.getUrlEncoder().encodeToString(combined);
    }

    public static String location(HttpResponse<?> response) {
        return response.headers().firstValue("Location").orElseThrow();
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
