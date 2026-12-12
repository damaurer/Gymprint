package app.gymprint.account.keycloak;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Zugang zur Admin-API des Realms über den Service-Account {@code gymprint-admin-client} (#41, #46). Die Adresse
 * ergibt sich aus {@code gymprint.oidc.issuer-uri}; das Geheimnis kommt aus {@code GYMPRINT_KC_ADMIN_CLIENT_SECRET}.
 *
 * @param clientId Client mit Service-Account (Rechte nur auf Benutzer dieses Realms)
 * @param clientSecret Client-Geheimnis; ohne Wert sind Einladungen nicht möglich
 * @param baseUrl Basisadresse des Keycloak für die Admin-API, wenn {@code /admin/} unter der öffentlichen Adresse des
 *     Issuers gesperrt ist (z. B. {@code https://sso.intern.example.org}); leer = Host des Issuers. Der Token kommt
 *     weiter vom Issuer.
 */
@Validated
@ConfigurationProperties(prefix = "gymprint.keycloak-admin")
public record KeycloakAdminProperties(@NotBlank String clientId, String clientSecret, String baseUrl) {}
