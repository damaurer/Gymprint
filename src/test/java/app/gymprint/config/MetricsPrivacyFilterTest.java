package app.gymprint.config;

import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

/** Tag-Werte mit Personenbezug werden ersetzt (#124, ADR 0097). */
class MetricsPrivacyFilterTest {

    @Test
    void replacesUuidsAndEmailAddressesOnly() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        registry.config().meterFilter(new MetricsPrivacyFilter());

        registry.counter("gymprint.test", "id", "0b5e0f4e-6f1c-4c55-9a6e-2f1b0c7d9a11", "mail", "Anna@Example.org", "uri", "/api/plans/{id}").increment();

        var counter = registry.get("gymprint.test").counter();
        assertThat(counter.getId().getTag("id")).isEqualTo("redacted");
        assertThat(counter.getId().getTag("mail")).isEqualTo("redacted");
        assertThat(counter.getId().getTag("uri")).isEqualTo("/api/plans/{id}");
    }

    @Test
    void recognisesPersonalValues() {
        assertThat(MetricsPrivacyFilter.personal("/api/plans/0B5E0F4E-6F1C-4C55-9A6E-2F1B0C7D9A11")).isTrue();
        assertThat(MetricsPrivacyFilter.personal("max@example.org")).isTrue();
        assertThat(MetricsPrivacyFilter.personal("mistral-small-latest")).isFalse();
        assertThat(MetricsPrivacyFilter.personal("HikariPool-1")).isFalse();
        assertThat(MetricsPrivacyFilter.personal(null)).isFalse();
    }
}
