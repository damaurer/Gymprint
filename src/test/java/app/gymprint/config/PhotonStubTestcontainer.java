package app.gymprint.config;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistrar;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.MountableFile;

/**
 * Photon-Stub für Integrationstests (#81): WireMock mit denselben aufgezeichneten Antworten wie lokal
 * ({@code ops/photon/stub}, compose.yaml). Tests können über {@link #addMapping} vorübergehend Ausfälle einspielen und
 * mit {@link #removeMapping} wieder entfernen.
 */
@TestConfiguration(proxyBeanMethods = false)
public class PhotonStubTestcontainer {

    /** Gleiche Version wie in compose.yaml. */
    public static final String IMAGE = "wiremock/wiremock:3.13.2";

    public static final GenericContainer<?> STUB = new GenericContainer<>(IMAGE)
        .withExposedPorts(8080)
        .withCopyFileToContainer(MountableFile.forHostPath("ops/photon/stub"), "/home/wiremock")
        .waitingFor(Wait.forHttp("/__admin/health").forStatusCode(200))
        .withReuse(true);

    private static final HttpClient HTTP = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY).build();

    @Bean
    DynamicPropertyRegistrar photonStubProperties() {
        STUB.start();
        return registry -> registry.add("gymprint.geo.photon-url", PhotonStubTestcontainer::url);
    }

    public static String url() {
        return "http://" + STUB.getHost() + ":" + STUB.getMappedPort(8080);
    }

    /** Legt eine WireMock-Zuordnung an (JSON wie unter {@code ops/photon/stub/mappings}) und liefert ihre ID. */
    public static String addMapping(String mapping) throws IOException, InterruptedException {
        HttpResponse<String> response = HTTP.send(
            HttpRequest.newBuilder(URI.create(url() + "/__admin/mappings"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(mapping))
                .build(),
            HttpResponse.BodyHandlers.ofString()
        );
        if (response.statusCode() != 201) {
            throw new IllegalStateException("WireMock: " + response.statusCode());
        }
        java.util.regex.Matcher id = java.util.regex.Pattern.compile("\"id\"\\s*:\\s*\"([^\"]+)\"").matcher(response.body());
        if (!id.find()) {
            throw new IllegalStateException("WireMock: keine ID");
        }
        return id.group(1);
    }

    public static void removeMapping(String id) throws IOException, InterruptedException {
        HTTP.send(HttpRequest.newBuilder(URI.create(url() + "/__admin/mappings/" + id)).DELETE().build(), HttpResponse.BodyHandlers.discarding());
    }
}
