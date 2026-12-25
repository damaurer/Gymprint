package app.gymprint.config;

import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.startupcheck.OneShotStartupCheckStrategy;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

/**
 * Wendet den Realm aus {@code keycloak/realm/} mit keycloak-config-cli auf einen Keycloak-Testcontainer an, wie lokal in
 * compose.yaml und im Betrieb (#41, ADR 0015). Mit Testkonten zusätzlich {@code keycloak/local/}.
 */
public final class KeycloakRealmConfig {

    /** Gleiches Image wie in compose.yaml. */
    public static final String IMAGE =
        "adorsys/keycloak-config-cli:6.6.0-26.8.1@sha256:1fafe0823820981c5d33d0e7682a27a817f4a178ab6933387a5c2fca366f92f2";

    /** Lokales Geheimnis des Clients gymprint-web (application-dev.yml, compose.yaml). */
    public static final String WEB_CLIENT_SECRET = "gymprint-local-dev-only";

    /** Lokales Geheimnis des Admin-Clients (compose.yaml). */
    public static final String ADMIN_CLIENT_SECRET = "gymprint-admin-local-dev-only";

    private KeycloakRealmConfig() {}

    /**
     * Führt keycloak-config-cli einmal aus und liefert dessen Ausgabe; ein Fehler bricht ab. Der Container erreicht
     * Keycloak über dessen Adresse im Docker-Standardnetz, damit wiederverwendete Container funktionieren.
     */
    public static String apply(KeycloakContainer keycloak, boolean testAccounts, Map<String, String> environment) {
        String keycloakAddress = keycloak.getContainerInfo().getNetworkSettings().getIpAddress();
        Map<String, String> env = new HashMap<>();
        env.put("KEYCLOAK_URL", "http://" + keycloakAddress + ":8080");
        env.put("KEYCLOAK_USER", keycloak.getAdminUsername());
        env.put("KEYCLOAK_PASSWORD", keycloak.getAdminPassword());
        env.put("KEYCLOAK_AVAILABILITYCHECK_ENABLED", "true");
        env.put("KEYCLOAK_AVAILABILITYCHECK_TIMEOUT", "120s");
        env.put("IMPORT_VARSUBSTITUTION_ENABLED", "true");
        // Immer vollständig anwenden: Mit Cache überspringt das Werkzeug unveränderte Dateien und setzt Abweichungen nicht zurück
        env.put("IMPORT_CACHE_ENABLED", "false");
        env.put("IMPORT_FILES_LOCATIONS", testAccounts ? "file:/config/realm/*.yaml,file:/config/local/*.yaml" : "file:/config/realm/*.yaml");
        env.put("GYMPRINT_BASE_URL", "http://localhost:8080");
        env.put("GYMPRINT_DEV_URL", "http://localhost:4200");
        if (testAccounts) {
            // Nur lokal wie in compose.yaml; auf dem zentralen Keycloak gilt die Vorgabe (ADR 0127)
            env.put("GYMPRINT_KC_MOBILE_DEV_URL", "app.gymprint.dev:");
        }
        env.put("GYMPRINT_OIDC_CLIENT_SECRET", WEB_CLIENT_SECRET);
        env.put("GYMPRINT_KC_ADMIN_CLIENT_SECRET", ADMIN_CLIENT_SECRET);
        env.put("GYMPRINT_SMTP_HOST", "localhost");
        env.put("GYMPRINT_SMTP_PORT", "1025");
        env.put("GYMPRINT_SMTP_FROM", "keycloak@gymprint.localhost");
        env.put("GYMPRINT_SMTP_AUTH", "false");
        env.put("GYMPRINT_SMTP_STARTTLS", "false");
        env.putAll(environment);

        try (
            GenericContainer<?> cli = new GenericContainer<>(DockerImageName.parse(IMAGE))
                .withEnv(env)
                .withCopyFileToContainer(MountableFile.forHostPath("keycloak/realm"), "/config/realm")
                .withCopyFileToContainer(MountableFile.forHostPath("keycloak/local"), "/config/local")
                .withStartupCheckStrategy(new OneShotStartupCheckStrategy().withTimeout(Duration.ofMinutes(3)))
        ) {
            cli.start();
            return cli.getLogs();
        }
    }
}
