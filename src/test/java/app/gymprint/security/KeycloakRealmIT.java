package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.config.KeycloakRealmConfig;
import app.gymprint.config.KeycloakTestcontainer;
import app.gymprint.test.InsecureLocalCookies;
import app.gymprint.test.KeycloakApp;
import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.keycloak.representations.idm.RealmRepresentation;
import org.keycloak.representations.idm.RoleRepresentation;
import org.keycloak.util.JsonSerialization;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.MountableFile;

/**
 * Akzeptanzkriterien aus #41 gegen einen leeren Keycloak: Realm als Code mit keycloak-config-cli, idempotent,
 * keine Registrierung, Rollen im Claim {@code roles}, zweiter Faktor für Administratoren, Rechte des Admin-Clients.
 */
@SuppressWarnings("unchecked")
class KeycloakRealmIT {

    private static final String REDIRECT = "http://localhost:8080/login/oauth2/code/keycloak";

    private static final Pattern FORM_ACTION = Pattern.compile("<form[^>]*action=\"([^\"]+)\"");

    private static final KeycloakContainer KEYCLOAK = new KeycloakContainer(KeycloakTestcontainer.IMAGE).withCopyFileToContainer(
        MountableFile.forHostPath(KeycloakTestcontainer.THEME),
        "/opt/keycloak/themes/gymprint"
    );

    private static final Pattern STYLESHEET = Pattern.compile("<link href=\"([^\"]+/css/gymprint\\.css)\"");

    private static final GenericContainer<?> MAILPIT = new GenericContainer<>("axllent/mailpit:v1.34.0").withExposedPorts(8025);

    /** Realm nur aus keycloak/realm/, also wie auf dem zentralen Keycloak (ohne Testkonten). */
    private static RealmRepresentation centralRealm;

    private final HttpClient http = HttpClient.newBuilder()
        .cookieHandler(new InsecureLocalCookies())
        .followRedirects(HttpClient.Redirect.NEVER)
        .proxy(HttpClient.Builder.NO_PROXY)
        .build();

