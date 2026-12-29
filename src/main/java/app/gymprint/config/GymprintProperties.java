package app.gymprint.config;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Anwendungsspezifische Einstellungen unter {@code gymprint.*}.
 *
 * @param oidc Verbindung zum Keycloak-Realm (docs/02 §3.5)
 * @param admin Administrationsbereich (#44)
 * @param help Hilfe und Rechtliches in den Einstellungen (#51)
 */
@Validated
@ConfigurationProperties(prefix = "gymprint")
public record GymprintProperties(Oidc oidc, Admin admin, Help help) {

    /**
     * OIDC-Client für die Anmeldung über Keycloak.
     *
     * @param issuerUri Realm-Adresse, z. B. {@code https://sso.example.de/realms/gymprint}
     * @param clientId Client-ID der Gymprint-Webanwendung
     * @param clientSecret Client-Geheimnis; kommt aus der Umgebung, nie aus dem Repository
     * @param appAudience Zielgruppe ({@code aud}), die Zugriffstokens der nativen Apps tragen müssen (ADR 0127)
     */
    public record Oidc(@NotBlank String issuerUri, @NotBlank String clientId, String clientSecret, @NotBlank String appAudience) {}

    /**
     * Administrationsbereich.
     *
     * @param keycloakConsoleUrl Benutzerverwaltung in der Keycloak-Konsole (Sperren, Rollen, Passwort, FA-ADM-06)
     */
    public record Admin(String keycloakConsoleUrl) {}

    /**
     * Hilfe und Rechtliches.
     *
     * @param feedbackUrl Feedback und Fehlermeldungen (FA-SET-10), z. B. die GitHub-Issues; leer blendet den Link aus
     */
    public record Help(String feedbackUrl) {}
}
