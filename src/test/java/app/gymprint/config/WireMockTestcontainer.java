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

/**
 * WireMock für Integrationstests: spielt die KI-Anbieter (#96, #252) und die Websuche des Trainers (#102). Er startet
 * ohne Zuordnungen; Tests legen sie über {@link #addMapping} an und entfernen sie mit {@link #removeMapping} wieder.
 */
@TestConfiguration(proxyBeanMethods = false)
public class WireMockTestcontainer {

    public static final String IMAGE = "wiremock/wiremock:3.13.2";

    public static final GenericContainer<?> STUB = new GenericContainer<>(IMAGE)
        .withExposedPorts(8080)
        .waitingFor(Wait.forHttp("/__admin/health").forStatusCode(200))
        .withReuse(true);

    private static final HttpClient HTTP = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY).build();

    @Bean
    DynamicPropertyRegistrar wireMockProperties() {
        STUB.start();
        return registry -> {
            // KI-Anbieter in AiGatewayIT, AnthropicProviderIT und weiteren; Zuordnungen legt der Test selbst an
            registry.add("gymprint.ai.regions.mistral.test", WireMockTestcontainer::url);
            registry.add("gymprint.ai.regions.anthropic.test", WireMockTestcontainer::url);
            // Und die Websuche des Trainers (#102, SearXNG-Format); Antworten legt ExerciseWebSearchIT an
            registry.add("gymprint.ai.web-search.url", () -> url() + "/websearch");
            // Referenzwerte für „Essen per Foto“ (ADR 0128); Antworten legt FoodPhotoIT an
            registry.add("gymprint.nutrition.references.usda.url", () -> url() + "/usda");
            registry.add("gymprint.nutrition.references.usda.api-key", () -> "test-key");
            registry.add("gymprint.nutrition.references.open-food-facts.url", () -> url() + "/off");
        };
    }

    public static String url() {
        return "http://" + STUB.getHost() + ":" + STUB.getMappedPort(8080);
    }

    /** Legt eine WireMock-Zuordnung an (WireMock-JSON) und liefert ihre ID. */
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

    /** Anfragen an den Stub, deren Pfad {@code path} ist (seit Start des Containers; Tests vergleichen vorher und nachher). */
    public static int countRequests(String path) throws IOException, InterruptedException {
        HttpResponse<String> response = HTTP.send(
            HttpRequest.newBuilder(URI.create(url() + "/__admin/requests/count"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString("{\"urlPath\":\"" + path + "\"}"))
                .build(),
            HttpResponse.BodyHandlers.ofString()
        );
        java.util.regex.Matcher count = java.util.regex.Pattern.compile("\"count\"\\s*:\\s*(\\d+)").matcher(response.body());
        if (!count.find()) {
            throw new IllegalStateException("WireMock: keine Zählung");
        }
        return Integer.parseInt(count.group(1));
    }

    /** Rümpfe aller POST-Anfragen an {@code path} seit Start des Containers, z. B. was beim falschen KI-Anbieter ankam (#97). */
    public static java.util.List<String> requestBodies(String path) throws IOException, InterruptedException {
        HttpResponse<String> response = HTTP.send(
            HttpRequest.newBuilder(URI.create(url() + "/__admin/requests/find"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString("{\"method\":\"POST\",\"urlPath\":\"" + path + "\"}"))
                .build(),
            HttpResponse.BodyHandlers.ofString()
        );
        java.util.List<String> bodies = new java.util.ArrayList<>();
        tools.jackson.databind.json.JsonMapper.builder().build().readTree(response.body()).path("requests").forEach(request -> bodies.add(request.path("body").asString()));
        return bodies;
    }

    /** Setzt alle Szenarien (zustandsabhängige Zuordnungen) auf {@code Started} zurück. */
    public static void resetScenarios() throws IOException, InterruptedException {
        HTTP.send(HttpRequest.newBuilder(URI.create(url() + "/__admin/scenarios/reset")).POST(HttpRequest.BodyPublishers.noBody()).build(), HttpResponse.BodyHandlers.discarding());
    }

    public static void removeMapping(String id) throws IOException, InterruptedException {
        HTTP.send(HttpRequest.newBuilder(URI.create(url() + "/__admin/mappings/" + id)).DELETE().build(), HttpResponse.BodyHandlers.discarding());
    }
}
