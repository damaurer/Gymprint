package app.gymprint.config;

import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.keycloak.admin.client.resource.ClientResource;
import org.keycloak.admin.client.resource.RealmResource;
import org.keycloak.representations.idm.ClientRepresentation;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistrar;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.MountableFile;

/**
 * Keycloak für Integrationstests mit demselben Realm wie lokal und im Betrieb ({@code keycloak/realm/}, angewendet mit
 * keycloak-config-cli) und den Testkonten sportler1, sportler2, admin ({@code keycloak/local/}). Die App spricht den
 * Container über {@code gymprint.oidc.issuer-uri} an. E-Mails aus Keycloak landen in {@link #MAILPIT}.
 */
@TestConfiguration(proxyBeanMethods = false)
public class KeycloakTestcontainer {

    /** Gleiche Version wie in compose.yaml. */
    public static final String IMAGE = "quay.io/keycloak/keycloak:26.8.2-3";

    public static final String REALM = "gymprint";

    /** Login- und E-Mail-Theme aus dem Repository (#47). */
    public static final String THEME = "keycloak/theme/src/main/resources/theme/gymprint";

    /** Mailpit für E-Mails aus Keycloak, z. B. Einladungen (#46); Abfragen über {@link Mailpit}. */
    public static final GenericContainer<?> MAILPIT = new GenericContainer<>(Mailpit.IMAGE).withExposedPorts(8025).withReuse(true);

    @Bean
    KeycloakContainer keycloak() {
        MAILPIT.start();
        KeycloakContainer keycloak = new KeycloakContainer(IMAGE)
            // Theme „gymprint“ wie im Betrieb (#47)
            .withCopyFileToContainer(MountableFile.forHostPath(THEME), "/opt/keycloak/themes/gymprint")
            .withReuse(true);
        // Vor der App starten und den Realm anwenden; ein zweites start() durch Spring ist wirkungslos
        keycloak.start();
        KeycloakRealmConfig.apply(keycloak, true, Map.of("GYMPRINT_SMTP_HOST", MAILPIT.getContainerInfo().getNetworkSettings().getIpAddress()));
        return keycloak;
    }

    /** Der Realm erlaubt nur die festen Ports 8080 und 4200; Tests mit Server laufen auf einem zufälligen Port. */
    public static void allowRedirectsTo(KeycloakContainer keycloak, int port) {
        RealmResource realm = keycloak.getKeycloakAdminClient().realm(REALM);
        ClientResource client = realm.clients().get(realm.clients().findByClientId("gymprint-web").getFirst().getId());
        ClientRepresentation representation = client.toRepresentation();
        List<String> redirectUris = new ArrayList<>(representation.getRedirectUris());
        String testUri = "http://localhost:" + port + "/*";
        if (!redirectUris.contains(testUri)) {
            redirectUris.add(testUri);
            representation.setRedirectUris(redirectUris);
            client.update(representation);
        }
    }

    @Bean
    DynamicPropertyRegistrar keycloakProperties(KeycloakContainer keycloak) {
        return registry -> registry.add("gymprint.oidc.issuer-uri", () -> keycloak.getAuthServerUrl() + "/realms/" + REALM);
    }
}
