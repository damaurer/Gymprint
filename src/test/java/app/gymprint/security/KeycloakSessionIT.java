package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import app.gymprint.config.KeycloakTestcontainer;
import app.gymprint.config.PostgresTestcontainer;
import app.gymprint.test.KeycloakBrowser;
import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.keycloak.admin.client.resource.ClientResource;
import org.keycloak.admin.client.resource.RealmResource;
import org.keycloak.representations.idm.ClientRepresentation;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.WebEnvironment;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.client.web.HttpSessionOAuth2AuthorizedClientRepository;
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;
import org.springframework.test.context.ActiveProfiles;

/**
 * Sitzung, Abmeldung und Kopplung an Keycloak (#42) gegen einen echten Keycloak: Sitzung samt Tokens in PostgreSQL,
 * RP-initiierte Abmeldung, Back-Channel-Logout und Abmeldung, wenn Keycloak den Refresh ablehnt.
 */
@SpringBootTest(webEnvironment = WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
@Import({ PostgresTestcontainer.class, KeycloakTestcontainer.class })
class KeycloakSessionIT {

    private static final String AUTHORIZED_CLIENTS = HttpSessionOAuth2AuthorizedClientRepository.class.getName() + ".AUTHORIZED_CLIENTS";

    @LocalServerPort
    private int port;

    @Autowired
    private KeycloakContainer keycloak;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private JdbcIndexedSessionRepository sessions;

    private KeycloakBrowser browser;
    private ClientRepresentation original;

    @BeforeEach
    void setUp() {
        original = client().toRepresentation();
        // Der Realm erlaubt nur die festen Ports 8080 und 4200; der Test läuft auf einem zufälligen Port
        ClientRepresentation changed = client().toRepresentation();
        String testUri = "http://localhost:" + port + "/*";
        List<String> redirectUris = new ArrayList<>(changed.getRedirectUris());
        redirectUris.add(testUri);
        changed.setRedirectUris(redirectUris);
        Map<String, String> attributes = new HashMap<>(changed.getAttributes());
        attributes.put("post.logout.redirect.uris", testUri);
        changed.setAttributes(attributes);
        client().update(changed);
        browser = new KeycloakBrowser(port, keycloak.getAuthServerUrl());
    }

    @AfterEach
    void restoreClient() {
        client().update(original);
        realm().users().search("sportler1", true).forEach(user -> realm().users().get(user.getId()).logout());
    }

    @Test
    void sessionWithTokensIsStoredInPostgresAndCookieIsHardened() throws Exception {
        HttpResponse<String> callback = browser.signIn("sportler1", "sportler1");
        String sessionCookie = callback.headers().allValues("Set-Cookie").stream().filter(c -> c.startsWith("SESSION=")).findFirst().orElseThrow();
        assertThat(sessionCookie).contains("HttpOnly").contains("SameSite=Lax").contains("Max-Age=2592000");
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);

        String subject = sportler1Id();
        // Die Anmeldung liegt vollständig in der Datenbank: nach einem Neustart findet die App sie wieder
        List<String> attributes = jdbc.queryForList(
            "select a.attribute_name from http_session s join http_session_attributes a on a.session_primary_id = s.primary_id where s.principal_name = ?",
            String.class,
            subject
        );
        assertThat(attributes).contains("SPRING_SECURITY_CONTEXT", AUTHORIZED_CLIENTS);
    }

    /**
     * Der Service Worker lädt beim ersten Besuch seine Dateien mit dem Cookie der noch anonymen Sitzung, auch während
     * der Anmeldung. Eine solche Anfrage, die die Sitzung vor dem Rückruf geladen hat und erst danach speichert, darf
     * die angemeldete Sitzung nicht zurück auf die alte ID setzen (sonst 401 direkt nach der Anmeldung).
     */
    @Test
    void requestWithPreLoginSessionFinishingAfterCallbackKeepsLogin() throws Exception {
        String loginPage = browser.loginPage().body();
        String anonymousId = new String(Base64.getDecoder().decode(browser.cookie("SESSION")));
        // Wie SessionRepositoryFilter: geladen beim Beginn der Anfrage, gespeichert an ihrem Ende
        Runnable finishStaleRequest = staleRequest(sessions, anonymousId);

        HttpResponse<String> callback = browser.submitLogin(loginPage, "sportler1", "sportler1");
        assertThat(browser.send(java.net.http.HttpRequest.newBuilder(java.net.URI.create(KeycloakBrowser.location(callback))).build()).statusCode()).isEqualTo(302);
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);

        finishStaleRequest.run();

        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);
    }

    @Test
    void logoutEndsGymprintAndKeycloakSessionAndReturnsToWelcome() throws Exception {
        browser.signIn("sportler1", "sportler1");
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);
        assertThat(realm().users().get(sportler1Id()).getUserSessions()).isNotEmpty();

        HttpResponse<String> logout = browser.logout();
        assertThat(logout.statusCode()).isEqualTo(302);
        String endSession = KeycloakBrowser.location(logout);
        assertThat(endSession).startsWith(keycloak.getAuthServerUrl() + "/realms/gymprint/protocol/openid-connect/logout").contains("id_token_hint=");

        HttpResponse<String> keycloakLogout = browser.get(endSession);
        assertThat(keycloakLogout.statusCode()).isEqualTo(302);
        assertThat(KeycloakBrowser.location(keycloakLogout)).isEqualTo("http://localhost:" + port + "/welcome");

        assertThat(browser.get("/api/account").statusCode()).isEqualTo(401);
        assertThat(realm().users().get(sportler1Id()).getUserSessions()).isEmpty();
    }

    @Test
    void logoutWithoutCsrfTokenIsRejected() throws Exception {
        browser.signIn("sportler1", "sportler1");
        HttpResponse<String> response = browser.send(
            java.net.http.HttpRequest.newBuilder(java.net.URI.create("http://localhost:" + port + "/logout"))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .POST(java.net.http.HttpRequest.BodyPublishers.ofString(""))
                .build()
        );
        assertThat(response.statusCode()).isEqualTo(403);
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);
    }

    @Test
    void backChannelLogoutFromKeycloakEndsGymprintSession() throws Exception {
        // Keycloak im Container erreicht die App auf dem Rechner über das Gateway des Docker-Netzes
        String gateway = keycloak.getContainerInfo().getNetworkSettings().getGateway();
        updateClient(Map.of("backchannel.logout.url", "http://" + gateway + ":" + port + "/logout/connect/back-channel/keycloak"));
        int before = sessionsOfSportler1();
        browser.signIn("sportler1", "sportler1");
        assertThat(sessionsOfSportler1()).isEqualTo(before + 1);
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);

        // Abmelden in Keycloak (z. B. „Überall abmelden“ oder Sperre durch den Admin)
        realm().users().get(sportler1Id()).logout();

        await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> assertThat(browser.get("/api/account").statusCode()).isEqualTo(401));
        // Nur die Sitzung dieser SSO-Sitzung (sid) endet; ältere Sitzungen aus anderen Tests bleiben unberührt
        assertThat(sessionsOfSportler1()).isEqualTo(before);
    }

    @Test
    void endedSsoSessionEndsGymprintSessionAtNextTokenRefresh() throws Exception {
        // Access-Token von 60 s gilt mit der Minute Vorlauf sofort als abgelaufen: jeder API-Aufruf erneuert es
        updateClient(Map.of("access.token.lifespan", "60", "backchannel.logout.url", ""));
        browser.signIn("sportler1", "sportler1");
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);
        assertThat(browser.get("/api/account").statusCode()).as("Refresh mit gültiger SSO-Sitzung").isEqualTo(200);

        // Ohne Back-Channel erfährt Gymprint vom Ende erst beim nächsten Refresh
        realm().users().get(sportler1Id()).logout();

        HttpResponse<String> afterSsoEnd = browser.get("/api/account");
        assertThat(afterSsoEnd.statusCode()).isEqualTo(401);
        assertThat(afterSsoEnd.body()).contains("\"errorKey\":\"error.unauthorized\"");
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(401);
    }

    /**
     * Refresh-Tokens gelten im Realm nur einmal (#3442, ADR 0127). Die PWA schickt viele Anfragen gleichzeitig; alle
     * erneuern dasselbe Token, und keine darf die Person abmelden.
     */
    @Test
    void parallelRequestsSurviveRefreshTokenRotation() throws Exception {
        assertThat(realm().toRepresentation().getRevokeRefreshToken()).isTrue();
        updateClient(Map.of("access.token.lifespan", "60", "backchannel.logout.url", ""));
        browser.signIn("sportler1", "sportler1");
        for (int round = 0; round < 4; round++) {
            try (var pool = java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
                var responses = java.util.stream.IntStream.range(0, 8).mapToObj(i -> pool.submit(() -> browser.get("/api/account").statusCode())).toList();
                for (var response : responses) {
                    assertThat(response.get()).as("Runde %d", round).isEqualTo(200);
                }
            }
            // Ausstellungszeiten in Keycloak haben Sekunden; erst danach zählt ein altes Token als überholt
            Thread.sleep(1100);
        }
    }

    /** Lädt die Sitzung wie zu Beginn einer Anfrage; das Ergebnis speichert sie wie an deren Ende. */
    private static <S extends Session> Runnable staleRequest(SessionRepository<S> repository, String id) {
        S session = repository.findById(id);
        assertThat(session).isNotNull();
        return () -> {
            session.setLastAccessedTime(Instant.now());
            repository.save(session);
        };
    }

    private int sessionsOfSportler1() {
        return jdbc.queryForObject("select count(*) from http_session where principal_name = ?", Integer.class, sportler1Id());
    }

    private void updateClient(Map<String, String> extra) {
        ClientRepresentation changed = client().toRepresentation();
        Map<String, String> attributes = new HashMap<>(changed.getAttributes());
        attributes.putAll(extra);
        changed.setAttributes(attributes);
        client().update(changed);
    }

    private RealmResource realm() {
        return keycloak.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM);
    }

    private ClientResource client() {
        return realm().clients().get(realm().clients().findByClientId("gymprint-web").getFirst().getId());
    }

    private String sportler1Id() {
        return realm().users().search("sportler1", true).getFirst().getId();
    }
}
