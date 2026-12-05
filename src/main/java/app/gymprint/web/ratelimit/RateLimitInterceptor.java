package app.gymprint.web.ratelimit;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.github.bucket4j.Bucket;
import io.github.bucket4j.ConsumptionProbe;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.core.annotation.AnnotatedElementUtils;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.HandlerInterceptor;

/**
 * Prüft {@link RateLimited} vor dem Aufruf des Controllers. Token-Bucket (Bucket4j) im Speicher dieses einen
 * Monolithen; Zähler leben in einem Caffeine-Cache, damit inaktive Schlüssel verschwinden, frühestens nach dem
 * längsten konfigurierten Zeitraum.
 */
public class RateLimitInterceptor implements HandlerInterceptor {

    private static final Duration MIN_RETENTION = Duration.ofHours(2);

    private final RateLimitProperties properties;
    private final Cache<String, Bucket> buckets;

    public RateLimitInterceptor(RateLimitProperties properties) {
        this.properties = properties;
        this.buckets = Caffeine.newBuilder().maximumSize(100_000).expireAfterAccess(retention(properties)).build();
    }

    /**
     * Ein Zähler darf erst verschwinden, wenn er sich ohnehin ganz aufgefüllt hätte; sonst begänne eine Grenze mit
     * längerem Zeitraum (z. B. 1 Tag) nach einer Pause von selbst wieder voll.
     */
    static Duration retention(RateLimitProperties properties) {
        return properties
            .rateLimits()
            .values()
            .stream()
            .map(RateLimitProperties.Limit::period)
            .reduce(MIN_RETENTION, (a, b) -> a.compareTo(b) >= 0 ? a : b);
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
        if (!(handler instanceof HandlerMethod method)) {
            return true;
        }
        RateLimited limit = AnnotatedElementUtils.findMergedAnnotation(method.getMethod(), RateLimited.class);
        if (limit == null) {
            limit = AnnotatedElementUtils.findMergedAnnotation(method.getBeanType(), RateLimited.class);
        }
        if (limit == null) {
            return true;
        }
        RateLimitProperties.Limit config = properties.rateLimits().get(limit.name());
        if (config == null) {
            throw new IllegalStateException("Keine Grenze konfiguriert: gymprint.rate-limits." + limit.name());
        }
        Bucket bucket = buckets.get(limit.name() + "|" + key(limit.key(), request), ignored -> newBucket(config));
        ConsumptionProbe probe = bucket.tryConsumeAndReturnRemaining(1);
        if (!probe.isConsumed()) {
            long seconds = Math.max(1, TimeUnit.NANOSECONDS.toSeconds(probe.getNanosToWaitForRefill() + 999_999_999L));
            throw new RateLimitExceededException(seconds);
        }
        return true;
    }

    private static Bucket newBucket(RateLimitProperties.Limit config) {
        return Bucket.builder()
            .addLimit(limit -> limit.capacity(config.capacity()).refillGreedy(config.capacity(), config.period()))
            .build();
    }

    private static String key(RateLimitKey key, HttpServletRequest request) {
        return switch (key) {
            case GLOBAL -> "global";
            case IP -> "ip:" + request.getRemoteAddr();
            case USER -> {
                Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
                yield authentication != null && authentication.isAuthenticated() && !(authentication instanceof AnonymousAuthenticationToken)
                    ? "user:" + authentication.getName()
                    : "ip:" + request.getRemoteAddr();
            }
        };
    }
}
