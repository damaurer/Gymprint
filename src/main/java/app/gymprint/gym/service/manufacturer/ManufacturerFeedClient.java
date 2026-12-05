package app.gymprint.gym.service.manufacturer;

import app.gymprint.net.OutboundHttp;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/**
 * Abruf eines Datenfeeds (#133, ADR 0103: Datei unter fester Adresse): nur HTTPS, nur Ziele aus
 * {@code gymprint.gym.manufacturer-sync.allowed-hosts} (die auch in der Freigabeliste des Proxys stehen), über
 * {@link OutboundHttp#external()}, ohne Weiterleitungen, mit Größen- und Zeitgrenze. Zugangsdaten kommen zur Laufzeit aus
 * dem Geheimnisspeicher (Umgebungsvariable mit dem Namen der Referenz) und stehen nie in der Datenbank.
 */
@Component
public class ManufacturerFeedClient {

    /** Fehlschlag mit festem Grund; {@code retryAfter} aus der Antwort der Quelle, sonst leer. */
    public static class FeedException extends RuntimeException {

        private final String reason;
        private final Duration retryAfter;

        FeedException(String reason, Duration retryAfter) {
            super(reason, null, false, false);
            this.reason = reason;
            this.retryAfter = retryAfter;
        }

        public String reason() {
            return reason;
        }

        public Optional<Duration> retryAfter() {
            return Optional.ofNullable(retryAfter);
        }
    }

    private final List<String> allowedHosts;
    private final Environment environment;
    private final HttpClient client;

    public ManufacturerFeedClient(@Value("${gymprint.gym.manufacturer-sync.allowed-hosts:}") String allowedHosts, Environment environment) {
        this.allowedHosts = Arrays.stream(allowedHosts.split(",")).map(String::strip).filter(host -> !host.isEmpty()).map(host -> host.toLowerCase(Locale.ROOT)).toList();
        this.environment = environment;
        this.client = OutboundHttp.external().connectTimeout(Duration.ofSeconds(10)).followRedirects(HttpClient.Redirect.NEVER).build();
    }

    /** Steht das Ziel der Adresse in der Freigabeliste? Nur HTTPS ohne Port und Zugangsdaten in der Adresse. */
    public boolean allowed(String address) {
        URI uri;
        try {
            uri = address == null ? null : URI.create(address);
        } catch (IllegalArgumentException e) {
            return false;
        }
        if (uri == null || !"https".equals(uri.getScheme()) || uri.getHost() == null || uri.getUserInfo() != null || (uri.getPort() != -1 && uri.getPort() != 443)) {
            return false;
        }
        String host = uri.getHost().toLowerCase(Locale.ROOT);
        return allowedHosts.stream().anyMatch(entry -> entry.startsWith(".") ? host.endsWith(entry) : host.equals(entry));
    }

    public byte[] fetch(String address, String credentialRef, Duration timeout) {
        if (!allowed(address)) {
            throw new FeedException("target-not-allowed", null);
        }
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(address)).timeout(timeout).GET();
        if (credentialRef != null) {
            String secret = environment.getProperty(credentialRef);
            if (secret == null || secret.isBlank()) {
                throw new FeedException("credentials-missing", null);
            }
            request.header("Authorization", "Bearer " + secret);
        }
        HttpResponse<InputStream> response;
        try {
            response = client.send(request.build(), HttpResponse.BodyHandlers.ofInputStream());
        } catch (IOException e) {
            throw new FeedException("unreachable", null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new FeedException("timeout", null);
        }
        try (InputStream body = response.body()) {
            int status = response.statusCode();
            if (status == 429 || status == 503) {
                throw new FeedException("rate-limited", retryAfter(response));
            }
            if (status == 401 || status == 403) {
                throw new FeedException("credentials-rejected", null);
            }
            if (status != 200) {
                throw new FeedException("http-status", null);
            }
            byte[] content = body.readNBytes(FileManufacturerAdapter.MAX_BYTES + 1);
            if (content.length > FileManufacturerAdapter.MAX_BYTES) {
                throw new FeedException("too-large", null);
            }
            return content;
        } catch (IOException e) {
            throw new FeedException("unreachable", null);
        }
    }

    private static Duration retryAfter(HttpResponse<?> response) {
        return response
            .headers()
            .firstValue("Retry-After")
            .map(value -> {
                try {
                    long seconds = Long.parseLong(value.strip());
                    return seconds > 0 && seconds < 7 * 86400 ? Duration.ofSeconds(seconds) : null;
                } catch (NumberFormatException e) {
                    return null;
                }
            })
            .orElse(null);
    }
}
