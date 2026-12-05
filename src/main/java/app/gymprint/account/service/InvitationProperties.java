package app.gymprint.account.service;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;
import org.springframework.validation.annotation.Validated;

/**
 * Einladungen (#46, docs/03 B4).
 *
 * @param validity Gültigkeit des Links und der Einladung, Standard 7 Tage (wie {@code actionTokenGeneratedByAdminLifespan})
 * @param memberQuota Standard für das Kontingent je Mitglied, bis die Administration es ändert (FA-AUTH-10, Standard 0)
 * @param redirectUri Ziel nach dem Passwort setzen: die Willkommensseite von Gymprint; im Realm als Redirect-URI eingetragen
 * @param clientId Client, zu dem Keycloak nach den Aktionen zurückführt
 * @param retention abgelaufene und widerrufene Einladungen so lange nach dem Schließen aufbewahren (#125, Regel
 *     {@code invitations})
 */
@Validated
@ConfigurationProperties(prefix = "gymprint.invitations")
public record InvitationProperties(
    @NotNull Duration validity,
    @Min(0) int memberQuota,
    @NotBlank String redirectUri,
    @NotBlank String clientId,
    @DefaultValue("90d") Duration retention
) {}
