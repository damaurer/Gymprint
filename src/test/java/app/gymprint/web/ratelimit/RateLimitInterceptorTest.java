package app.gymprint.web.ratelimit;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.Map;
import org.junit.jupiter.api.Test;

class RateLimitInterceptorTest {

    @Test
    void countersLiveAtLeastAsLongAsTheLongestPeriod() {
        var properties = new RateLimitProperties(
            Map.of("short", new RateLimitProperties.Limit(10, Duration.ofMinutes(1)), "daily", new RateLimitProperties.Limit(5, Duration.ofDays(1)))
        );
        assertThat(RateLimitInterceptor.retention(properties)).isEqualTo(Duration.ofDays(1));
    }

    @Test
    void countersLiveAtLeastTwoHours() {
        assertThat(RateLimitInterceptor.retention(new RateLimitProperties(null))).isEqualTo(Duration.ofHours(2));
    }
}
