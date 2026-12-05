package app.gymprint.web.ratelimit;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * Begrenzt die Aufrufe eines Endpunkts (ADR 0006). Die Grenzwerte stehen unter {@code gymprint.rate-limits.<name>}.
 * Bei Überschreitung antwortet der Server mit 429, {@code Retry-After} und Problem Details.
 *
 * <pre>{@code
 * @RateLimited(name = "ai-chat", key = RateLimitKey.USER)
 * @PostMapping("/api/ai/messages")
 * }</pre>
 */
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ ElementType.METHOD, ElementType.TYPE })
public @interface RateLimited {
    /** Name der Grenze in der Konfiguration; mehrere Endpunkte dürfen sich eine Grenze teilen. */
    String name();

    /** Wofür der Zähler gilt. */
    RateLimitKey key() default RateLimitKey.USER;
}
