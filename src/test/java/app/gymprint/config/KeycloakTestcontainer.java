package app.gymprint.config;

import dasniko.testcontainers.keycloak.KeycloakContainer;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistrar;

/**
 * Keycloak für Integrationstests mit demselben Realm wie lokal ({@code src/main/docker/keycloak/gymprint-realm.json},
 * Testkonten sportler1, sportler2, admin). Die App spricht den Container über {@code gymprint.oidc.issuer-uri} an.
 */
@TestConfiguration(proxyBeanMethods = false)
public class KeycloakTestcontainer {

    /** Gleiche Version wie in compose.yaml. */
    public static final String IMAGE = "quay.io/keycloak/keycloak:26.7.4";

    public static final String REALM = "gymprint";

    @Bean
    KeycloakContainer keycloak() {
        return new KeycloakContainer(IMAGE).withRealmImportFile("keycloak/gymprint-realm.json").withReuse(true);
    }

    @Bean
    DynamicPropertyRegistrar keycloakProperties(KeycloakContainer keycloak) {
        return registry -> registry.add("gymprint.oidc.issuer-uri", () -> keycloak.getAuthServerUrl() + "/realms/" + REALM);
    }
}
