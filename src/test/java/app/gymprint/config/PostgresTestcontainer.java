package app.gymprint.config;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

/**
 * PostgreSQL für Integrationstests, gleiche Version wie lokal und im Betrieb. Spring hält den Container
 * je Anwendungskontext; Tests mit gleicher Konfiguration teilen sich den Kontext und damit den Container.
 * Mit {@code testcontainers.reuse.enable=true} in {@code ~/.testcontainers.properties} bleibt er auch
 * zwischen Testläufen stehen (nur lokal, die CI startet immer neu).
 */
@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestcontainer {

    public static final String IMAGE = "postgres:18.6";

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        return new PostgreSQLContainer(IMAGE).withReuse(true);
    }
}
