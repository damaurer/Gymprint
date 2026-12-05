package app.gymprint.config;

import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.util.Map;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistrar;

/**
 * Keycloak für Integrationstests mit demselben Realm wie lokal und im Betrieb ({@code keycloak/realm/}, angewendet mit
 * keycloak-config-cli) und den Testkonten sportler1, sportler2, admin ({@code keycloak/local/}). Die App spricht den
 * Container über {@code gymprint.oidc.issuer-uri} an.
 */
@TestConfiguration(proxyBeanMethods = false)
public class KeycloakTestcontainer {

    /** Gleiche Version wie in compose.yaml. */
    public static final String IMAGE = "quay.io/keycloak/keycloak:26.7.4";

    public static final String REALM = "gymprint";

    @Bean
    KeycloakContainer keycloak() {
        KeycloakContainer keycloak = new KeycloakContainer(IMAGE).withReuse(true);
        // Vor der App starten und den Realm anwenden; ein zweites start() durch Spring ist wirkungslos
        keycloak.start();
        KeycloakRealmConfig.apply(keycloak, true, Map.of());
        return keycloak;
    }

    @Bean
    DynamicPropertyRegistrar keycloakProperties(KeycloakContainer keycloak) {
        return registry -> registry.add("gymprint.oidc.issuer-uri", () -> keycloak.getAuthServerUrl() + "/realms/" + REALM);
    }
}
