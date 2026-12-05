package app.gymprint.notification.service;

import app.gymprint.net.OutboundHttp;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Clock;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import org.springframework.stereotype.Component;

/**
 * Eine Zustellung an einen Push-Dienst (RFC 8030 §5) mit dem JDK-{@code HttpClient}: verschlüsselte Nutzlast, VAPID,
 * {@code TTL}, {@code Urgency} und {@code Topic}. Wiederholungen entscheidet der {@link PushDispatcher}.
 */
@Component
class PushSender {

    private final HttpClient http;
    private final VapidKeys vapid;
    private final Duration timeout;
    private final Clock clock;

    PushSender(VapidKeys vapid, PushProperties properties, Clock clock) {
        this.vapid = vapid;
        this.timeout = properties.timeout();
        this.clock = clock;
        // Push-Dienste antworten direkt; Weiterleitungen würden die Freigabeliste umgehen
        this.http = OutboundHttp.external().connectTimeout(timeout).followRedirects(HttpClient.Redirect.NEVER).build();
    }

    /**
     * Antwort des Push-Dienstes.
     *
     * @param status HTTP-Status; 0 ohne Antwort (Netzfehler, Zeitlimit)
     * @param retryAfter Wartezeit aus {@code Retry-After}, sonst {@code null}
     */
    record Response(int status, Duration retryAfter) {
        boolean delivered() {
            return status >= 200 && status < 300;
        }

        boolean gone() {
            return status == 404 || status == 410;
        }

        boolean retryable() {
            return status == 0 || status == 429 || status >= 500;
        }
    }

    Response send(URI endpoint, byte[] body, PushOccasion occasion, String topic) {
        HttpRequest.Builder request = HttpRequest.newBuilder(endpoint)
            .timeout(timeout)
            .header("TTL", Long.toString(occasion.ttl().toSeconds()))
            .header("Urgency", occasion.urgency().header())
            .header("Content-Encoding", "aes128gcm")
            .header("Content-Type", "application/octet-stream")
            .header("Authorization", vapid.authorization(endpoint))
            .POST(HttpRequest.BodyPublishers.ofByteArray(body));
        if (topic != null) {
            request.header("Topic", topic);
        }
        try {
            HttpResponse<Void> response = http.send(request.build(), HttpResponse.BodyHandlers.discarding());
            return new Response(response.statusCode(), response.headers().firstValue("Retry-After").map(this::retryAfter).orElse(null));
        } catch (IOException e) {
            return new Response(0, null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new Response(0, null);
        }
    }

    /** Sekunden oder HTTP-Datum (RFC 9110 §10.2.3); Unlesbares wird ignoriert. */
    private Duration retryAfter(String value) {
        String trimmed = value.strip();
        try {
            return Duration.ofSeconds(Math.max(0, Long.parseLong(trimmed)));
        } catch (NumberFormatException ignored) {
            // HTTP-Datum
        }
        try {
            Duration until = Duration.between(clock.instant(), ZonedDateTime.parse(trimmed, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant());
            return until.isNegative() ? Duration.ZERO : until;
        } catch (DateTimeParseException e) {
            return null;
        }
    }
}
