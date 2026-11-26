package app.gymprint.account.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.account.service.UserProfileDto;
import app.gymprint.account.service.UserProfileService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.List;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.info.BuildProperties;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Liefert der App die angemeldete Person mit Profil, Rollen und App-Version (#43). Ohne Anmeldung antwortet die
 * Sicherheitskette mit 401.
 */
@RestController
@RequestMapping("/api/account")
public class AccountResource {

    private final String appVersion;
    private final Links links;
    private final CurrentUserService currentUser;
    private final UserProfileService profiles;

    // BuildProperties fehlt, wenn ohne Maven gebaut wurde (z. B. direkt aus der IDE)
    public AccountResource(
        ObjectProvider<BuildProperties> buildProperties,
        // Über @Value statt GymprintProperties: account hängt von keinem anderen Modul ab
        @Value("${gymprint.oidc.issuer-uri}") String issuerUri,
        @Value("${gymprint.help.feedback-url:}") String feedbackUrl,
        CurrentUserService currentUser,
        UserProfileService profiles
    ) {
        BuildProperties properties = buildProperties.getIfAvailable();
        this.appVersion = properties != null ? properties.getVersion() : null;
        String feedback = feedbackUrl == null || feedbackUrl.isBlank() ? null : feedbackUrl;
        // Kontoseite des Realms (Passwort, Zwei-Faktor, Sitzungen); Benutzer bleiben in Keycloak (FA-ADM-06)
        this.links = new Links(issuerUri.replaceAll("/+$", "") + "/account", feedback);
        this.currentUser = currentUser;
        this.profiles = profiles;
    }

    @GetMapping
    public AccountDto account(Authentication authentication) {
        UserProfileDto profile = UserProfileDto.of(profiles.get(currentUser.ownerId()));
        return AccountDto.of(authentication, profile, appVersion, links);
    }

    /** Zeitzone des Geräts für Tagesgrenzen (Wochenstatistik, Erinnerungen); IANA-Kennung wie {@code Europe/Berlin}. */
    @PutMapping("/time-zone")
    public AccountDto changeTimeZone(Authentication authentication, @Valid @RequestBody TimeZoneRequest request) {
        ZoneId zone;
        try {
            zone = ZoneId.of(request.timeZone());
        } catch (DateTimeException exception) {
            throw new InvalidTimeZoneException();
        }
        UserProfileDto profile = UserProfileDto.of(profiles.changeTimeZone(currentUser.ownerId(), zone));
        return AccountDto.of(authentication, profile, appVersion, links);
    }

    public record TimeZoneRequest(@NotBlank @Size(max = 64) String timeZone) {}

    /**
     * Links für die Einstellungen (#51): {@code account} ist die Kontoseite von Keycloak, {@code feedback} der Weg zu
     * Feedback und Fehlermeldungen (FA-SET-10, fehlt, wenn nicht eingerichtet).
     */
    public record Links(String account, String feedback) {}

    /**
     * {@code id} ist die Profil-ID (Eigentümer aller Daten), {@code login} der Benutzername in Keycloak,
     * {@code appVersion} die Version der laufenden App (Anzeige in den Einstellungen, #51), {@code links} die Links der
     * Einstellungen.
     */
    public record AccountDto(
        UUID id,
        String login,
        String name,
        String email,
        String language,
        String timeZone,
        List<String> authorities,
        String appVersion,
        Links links
    ) {
        static AccountDto of(Authentication authentication, UserProfileDto profile, String appVersion, Links links) {
            OidcUser user = (OidcUser) authentication.getPrincipal();
            // Rollen aus der Anmeldung (nach KeycloakAuthoritiesMapper), nicht die unveränderten des Principals
            List<String> authorities = authentication.getAuthorities().stream().map(GrantedAuthority::getAuthority).sorted().toList();
            return new AccountDto(
                profile.id(),
                user.getPreferredUsername(),
                profile.displayName(),
                profile.email(),
                profile.language(),
                profile.timeZone(),
                authorities,
                appVersion,
                links
            );
        }
    }
}
