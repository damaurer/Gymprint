package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.account.service.ConsentService;
import app.gymprint.account.service.PrivacyNoticeService;
import app.gymprint.config.KeycloakTestcontainer;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.KeycloakApp;
import app.gymprint.test.KeycloakBrowser;
import app.gymprint.test.MutableClock;
import app.gymprint.test.TestIds;
import com.jayway.jsonpath.JsonPath;
import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.keycloak.admin.client.resource.ProtocolMappersResource;
import org.keycloak.admin.client.resource.RealmResource;
import org.keycloak.representations.idm.CredentialRepresentation;
import org.keycloak.representations.idm.UserRepresentation;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;

/** Akzeptanzkriterien aus #3442: Fach-API mit Zugriffstokens der nativen Apps gegen einen echten Keycloak. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import({ KeycloakTestcontainer.class, AppTokenIT.Clocks.class })
class AppTokenIT extends AbstractRepositoryIT {

    private static final String PASSWORD = "App-Anmeldung-2026!";

    @TestConfiguration(proxyBeanMethods = false)
    static class Clocks {

        @Bean
        @Primary
        MutableClock testClock() {
            return new MutableClock();
        }
    }

    @LocalServerPort
    private int port;

    @Autowired
    private KeycloakContainer keycloak;

    @Autowired
    private MutableClock clock;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private ConsentService consents;

    @Autowired
    private PrivacyNoticeService notices;

    @Autowired
    private ExampleNoteService notes;

    private final HttpClient http = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY).build();

    private KeycloakApp app;
    private String username;
    private String subject;

    @BeforeEach
    void createPerson() {
        app = new KeycloakApp(keycloak.getAuthServerUrl());
        username = "app-" + TestIds.id().toString().substring(0, 8);
        UserRepresentation user = new UserRepresentation();
        user.setUsername(username);
        user.setEmail(username + "@localhost.test");
        user.setEmailVerified(true);
        user.setFirstName("Ada");
        user.setLastName("App");
        user.setEnabled(true);
        CredentialRepresentation password = new CredentialRepresentation();
        password.setType(CredentialRepresentation.PASSWORD);
        password.setValue(PASSWORD);
        password.setTemporary(false);
        user.setCredentials(List.of(password));
        try (var response = realm().users().create(user)) {
            assertThat(response.getStatus()).isEqualTo(201);
        }
        subject = realm().users().searchByUsername(username, true).getFirst().getId();
    }

    @AfterEach
    void removePerson() {
        clock.reset();
        if (!realm().users().searchByUsername(username, true).isEmpty()) {
            realm().users().get(subject).remove();
        }
    }

    @Test
    void firstRequestCreatesTheProfileAndNeedsNeitherSessionNorCsrf() throws Exception {
        String token = app.signIn(username, PASSWORD).access();

        HttpResponse<String> account = call("GET", "/api/account", token, null, null);
        assertThat(account.statusCode()).as(account.body()).isEqualTo(200);
        assertThat((String) JsonPath.read(account.body(), "$.login")).isEqualTo(username);
        assertThat((String) JsonPath.read(account.body(), "$.name")).isEqualTo("Ada App");
        assertThat((String) JsonPath.read(account.body(), "$.email")).isEqualTo(username + "@localhost.test");
        assertThat((List<String>) JsonPath.read(account.body(), "$.authorities")).containsExactly("ROLE_USER");
        assertThat(account.headers().allValues("Set-Cookie")).isEmpty();

        // Schreiben ohne CSRF-Token
        HttpResponse<String> changed = call("PUT", "/api/account/time-zone", token, null, "{\"timeZone\":\"Europe/Berlin\"}");
        assertThat(changed.statusCode()).as(changed.body()).isEqualTo(200);
        assertThat(jdbc.queryForObject("select count(*) from http_session where principal_name = ?", Long.class, subject)).isZero();
    }

    @Test
    void browserAndAppAreTheSamePerson() throws Exception {
        KeycloakTestcontainer.allowRedirectsTo(keycloak, port);
        KeycloakBrowser browser = new KeycloakBrowser(port, keycloak.getAuthServerUrl());
        browser.signIn(username, PASSWORD);
        String inBrowser = JsonPath.read(browser.get("/api/account").body(), "$.id");
        String inApp = JsonPath.read(call("GET", "/api/account", app.signIn(username, PASSWORD).access(), null, null).body(), "$.id");
        assertThat(inApp).isEqualTo(inBrowser);
    }

    @Test
    void refreshedTokenTakesOverChangesFromKeycloak() throws Exception {
        KeycloakApp.Tokens tokens = app.signIn(username, PASSWORD);
        assertThat(call("GET", "/api/account", tokens.access(), null, null).body()).contains("Ada App");
        UserRepresentation changed = realm().users().get(subject).toRepresentation();
        changed.setLastName("Neu");
        realm().users().get(subject).update(changed);

        assertThat(call("GET", "/api/account", app.refresh(tokens.refresh()).access(), null, null).body()).contains("Ada Neu");
    }

    @Test
    void wrongIssuerIsRejected() throws Exception {
        // Derselbe Realm und Schlüssel, aber über einen anderen Hostnamen ausgestellt
        String otherHost = keycloak.getAuthServerUrl().replace("localhost", "127.0.0.1");
        assertThat(otherHost).isNotEqualTo(keycloak.getAuthServerUrl());
        expectUnauthorized(new KeycloakApp(otherHost).signIn(username, PASSWORD).access());
    }

    @Test
    void wrongAudienceIsRejected() throws Exception {
        // ID-Token: richtiger Aussteller und Schlüssel, Zielgruppe ist der Client
        expectUnauthorized(app.signIn(username, PASSWORD).id());

        // Access-Token ohne den Mapper der Zielgruppe, wie es andere Clients des Realms bekommen
        String client = realm().clients().findByClientId(KeycloakApp.CLIENT_ID).getFirst().getId();
        ProtocolMappersResource mappers = realm().clients().get(client).getProtocolMappers();
        var audience = mappers.getMappers().stream().filter(mapper -> mapper.getName().equals("gymprint api audience")).findFirst().orElseThrow();
        mappers.delete(audience.getId());
        try {
            expectUnauthorized(app.signIn(username, PASSWORD).access());
        } finally {
            audience.setId(null);
            mappers.createMapper(audience).close();
        }
    }

    @Test
    void expiredAndForgedTokensAreRejected() throws Exception {
        String token = app.signIn(username, PASSWORD).access();
        assertThat(call("GET", "/api/account", token, null, null).statusCode()).isEqualTo(200);
        String[] parts = token.split("\\.");
        expectUnauthorized(parts[0] + "." + parts[1] + "." + new StringBuilder(parts[2]).reverse());
        expectUnauthorized("unsinn");

        clock.advance(Duration.ofMinutes(6));
        expectUnauthorized(token);
    }

    @Test
    void consentAndOwnershipApplyAsInTheBrowser() throws Exception {
        String token = app.signIn(username, PASSWORD).access();
        String path = "/api/example-notes/" + notes.create(newOwner(), null, "Fremde Notiz").id();

        HttpResponse<String> withoutConsent = call("GET", path, token, null, null);
        assertThat(withoutConsent.statusCode()).isEqualTo(403);
        assertThat(withoutConsent.body()).contains("/problems/consent-required");

        HttpResponse<String> accepted = call("POST", "/api/account/consent", token, null, "{\"noticeVersion\": " + notices.currentVersion() + "}");
        assertThat(accepted.statusCode()).as(accepted.body()).isEqualTo(200);
        assertThat(call("GET", path, token, null, null).statusCode()).as("fremde ID").isEqualTo(404);
        String own = "/api/example-notes/" + notes.create(owner(), null, "Eigene Notiz").id();
        assertThat(call("GET", own, token, null, null).statusCode()).isEqualTo(200);
    }

    /** Ein mitgeschicktes Sitzungscookie einer anderen Person überträgt weder deren Identität noch deren Einwilligung. */
    @Test
    void tokenWinsOverASessionCookieOfAnotherPerson() throws Exception {
        KeycloakTestcontainer.allowRedirectsTo(keycloak, port);
        KeycloakBrowser other = new KeycloakBrowser(port, keycloak.getAuthServerUrl());
        other.signIn("sportler2", "sportler2");
        String otherId = JsonPath.read(other.get("/api/account").body(), "$.id");
        consents.accept(UUID.fromString(otherId), notices.currentVersion());
        String path = "/api/example-notes/" + TestIds.id();
        // Danach steht die bestätigte Fassung in der Sitzung
        assertThat(other.get(path).statusCode()).isEqualTo(404);
        String cookie = "SESSION=" + other.cookie("SESSION");

        String token = app.signIn(username, PASSWORD).access();
        HttpResponse<String> account = call("GET", "/api/account", token, cookie, null);
        assertThat((String) JsonPath.read(account.body(), "$.login")).isEqualTo(username);
        assertThat(account.headers().allValues("Set-Cookie")).isEmpty();
        assertThat(other.get(path).statusCode()).as("nach gültigem Token").isEqualTo(404);
        assertThat(call("GET", path, token, cookie, null).statusCode()).isEqualTo(403);
        assertThat(call("GET", path, "unsinn", cookie, null).statusCode()).isEqualTo(401);
        // Die Sitzung im Browser bleibt davon unberührt
        assertThat(other.get(path).statusCode()).isEqualTo(404);
    }

    @Test
    void administrationRejectsAppTokensEvenOfAdministrators() throws Exception {
        KeycloakApp.Tokens tokens = app.signIn(username, PASSWORD);
        // Rolle nach der Anmeldung: Das erneuerte Token trägt sie, ohne dass der Test TOTP einrichten muss
        realm().users().get(subject).roles().realmLevel().add(List.of(realm().roles().get("ROLE_ADMIN").toRepresentation()));
        String token = app.refresh(tokens.refresh()).access();
        assertThat((List<String>) JsonPath.read(call("GET", "/api/account", token, null, null).body(), "$.authorities")).contains("ROLE_ADMIN");

        HttpResponse<String> admin = call("GET", "/api/admin/overview", token, null, null);
        assertThat(admin.statusCode()).isEqualTo(403);
        assertThat(admin.body()).contains("\"errorKey\":\"error.forbidden\"");
        for (String path : List.of("/management/info", "/management/env", "/management/prometheus")) {
            assertThat(call("GET", path, token, null, null).statusCode()).as(path).isEqualTo(401);
        }
    }

    /** Das Zugriffstoken gilt nach der Kontolöschung noch einige Minuten, darf das Profil aber nicht neu anlegen. */
    @Test
    void tokenOfADeletedAccountDoesNotBringTheProfileBack() throws Exception {
        String token = app.signIn(username, PASSWORD).access();
        assertThat(call("GET", "/api/account", token, null, null).statusCode()).isEqualTo(200);
        assertThat(call("DELETE", "/api/account", token, null, null).statusCode()).isEqualTo(204);
        assertThat(realm().users().searchByUsername(username, true)).isEmpty();

        expectUnauthorized(token);
        assertThat(jdbc.queryForObject("select count(*) from user_profile where keycloak_subject = ?", Long.class, subject)).isZero();
    }

    private UUID owner() {
        return jdbc.queryForObject("select id from user_profile where keycloak_subject = ?", UUID.class, subject);
    }

    private void expectUnauthorized(String token) throws Exception {
        HttpResponse<String> response = call("GET", "/api/account", token, null, null);
        assertThat(response.statusCode()).isEqualTo(401);
        assertThat(response.body()).contains("\"errorKey\":\"error.unauthorized\"");
        assertThat(response.headers().firstValue("WWW-Authenticate").orElse("")).startsWith("Bearer").contains("invalid_token");
    }

    private HttpResponse<String> call(String method, String path, String token, String cookie, String json) throws Exception {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create("http://localhost:" + port + path))
            .header("Authorization", "Bearer " + token)
            .method(method, json == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(json));
        if (json != null) {
            request.header("Content-Type", "application/json");
        }
        if (cookie != null) {
            request.header("Cookie", cookie);
        }
        return http.send(request.build(), HttpResponse.BodyHandlers.ofString());
    }

    private RealmResource realm() {
        return keycloak.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM);
    }
}
