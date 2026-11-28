package app.gymprint.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.net.OutboundHttp;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

/**
 * Ausgehende Verbindungen nehmen den Proxy aus den Systemeigenschaften (#123, ADR 0096). Ein Platzhalter-Proxy
 * protokolliert die Anfragezeilen und lehnt alles ab wie der Proxy der Produktion ein nicht freigegebenes Ziel.
 */
class OutboundProxyTest {

    private final List<String> requests = new CopyOnWriteArrayList<>();
    private ServerSocket proxy;
    private Properties saved;

    @BeforeEach
    void startProxy() throws IOException {
        proxy = new ServerSocket(0, 50, InetAddress.getLoopbackAddress());
        Thread.ofVirtual().start(this::serve);
        saved = (Properties) System.getProperties().clone();
        System.setProperty("https.proxyHost", "127.0.0.1");
        System.setProperty("https.proxyPort", String.valueOf(proxy.getLocalPort()));
        System.setProperty("http.nonProxyHosts", "localhost|127.*");
    }

    @AfterEach
    void stopProxy() throws IOException {
        System.setProperties(saved);
        proxy.close();
    }

    @Test
    void externalClientTunnelsThroughTheProxy() {
        var request = HttpRequest.newBuilder(URI.create("https://fcm.googleapis.com/fcm/send/abc")).timeout(Duration.ofSeconds(5)).build();

        assertThatThrownBy(() -> OutboundHttp.external().build().send(request, HttpResponse.BodyHandlers.discarding())).isInstanceOf(IOException.class);

        assertThat(requests).containsExactly("CONNECT fcm.googleapis.com:443 HTTP/1.1");
    }

    @Test
    void restClientsForKeycloakAndProvidersUseTheProxy() {
        RestClient keycloak = RestClient.builder().requestFactory(OutboundHttp.externalRequests(Duration.ofSeconds(5), Duration.ofSeconds(5))).build();

        assertThatThrownBy(() -> keycloak.get().uri("https://login.example.org/admin/realms/gymprint/users").retrieve().toBodilessEntity()).isInstanceOf(
            ResourceAccessException.class
        );

        assertThat(requests).containsExactly("CONNECT login.example.org:443 HTTP/1.1");
    }

    @Test
    void tokenRequestsOfTheLoginUseTheProxy() {
        RestClient tokens = OidcClientConfiguration.tokenRestClient();

        assertThatThrownBy(() -> tokens.post().uri("https://login.example.org/realms/gymprint/protocol/openid-connect/token").retrieve().toBodilessEntity()).isInstanceOf(
            ResourceAccessException.class
        );

        assertThat(requests).containsExactly("CONNECT login.example.org:443 HTTP/1.1");
    }

    @Test
    void internalClientNeverUsesTheProxy() throws Exception {
        // Ziel ist der Platzhalter selbst, aber als gewöhnlicher Server: Über einen Proxy käme "GET http://…" an
        System.setProperty("http.proxyHost", "127.0.0.1");
        System.setProperty("http.proxyPort", String.valueOf(proxy.getLocalPort()));
        System.setProperty("http.nonProxyHosts", "");
        var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + proxy.getLocalPort() + "/status")).timeout(Duration.ofSeconds(5)).build();

        HttpResponse<Void> response = OutboundHttp.internal().build().send(request, HttpResponse.BodyHandlers.discarding());

        assertThat(response.statusCode()).isEqualTo(403);
        assertThat(requests).containsExactly("GET /status HTTP/1.1");
    }

    private void serve() {
        while (!proxy.isClosed()) {
            try (Socket socket = proxy.accept()) {
                var in = new BufferedReader(new InputStreamReader(socket.getInputStream(), StandardCharsets.US_ASCII));
                requests.add(in.readLine());
                String line;
                while ((line = in.readLine()) != null && !line.isEmpty()) {
                    // Kopfzeilen überspringen
                }
                OutputStream out = socket.getOutputStream();
                out.write("HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".getBytes(StandardCharsets.US_ASCII));
                out.flush();
            } catch (IOException closed) {
                // Ende des Tests
            }
        }
    }
}
