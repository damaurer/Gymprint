package app.gymprint.web.ratelimit;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Grenzwerte je Name, z. B.
 *
 * <pre>
 * gymprint:
 *   rate-limits:
 *     ai-chat: { capacity: 20, period: 1h }
 * </pre>
 *
 * @param rateLimits Grenze je Name aus {@link RateLimited#name()}
 */
@Validated
@ConfigurationProperties(prefix = "gymprint")
public record RateLimitProperties(Map<String, @Valid Limit> rateLimits) {
    public RateLimitProperties {
        rateLimits = rateLimits == null ? Map.of() : Map.copyOf(rateLimits);
    }

    /**
     * @param capacity Aufrufe je Zeitraum
     * @param period Zeitraum, in dem sich die Aufrufe gleichmäßig wieder auffüllen
     */
    public record Limit(@Min(1) long capacity, @NotNull Duration period) {}
}
