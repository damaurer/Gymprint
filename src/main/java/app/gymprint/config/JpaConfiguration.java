package app.gymprint.config;

import java.time.Clock;
import java.time.temporal.ChronoUnit;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

/** JPA-Auditing für {@code createdAt} und {@code updatedAt}; Zeit immer aus der UTC-Uhr (ADR 0005). */
@Configuration(proxyBeanMethods = false)
@EnableJpaAuditing(dateTimeProviderRef = "auditingDateTimeProvider")
public class JpaConfiguration {

    /** Zentrale Uhr der Anwendung (UTC); Tests können sie mit einer {@code @Primary}-Uhr ersetzen. */
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }

    /** Auf Mikrosekunden gekürzt, so genau speichert PostgreSQL; sonst unterscheidet sich der Wert nach dem Laden. */
    @Bean
    DateTimeProvider auditingDateTimeProvider(Clock clock) {
        return () -> Optional.of(clock.instant().truncatedTo(ChronoUnit.MICROS));
    }
}
