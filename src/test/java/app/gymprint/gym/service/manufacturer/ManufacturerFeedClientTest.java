package app.gymprint.gym.service.manufacturer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.mock.env.MockEnvironment;

/** Nur freigegebene Ziele sind erreichbar (#133, ADR 0096/0105): HTTPS, Port 443, ohne Zugangsdaten in der Adresse. */
class ManufacturerFeedClientTest {

    private final ManufacturerFeedClient client = new ManufacturerFeedClient("feeds.beispielwerk.example, .daten.example", new MockEnvironment());

    @Test
    void allowsOnlyListedHostsOverHttps() {
        assertThat(client.allowed("https://feeds.beispielwerk.example/produkte.csv")).isTrue();
        assertThat(client.allowed("https://FEEDS.beispielwerk.example:443/produkte.csv")).isTrue();
        assertThat(client.allowed("https://a.daten.example/liste.xlsx")).isTrue();

        assertThat(client.allowed("http://feeds.beispielwerk.example/produkte.csv")).isFalse();
        assertThat(client.allowed("https://feeds.beispielwerk.example:8443/produkte.csv")).isFalse();
        assertThat(client.allowed("https://user:pw@feeds.beispielwerk.example/produkte.csv")).isFalse();
        assertThat(client.allowed("https://feeds.beispielwerk.example.evil.example/x")).isFalse();
        assertThat(client.allowed("https://daten.example/x")).isFalse();
        assertThat(client.allowed("https://169.254.169.254/latest")).isFalse();
        assertThat(client.allowed("file:///etc/passwd")).isFalse();
        assertThat(client.allowed("nicht eine adresse")).isFalse();
        assertThat(client.allowed(null)).isFalse();
    }

    @Test
    void refusesUnlistedTargetsAndMissingCredentialsWithoutARequest() {
        assertThatThrownBy(() -> client.fetch("https://example.org/x.csv", null, Duration.ofSeconds(1)))
            .isInstanceOfSatisfying(ManufacturerFeedClient.FeedException.class, e -> assertThat(e.reason()).isEqualTo("target-not-allowed"));
        assertThatThrownBy(() -> client.fetch("https://feeds.beispielwerk.example/x.csv", "GYMPRINT_FEED_FEHLT", Duration.ofSeconds(1)))
            .isInstanceOfSatisfying(ManufacturerFeedClient.FeedException.class, e -> assertThat(e.reason()).isEqualTo("credentials-missing"));
    }
}