    @BeforeAll
    static void applyRealm() {
        MAILPIT.start();
        KEYCLOAK.start();
        KeycloakRealmConfig.apply(KEYCLOAK, false, smtp());
        centralRealm = KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).toRepresentation();
        KeycloakRealmConfig.apply(KEYCLOAK, true, smtp());
    }

    @AfterAll
    static void stop() {
        KEYCLOAK.stop();
        MAILPIT.stop();
    }

    private static Map<String, String> smtp() {
        return Map.of("GYMPRINT_SMTP_HOST", MAILPIT.getContainerInfo().getNetworkSettings().getIpAddress());
    }

    @Test
    void secondRunChangesNothing() throws Exception {
        String before = snapshot();
        KeycloakRealmConfig.apply(KEYCLOAK, true, smtp());
        assertThat(snapshot()).isEqualTo(before);
    }

    /** #53: Die Testumgebung bekommt einen eigenen Realm im selben Keycloak, ohne den Realm gymprint zu berühren. */
    @Test
    void stagingRealmLivesBesideTheCentralRealm() throws Exception {
        String before = snapshot();
        Map<String, String> staging = new java.util.HashMap<>(smtp());
        staging.put("GYMPRINT_KC_REALM", "gymprint-staging");
        staging.put("GYMPRINT_KC_DISPLAY_NAME", "Gymprint Test");
        staging.put("GYMPRINT_BASE_URL", "https://staging.gymprint.example.org");
        staging.put("GYMPRINT_DEV_URL", "https://staging.gymprint.example.org");
        staging.put("GYMPRINT_OIDC_CLIENT_SECRET", "staging-web-secret");
        staging.put("GYMPRINT_KC_ADMIN_CLIENT_SECRET", "staging-admin-secret");
        KeycloakRealmConfig.apply(KEYCLOAK, false, staging);

        var realm = KEYCLOAK.getKeycloakAdminClient().realm("gymprint-staging");
        assertThat(realm.toRepresentation().getDisplayName()).isEqualTo("Gymprint Test");
        assertThat(realm.toRepresentation().isRegistrationAllowed()).isFalse();
        var web = realm.clients().findByClientId("gymprint-web").getFirst();
        assertThat(web.getRedirectUris()).contains("https://staging.gymprint.example.org/login/oauth2/code/keycloak");
        var mobile = realm.clients().findByClientId("gymprint-mobile").getFirst();
        assertThat(mobile.getRedirectUris()).containsExactly("https://staging.gymprint.example.org/login/app/callback");
        // Eigene Schemas könnte jede App anmelden, sie gibt es nur lokal (ADR 0127)
        assertThat(mobile.getAttributes().get("post.logout.redirect.uris").split("##")).containsOnly("https://staging.gymprint.example.org/login/app/signed-out");
        assertThat(web.getRedirectUris()).noneMatch(uri -> uri.startsWith("http://localhost"));
        assertThat(realm.clients().get(web.getId()).getSecret().getValue()).isEqualTo("staging-web-secret");
        // Ohne Testkonten: Konten der Testumgebung kommen nur über Einladungen
        assertThat(realm.users().search("sportler1", true)).isEmpty();
        assertThat(snapshot()).isEqualTo(before);
    }

    @Test
    void reapplyingRevertsChangesMadeInTheConsole() {
        var realm = KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM);
        try {
            // Wie auf dem zentralen Keycloak: zweimal nur keycloak/realm/ mit unveränderter Datei, dazwischen eine Änderung
            KeycloakRealmConfig.apply(KEYCLOAK, false, smtp());
            RealmRepresentation drift = new RealmRepresentation();
            drift.setRegistrationAllowed(true);
            realm.update(drift);
            KeycloakRealmConfig.apply(KEYCLOAK, false, smtp());
            assertThat(realm.toRepresentation().isRegistrationAllowed()).isFalse();
        } finally {
            KeycloakRealmConfig.apply(KEYCLOAK, true, smtp());
        }
    }

    @Test
    void realmSettingsMatchTheSecurityRules() {
        assertThat(centralRealm.isRegistrationAllowed()).isFalse();
        assertThat(centralRealm.isVerifyEmail()).isTrue();
        assertThat(centralRealm.isLoginWithEmailAllowed()).isTrue();
        assertThat(centralRealm.isBruteForceProtected()).isTrue();
        assertThat(centralRealm.getPasswordPolicy()).contains("length(12)").contains("notEmail").contains("notUsername");
        assertThat(centralRealm.isRememberMe()).isTrue();
        assertThat(centralRealm.getSsoSessionMaxLifespanRememberMe()).isEqualTo(30 * 24 * 3600);
        assertThat(centralRealm.getActionTokenGeneratedByAdminLifespan()).isEqualTo(7 * 24 * 3600);
        assertThat(centralRealm.getDefaultLocale()).isEqualTo("de");
        assertThat(centralRealm.getSupportedLocales()).containsExactlyInAnyOrder("de", "en");
        assertThat(centralRealm.getBrowserFlow()).isEqualTo("gymprint-browser");
        assertThat(centralRealm.getLoginTheme()).isEqualTo("gymprint");
        assertThat(centralRealm.getEmailTheme()).isEqualTo("gymprint");
        assertThat(KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).identityProviders().findAll())
            .allSatisfy(provider -> assertThat(provider.isEnabled()).isFalse());
    }

    /** #47: Die Anmeldeseite kommt im Gymprint-Stil auf Deutsch, Stil und Schriften liefert Keycloak selbst aus. */
    @Test
    void loginPageUsesTheGymprintTheme() throws Exception {
        HttpResponse<String> loginPage = get(realmUrl() + "/protocol/openid-connect/auth?" + authorizationQuery());
        assertThat(loginPage.body()).contains("lang=\"de\"", "Angemeldet bleiben", "Gymprint ist nur auf Einladung nutzbar");
        Matcher stylesheet = STYLESHEET.matcher(loginPage.body());
        assertThat(stylesheet.find()).as("gymprint.css auf der Anmeldeseite").isTrue();
        String css = KEYCLOAK.getAuthServerUrl() + stylesheet.group(1).replaceFirst("^https?://[^/]+", "");
        HttpResponse<String> style = get(css);
        assertThat(style.statusCode()).isEqualTo(200);
        assertThat(style.body()).contains("var(--gp-color-action)").doesNotContain("fonts.googleapis");
        assertThat(get(css.replace("/css/gymprint.css", "/css/tokens.css")).body()).contains("--gp-color-ground");
        assertThat(get(css.replace("/css/gymprint.css", "/fonts/inter-latin-wght-normal.woff2")).statusCode()).isEqualTo(200);
    }

    /** ADR 0120: Passkeys mit Prüfung der Person am Gerät, auffindbar; RS256 für Windows Hello. */
    @Test
    void passkeysAreEnabledWithUserVerification() {
        assertThat(centralRealm.getWebAuthnPolicyPasswordlessPasskeysEnabled()).isTrue();
        assertThat(centralRealm.getWebAuthnPolicyPasswordlessUserVerificationRequirement()).isEqualTo("required");
        assertThat(centralRealm.getWebAuthnPolicyPasswordlessRequireResidentKey()).isEqualTo("Yes");
        assertThat(centralRealm.getWebAuthnPolicyPasswordlessRpEntityName()).isEqualTo("Gymprint");
        assertThat(centralRealm.getWebAuthnPolicyPasswordlessSignatureAlgorithms()).containsExactlyInAnyOrder("ES256", "RS256");
        var flows = KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).flows();
        assertThat(flows.getRequiredAction("webauthn-register-passwordless").isEnabled()).isTrue();
    }

    /** ADR 0120: Das Feld „E-Mail oder Benutzername“ bietet gespeicherte Passkeys an, dazu eine eigene Schaltfläche. */
    @Test
    void loginPageOffersPasskeys() throws Exception {
        String page = get(realmUrl() + "/protocol/openid-connect/auth?" + authorizationQuery()).body();
        assertThat(page).contains("autocomplete=\"username webauthn\"", "Mit Passkey anmelden");
    }

    /** ADR 0120: TOTP für Administratoren nur, wenn die Anmeldung nicht per Passkey lief. */
    @Test
    void adminSecondFactorIsSkippedOnlyAfterPasskey() {
        var flows = KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).flows();
        var executions = flows.getExecutions("gymprint-admin-second-factor");
        assertThat(executions)
            .extracting(execution -> execution.getProviderId() + ":" + execution.getRequirement())
            .containsExactly("conditional-user-role:REQUIRED", "conditional-credential:REQUIRED", "auth-otp-form:REQUIRED");
        String config = executions.get(1).getAuthenticationConfig();
        assertThat(flows.getAuthenticatorConfig(config).getConfig())
            .containsEntry("credentials", "webauthn-passwordless")
            .containsEntry("included", "false");
    }

    @Test
    void registrationIsNotReachable() throws Exception {
        HttpResponse<String> registration = get(realmUrl() + "/protocol/openid-connect/registrations?" + authorizationQuery());
        assertThat(registration.statusCode()).isEqualTo(400);
        assertThat(registration.body()).doesNotContain("kc-register-form");
        assertThat(get(realmUrl() + "/protocol/openid-connect/auth?" + authorizationQuery()).body()).doesNotContain("registrations");
    }

    @Test
    void tokenOfSportler1CarriesRoleUserInClaimRoles() throws Exception {
        HttpResponse<String> afterLogin = signIn("sportler1", "sportler1");
        assertThat(afterLogin.statusCode()).isEqualTo(302);
        String location = afterLogin.headers().firstValue("Location").orElseThrow();
        assertThat(location).startsWith(REDIRECT);
        String code = Pattern.compile("[?&]code=([^&]+)").matcher(location).results().findFirst().orElseThrow().group(1);

        Map<String, Object> tokens = postForm(
            realmUrl() + "/protocol/openid-connect/token",
            "grant_type=authorization_code&code=" + code + "&redirect_uri=" + encode(REDIRECT) + "&code_verifier=" + VERIFIER +
            "&client_id=gymprint-web&client_secret=" + KeycloakRealmConfig.WEB_CLIENT_SECRET
        );
        for (String token : List.of((String) tokens.get("id_token"), (String) tokens.get("access_token"))) {
            assertThat((List<Object>) claims(token).get("roles")).contains("ROLE_USER").doesNotContain("ROLE_ADMIN");
        }
    }

    @Test
    void tokenOfAdminCarriesRoleAdminInClaimRoles() throws Exception {
        // Ohne zweiten Faktor ist keine echte Anmeldung möglich; Keycloak erzeugt das Token des Clients als Beispiel
        var realm = KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM);
        String client = realm.clients().findByClientId("gymprint-web").getFirst().getId();
        String user = realm.users().searchByUsername("admin", true).getFirst().getId();
        String masterToken = KEYCLOAK.getKeycloakAdminClient().tokenManager().getAccessTokenString();
        for (String kind : List.of("id", "access")) {
            String url = adminUrl() + "/clients/" + client + "/evaluate-scopes/generate-example-" + kind + "-token?scope=openid&userId=" + user;
            HttpResponse<String> example = admin("GET", url, masterToken, null);
            assertThat(example.statusCode()).isEqualTo(200);
            assertThat((List<Object>) JsonSerialization.readValue(example.body(), Map.class).get("roles")).contains("ROLE_USER", "ROLE_ADMIN");
        }
    }

    @Test
    void adminMustSetUpSecondFactor() throws Exception {
        HttpResponse<String> afterLogin = signIn("admin", "admin");
        assertThat(afterLogin.statusCode()).isEqualTo(302);
        assertThat(afterLogin.headers().firstValue("Location").orElseThrow()).contains("required-action").contains("execution=CONFIGURE_TOTP");
    }

    @Test
    void webClientAllowsNeitherPasswordGrantNorImplicitFlow() throws Exception {
        HttpResponse<String> password = post(
            realmUrl() + "/protocol/openid-connect/token",
            "grant_type=password&username=sportler1&password=sportler1&client_id=gymprint-web&client_secret=" +
            KeycloakRealmConfig.WEB_CLIENT_SECRET
        );
        assertThat(password.statusCode()).isIn(400, 401);
        assertThat(password.body()).contains("unauthorized_client");

        HttpResponse<String> implicit = get(
            realmUrl() + "/protocol/openid-connect/auth?client_id=gymprint-web&response_type=token&scope=openid&redirect_uri=" + encode(REDIRECT)
        );
        assertThat(implicit.headers().firstValue("Location").orElse("")).contains("error=unauthorized_client");
    }

    /** #3442, ADR 0127: öffentlicher Client der Apps, nur Code mit PKCE und nur mit der festen Rückkehradresse. */
    @Test
    void mobileClientAllowsOnlyCodeWithPkceAndItsOwnRedirect() throws Exception {
        KeycloakApp app = new KeycloakApp(KEYCLOAK.getAuthServerUrl());
        assertThat(app.authorize(KeycloakApp.REDIRECT, true).statusCode()).isEqualTo(200);
        assertThat(app.authorize("app.gymprint.dev:/login/app/callback", true).statusCode()).as("nur lokal").isEqualTo(200);
        assertThat(app.authorize(KeycloakApp.REDIRECT, false).headers().firstValue("Location").orElse(""))
            .startsWith(KeycloakApp.REDIRECT)
            .contains("error=invalid_request");
        for (String redirect : List.of(
            KeycloakApp.REDIRECT + "/anders",
            "http://localhost:8080/login/oauth2/code/keycloak",
            "app.gymprint:/login/app/callback",
            "https://example.org/login/app/callback"
        )) {
            assertThat(app.authorize(redirect, true).statusCode()).as(redirect).isEqualTo(400);
        }
        HttpResponse<String> password = app.token("grant_type=password&username=sportler1&password=sportler1");
        assertThat(password.statusCode()).isIn(400, 401);
        assertThat(password.body()).contains("unauthorized_client");
    }

    @Test
    void accessTokenOfTheAppIsMeantOnlyForTheApi() throws Exception {
        KeycloakApp.Tokens tokens = new KeycloakApp(KEYCLOAK.getAuthServerUrl()).signIn("sportler1", "sportler1");
        Map<String, Object> access = claims(tokens.access());
        assertThat(access).containsEntry("aud", "gymprint-api").containsEntry("azp", "gymprint-mobile").containsKeys("sub", "jti", "email", "name");
        assertThat((List<Object>) access.get("roles")).contains("ROLE_USER").doesNotContain("ROLE_ADMIN");
        assertThat(((Number) access.get("exp")).longValue() - ((Number) access.get("iat")).longValue()).isEqualTo(300);
        assertThat(claims(tokens.id())).containsEntry("aud", "gymprint-mobile");
        assertThat(claims(tokens.refresh())).containsEntry("typ", "Offline");
        // Rollen je Client stehen im Teilexport, sonst meldete gymprint-realm-drift eine Abweichung
        assertThat(KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).partialExport(true, true).getScopeMappings())
            .anySatisfy(mapping -> {
                assertThat(mapping.getClient()).isEqualTo("gymprint-mobile");
                assertThat(mapping.getRoles()).containsExactlyInAnyOrder("ROLE_USER", "ROLE_ADMIN");
            })
            .anySatisfy(mapping -> assertThat(mapping.getClientScope()).isEqualTo("offline_access"));
    }

    /** Jede Erneuerung entwertet das vorige Token; wiederholen geht nur, solange das neue noch nicht benutzt ist. */
    @Test
    void refreshTokensOfTheAppRotate() throws Exception {
        KeycloakApp app = new KeycloakApp(KEYCLOAK.getAuthServerUrl());
        String first = app.signIn("sportler2", "sportler2").refresh();
        app.refresh(first);
        // Antwort verloren: dieselbe Erneuerung noch einmal
        String second = app.refresh(first).refresh();
        // Ausstellungszeiten haben Sekunden; erst danach zählt ein altes Token als überholt
        Thread.sleep(1100);
        String third = app.refresh(second).refresh();
        Thread.sleep(1100);

        HttpResponse<String> stale = app.tryRefresh(first);
        assertThat(stale.statusCode()).isEqualTo(400);
        assertThat(stale.body()).contains("invalid_grant");
        // Ein überholtes Token deutet auf Diebstahl: Keycloak beendet die ganze Anmeldung dieser App
        assertThat(app.tryRefresh(third).statusCode()).isEqualTo(400);
    }

    @Test
    void adminClientManagesUsersButNotTheRealm() throws Exception {
        String token = (String) postForm(
            realmUrl() + "/protocol/openid-connect/token",
            "grant_type=client_credentials&client_id=gymprint-admin-client&client_secret=" + KeycloakRealmConfig.ADMIN_CLIENT_SECRET
        ).get("access_token");
        String users = adminUrl() + "/users";
        String email = "eingeladen-" + UUID.randomUUID() + "@localhost.test";

        HttpResponse<String> created = admin("POST", users, token, "{\"username\":\"" + email + "\",\"email\":\"" + email + "\",\"enabled\":true}");
        assertThat(created.statusCode()).isEqualTo(201);
        String user = created.headers().firstValue("Location").orElseThrow();
        assertThat(admin("GET", user, token, null).statusCode()).isEqualTo(200);
        assertThat(admin("GET", users + "?email=" + encode(email), token, null).body()).contains(email);
        // Neue Konten erhalten ROLE_USER über die Standardrolle, ohne eigene Zuweisung
        String userId = user.substring(user.lastIndexOf('/') + 1);
        assertThat(KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).users().get(userId).roles().realmLevel().listEffective())
            .extracting(RoleRepresentation::getName)
            .contains("ROLE_USER")
            .doesNotContain("ROLE_ADMIN");
        assertThat(admin("PUT", user + "/execute-actions-email", token, "[\"VERIFY_EMAIL\",\"UPDATE_PASSWORD\"]").statusCode()).isEqualTo(204);
        assertThat(mailpitMessagesTo(email)).isPositive();
        assertThat(admin("DELETE", user, token, null).statusCode()).isEqualTo(204);

        assertThat(admin("PUT", adminUrl(), token, "{\"registrationAllowed\":true}").statusCode()).isEqualTo(403);
        assertThat(admin("GET", adminUrl() + "/clients", token, null).statusCode()).isEqualTo(403);
        assertThat(KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).toRepresentation().isRegistrationAllowed()).isFalse();
    }

    // --- Hilfen ---

    /** Fester PKCE-Verifier; der Test prüft den Realm, nicht die Zufälligkeit. */
    private static final String VERIFIER = "gymprint-realm-it-verifier-0123456789-abcdefghijklmnop";

    private static String authorizationQuery() throws Exception {
        String challenge = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(MessageDigest.getInstance("SHA-256").digest(VERIFIER.getBytes(StandardCharsets.US_ASCII)));
        return "client_id=gymprint-web&response_type=code&scope=openid&redirect_uri=" + encode(REDIRECT) + "&code_challenge=" + challenge +
        "&code_challenge_method=S256";
    }

    private HttpResponse<String> signIn(String username, String password) throws Exception {
        HttpResponse<String> loginPage = get(realmUrl() + "/protocol/openid-connect/auth?" + authorizationQuery());
        Matcher action = FORM_ACTION.matcher(loginPage.body());
        assertThat(action.find()).as("Anmeldeformular von Keycloak").isTrue();
        return post(action.group(1).replace("&amp;", "&"), "username=" + encode(username) + "&password=" + encode(password) + "&credentialId=");
    }

    private static Map<String, Object> claims(String jwt) throws IOException {
        return JsonSerialization.readValue(Base64.getUrlDecoder().decode(jwt.split("\\.")[1]), Map.class);
    }

    /** Realm, Clients, Rollen, Abläufe und Benutzer; Reihenfolge und Inhalt müssen nach einem zweiten Lauf gleich sein. */
    private static String snapshot() throws IOException {
        var realm = KEYCLOAK.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM);
        return (
            JsonSerialization.writeValueAsString(realm.partialExport(true, true)) +
            JsonSerialization.writeValueAsString(realm.users().list(0, 100)) +
            JsonSerialization.writeValueAsString(realm.flows().getFlows())
        );
    }

    private long mailpitMessagesTo(String email) throws Exception {
        String url = "http://" + MAILPIT.getHost() + ":" + MAILPIT.getMappedPort(8025) + "/api/v1/search?query=" + encode("to:" + email);
        Map<?, ?> result = JsonSerialization.readValue(get(url).body(), Map.class);
        return ((Number) result.get("messages_count")).longValue();
    }

    private static String realmUrl() {
        return KEYCLOAK.getAuthServerUrl() + "/realms/" + KeycloakTestcontainer.REALM;
    }

    private static String adminUrl() {
        return KEYCLOAK.getAuthServerUrl() + "/admin/realms/" + KeycloakTestcontainer.REALM;
    }

    private HttpResponse<String> get(String url) throws IOException, InterruptedException {
        return http.send(HttpRequest.newBuilder(URI.create(url)).build(), HttpResponse.BodyHandlers.ofString());
    }

    private HttpResponse<String> post(String url, String form) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
            .header("Content-Type", "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString(form))
            .build();
        return http.send(request, HttpResponse.BodyHandlers.ofString());
    }

    private Map<String, Object> postForm(String url, String form) throws IOException, InterruptedException {
        HttpResponse<String> response = post(url, form);
        assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
        return JsonSerialization.readValue(response.body(), Map.class);
    }

    private HttpResponse<String> admin(String method, String url, String token, String json) throws IOException, InterruptedException {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(url)).header("Authorization", "Bearer " + token);
        if (json != null) {
            request.header("Content-Type", "application/json");
        }
        request.method(method, json == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(json));
        return http.send(request.build(), HttpResponse.BodyHandlers.ofString());
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
