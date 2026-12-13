package app.gymprint.account.keycloak;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.account.keycloak.KeycloakUnavailableException.Reason;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** Gründe, wenn die Admin-API von Keycloak scheitert (Einladung auf staging, „Anmeldung nicht erreichbar“). */
class KeycloakAdminClientTest {

    private static final String TOKEN = "{\"access_token\":\"t\",\"expires_in\":300}";

    private HttpServer server;
    /** Antwort je Pfadanfang: Status und Body. */
    private final Map<String, Map.Entry<Integer, String>> answers = new ConcurrentHashMap<>();

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", this::answer);
        server.start();
        answers.put("/realms/gymprint/protocol/openid-connect/token", Map.entry(200, TOKEN));
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    private void answer(HttpExchange exchange) throws IOException {
        String path = exchange.getRequestURI().getPath();
        Map.Entry<Integer, String> answer = answers
            .entrySet()
            .stream()
            .filter(entry -> path.startsWith(entry.getKey()))
            .max(Map.Entry.comparingByKey((a, b) -> Integer.compare(a.length(), b.length())))
            .map(Map.Entry::getValue)
            .orElse(Map.entry(404, ""));
        byte[] body = answer.getValue().getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json");
        exchange.sendResponseHeaders(answer.getKey(), body.length == 0 ? -1 : body.length);
        if (body.length > 0) {
            exchange.getResponseBody().write(body);
        }
        exchange.close();
    }

    private String base() {
        return "http://127.0.0.1:" + server.getAddress().getPort();
    }

    private KeycloakAdminClient client(String adminBase) {
        return new KeycloakAdminClient(base() + "/realms/gymprint", new KeycloakAdminProperties("gymprint-admin-client", "s", adminBase), Clock.systemUTC());
    }

    private static Reason reasonOf(Runnable call) {
        try {
            call.run();
        } catch (KeycloakUnavailableException e) {
            return e.reason();
        }
        throw new AssertionError("keine KeycloakUnavailableException");
    }

    @Test
    void rejectedClientSecretIsReportedAsSuch() {
        answers.put("/realms/gymprint/protocol/openid-connect/token", Map.entry(401, "{\"error\":\"invalid_client\"}"));

        assertThat(reasonOf(() -> client(null).findUserIdByEmail("a@example.org"))).isEqualTo(Reason.CLIENT_REJECTED);
    }

    @Test
    void forbiddenOrHiddenAdminApiIsReportedAsDenied() {
        answers.put("/admin/realms/gymprint/users", Map.entry(403, ""));
        assertThat(reasonOf(() -> client(null).findUserIdByEmail("a@example.org"))).isEqualTo(Reason.ADMIN_API_DENIED);

        // Proxy vor Keycloak sperrt /admin/: 404 beim Suchen heißt nicht „kein Benutzer“
        answers.remove("/admin/realms/gymprint/users");
        assertThat(reasonOf(() -> client(null).findUserIdByEmail("a@example.org"))).isEqualTo(Reason.ADMIN_API_DENIED);
    }

    @Test
    void failedMailAndRejectedRedirectAreReportedAsSuch() {
        answers.put("/admin/realms/gymprint/users/u1/execute-actions-email", Map.entry(500, "{\"errorMessage\":\"Failed to send execute actions email\"}"));
        assertThat(reasonOf(() -> client(null).sendInvitationEmail("u1", "gymprint-web", "https://x/welcome", Duration.ofDays(7)))).isEqualTo(Reason.EMAIL_FAILED);

        answers.put("/admin/realms/gymprint/users/u1/execute-actions-email", Map.entry(400, "{\"errorMessage\":\"Invalid redirect uri.\"}"));
        assertThat(reasonOf(() -> client(null).sendInvitationEmail("u1", "gymprint-web", "https://x/welcome", Duration.ofDays(7)))).isEqualTo(Reason.REDIRECT_REJECTED);
    }

    @Test
    void unreachableKeycloakIsReportedAsUnreachable() {
        KeycloakAdminClient client = client(null);
        server.stop(0);

        assertThat(reasonOf(() -> client.findUserIdByEmail("a@example.org"))).isEqualTo(Reason.UNREACHABLE);
    }

    @Test
    void missingUserStaysNotFoundWhenReadingOrDeleting() {
        KeycloakAdminClient client = client(null);

        assertThat(client.findUser("u1")).isEmpty();
        client.deleteUser("u1");
    }

    @Test
    void adminApiCanUseItsOwnBaseAddress() {
        answers.put("/admin/realms/gymprint/users", Map.entry(200, "[{\"id\":\"u1\",\"email\":\"a@example.org\"}]"));

        assertThat(client(base() + "/").findUserIdByEmail("a@example.org")).contains("u1");
        assertThat(KeycloakAdminClient.adminUri("https://sso/realms/gymprint")).isEqualTo("https://sso/admin/realms/gymprint");
    }

    @Test
    void errorKeysAreTranslated() throws IOException {
        for (String language : List.of("de", "en")) {
            String texts = java.nio.file.Files.readString(java.nio.file.Path.of("frontend/public/i18n/" + language + ".json"));
            for (Reason reason : Reason.values()) {
                assertThat(texts).contains("\"" + reason.errorKey().substring("error.invitation.".length()) + "\"");
            }
        }
        assertThatThrownBy(() -> {
            throw new KeycloakUnavailableException(Reason.EMAIL_FAILED, null);
        }).hasMessage("error.invitation.keycloakEmailFailed");
    }
}
