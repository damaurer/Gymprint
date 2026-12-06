package app.gymprint.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.keycloak.util.JsonSerialization;

/** Abfragen an Mailpit aus {@link KeycloakTestcontainer#MAILPIT}, z. B. den Link aus einer Einladung (#46). */
public final class Mailpit {

    /** Gleiche Version wie in compose.yaml. */
    public static final String IMAGE = "axllent/mailpit:v1.34.0";

    private static final Pattern ACTION_LINK = Pattern.compile("(https?://\\S+/login-actions/action-token\\S+)");

    private static final HttpClient HTTP = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY).build();

    private Mailpit() {}

    /** Zahl der E-Mails an die Adresse. */
    public static long countTo(String email) throws IOException, InterruptedException {
        return ((Number) search(email).get("messages_count")).longValue();
    }

    /** Aktions-Link aus der neuesten E-Mail an die Adresse; wartet bis zu 15 Sekunden, bis sie da ist. */
    public static String latestActionLinkTo(String email, int expectedCount) throws IOException, InterruptedException {
        Matcher link = ACTION_LINK.matcher(latestMessageTo(email, expectedCount).text());
        assertThat(link.find()).as("Aktions-Link in der E-Mail").isTrue();
        return link.group(1);
    }

    /** Neueste E-Mail an die Adresse mit Betreff, HTML und Text; wartet bis zu 15 Sekunden, bis sie da ist (#47). */
    @SuppressWarnings("unchecked")
    public static Message latestMessageTo(String email, int expectedCount) throws IOException, InterruptedException {
        Instant deadline = Instant.now().plus(Duration.ofSeconds(15));
        while (countTo(email) < expectedCount) {
            assertThat(Instant.now()).as("E-Mail an die Einladung kommt an").isBefore(deadline);
            Thread.sleep(250);
        }
        List<Map<String, Object>> messages = (List<Map<String, Object>>) search(email).get("messages");
        Map<String, Object> message = JsonSerialization.readValue(get("/api/v1/message/" + messages.getFirst().get("ID")), Map.class);
        return new Message((String) message.get("Subject"), (String) message.get("HTML"), (String) message.get("Text"));
    }

    public record Message(String subject, String html, String text) {}

    private static Map<?, ?> search(String email) throws IOException, InterruptedException {
        return JsonSerialization.readValue(get("/api/v1/search?query=" + URLEncoder.encode("to:" + email, StandardCharsets.UTF_8)), Map.class);
    }

    private static String get(String path) throws IOException, InterruptedException {
        var mailpit = KeycloakTestcontainer.MAILPIT;
        String url = "http://" + mailpit.getHost() + ":" + mailpit.getMappedPort(8025) + path;
        return HTTP.send(HttpRequest.newBuilder(URI.create(url)).build(), HttpResponse.BodyHandlers.ofString()).body();
    }
}
