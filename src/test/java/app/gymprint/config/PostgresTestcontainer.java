package app.gymprint.config;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

/**
 * PostgreSQL für Integrationstests, gleiche Version wie lokal und im Betrieb. Ein Container je Testlauf: Alle
 * Anwendungskontexte (auch mit unterschiedlicher Konfiguration) teilen sich {@link #POSTGRES}. Spring würde einen
 * Container beim Schließen eines Kontexts stoppen; deshalb ist {@code stop()} wirkungslos, und Ryuk räumt den
 * Container am Ende des Testlaufs ab. Tests dürfen sich darum nicht auf eine leere Datenbank verlassen (eigene IDs).
 * Mit {@code testcontainers.reuse.enable=true} in {@code ~/.testcontainers.properties} bleibt er auch zwischen
 * Testläufen stehen (nur lokal, die CI startet immer neu). Spring hält bis zu 32 Kontexte mit je einem Verbindungspool
 * offen; mit den 100 Verbindungen der Vorgabe brach die volle Suite spät mit „too many clients already“ ab.
 */
@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestcontainer {

    public static final String IMAGE = "postgres:18.7";

    private static final PostgreSQLContainer POSTGRES = new PostgreSQLContainer(IMAGE) {
        @Override
        public void stop() {
            // Geteilt über alle Kontexte des Testlaufs; Ryuk entfernt den Container beim Ende der JVM
        }
    }
        // Jeder zwischengespeicherte Kontext hält einen eigenen Hikari-Pool (bis zu 10 Verbindungen, bis zu 32 Kontexte)
        .withCommand("postgres", "-c", "fsync=off", "-c", "max_connections=500")
        .withReuse(true);

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        return POSTGRES;
    }
}
