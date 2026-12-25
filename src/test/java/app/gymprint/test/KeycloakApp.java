package app.gymprint.test;

import static org.assertj.core.api.Assertions.assertThat;

import com.jayway.jsonpath.JsonPath;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Eine native App für Integrationstests gegen echten Keycloak (#3442): meldet sich im „System-Browser“ über den Client
 * {@code gymprint-mobile} mit PKCE an und tauscht den Code selbst gegen Tokens.
 */
public final class KeycloakApp {

    public static final String CLIENT_ID = "gymprint-mobile";
    public static final String REDIRECT = "http://localhost:8080/login/app/callback";
    public static final String SCOPES = "openid offline_access";

    private static final String VERIFIER = "gymprint-app-it-verifier-0123456789-abcdefghijklmnopqr";
    private static final Pattern CODE = Pattern.compile("[?&]code=([^&]+)");

    private final String realm;
    private final HttpClient http = HttpClient.newBuilder().followRedirects(HttpClient.Redirect.NEVER).proxy(HttpClient.Builder.NO_PROXY).build();

    /** @param keycloakUrl Adresse, unter der diese App Keycloak anspricht; sie bestimmt den Aussteller der Tokens */
    public KeycloakApp(String keycloakUrl) {
        this.realm = keycloakUrl + "/realms/gymprint/protocol/openid-connect";
    }

    public record Tokens(String access, String refresh, String id) {}

    public Tokens signIn(String username, String password) throws Exception {
        KeycloakBrowser browser = new KeycloakBrowser(0, "");
        HttpResponse<String> login = browser.get(authorizationUri(REDIRECT, true));
        assertThat(login.statusCode()).isEqualTo(200);
        String callback = KeycloakBrowser.location(browser.submitLogin(login.body(), username, password));
        assertThat(callback).startsWith(REDIRECT + "?");
        Matcher code = CODE.matcher(callback);
        assertThat(code.find()).as(callback).isTrue();
        return tokens(token("grant_type=authorization_code&code=" + code.group(1) + "&redirect_uri=" + encode(REDIRECT) + "&code_verifier=" + VERIFIER));
    }

    public Tokens refresh(String refreshToken) throws IOException, InterruptedException {
        return tokens(tryRefresh(refreshToken));
    }

    public HttpResponse<String> tryRefresh(String refreshToken) throws IOException, InterruptedException {
        return token("grant_type=refresh_token&refresh_token=" + refreshToken);
    }

    /** Anfrage an den Token-Endpunkt als öffentlicher Client, also ohne Geheimnis. */
    public HttpResponse<String> token(String form) throws IOException, InterruptedException {
        return http.send(
            HttpRequest.newBuilder(URI.create(realm + "/token"))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .POST(HttpRequest.BodyPublishers.ofString(form + "&client_id=" + CLIENT_ID))
                .build(),
            HttpResponse.BodyHandlers.ofString()
        );
    }

    public HttpResponse<String> authorize(String redirectUri, boolean pkce) throws Exception {
        return http.send(HttpRequest.newBuilder(URI.create(authorizationUri(redirectUri, pkce))).build(), HttpResponse.BodyHandlers.ofString());
    }

    private String authorizationUri(String redirectUri, boolean pkce) throws Exception {
        String uri = realm + "/auth?client_id=" + CLIENT_ID + "&response_type=code&scope=" + encode(SCOPES) + "&redirect_uri=" + encode(redirectUri);
        if (!pkce) {
            return uri;
        }
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(VERIFIER.getBytes(StandardCharsets.US_ASCII));
        return uri + "&code_challenge_method=S256&code_challenge=" + Base64.getUrlEncoder().withoutPadding().encodeToString(digest);
    }

    private static Tokens tokens(HttpResponse<String> response) {
        assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
        var json = JsonPath.parse(response.body());
        return new Tokens(json.read("$.access_token"), json.read("$.refresh_token"), json.read("$.id_token"));
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
