package app.gymprint.account.web.rest;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.service.AccountDeletionService;
import app.gymprint.account.service.CurrentUserService;
import app.gymprint.account.service.UserProfileDto;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.info.BuildProperties;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Liefert der App die angemeldete Person mit Profil, Rollen und App-Version (#43), die Datenauskunft und die
 * Kontolöschung (#52). Ohne Anmeldung antwortet die Sicherheitskette mit 401. Alles hier geht auch ohne
 * Einwilligung in die aktuellen Datenschutzhinweise (ADR 0020).
 */
@RestController
@RequestMapping("/api/account")
public class AccountResource {

    private final String appVersion;
    private final Links links;
    private final CurrentUserService currentUser;
    private final UserProfileService profiles;
    private final UserDataRegistry userData;
    private final AccountDeletionService deletions;
    private final Clock clock;

    // BuildProperties fehlt, wenn ohne Maven gebaut wurde (z. B. direkt aus der IDE)
    public AccountResource(
        ObjectProvider<BuildProperties> buildProperties,
        // Über @Value statt GymprintProperties: account hängt von keinem anderen Modul ab
        @Value("${gymprint.oidc.issuer-uri}") String issuerUri,
        @Value("${gymprint.help.feedback-url:}") String feedbackUrl,
        CurrentUserService currentUser,
        UserProfileService profiles,
        UserDataRegistry userData,
        AccountDeletionService deletions,
        Clock clock
    ) {
        BuildProperties properties = buildProperties.getIfAvailable();
        this.appVersion = properties != null ? properties.getVersion() : null;
        String feedback = feedbackUrl == null || feedbackUrl.isBlank() ? null : feedbackUrl;
        // Kontoseite des Realms (Passwort, Zwei-Faktor, Sitzungen); Benutzer bleiben in Keycloak (FA-ADM-06)
        this.links = new Links(issuerUri.replaceAll("/+$", "") + "/account", feedback);
        this.currentUser = currentUser;
        this.profiles = profiles;
        this.userData = userData;
        this.deletions = deletions;
        this.clock = clock;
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

    /**
     * Datenauskunft (FA-SET-06): alle eigenen Daten als JSON-Datei ({@code gymprint-export}, Schema unter
     * {@code docs/formate/}), gestreamt. {@code exclude} lässt Abschnitte weg; der Client spiegelt so die Abschnitte,
     * die er nicht selbst in IndexedDB führt, für den Export ohne Verbindung.
     */
    @GetMapping("/export")
    @RateLimited(name = "account-export")
    public void export(@RequestParam(name = "exclude", required = false) Set<String> exclude, HttpServletResponse response) throws IOException {
        UUID ownerId = currentUser.ownerId();
        Instant now = clock.instant();
        String filename = "gymprint-export-" + LocalDate.ofInstant(now, ZoneOffset.UTC) + ".json";
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8);
        response.setHeader(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment().filename(filename).build().toString());
        Set<String> excluded = exclude == null ? Set.of() : exclude;
        userData.exportTo(ownerId, now, section -> !excluded.contains(section), response.getOutputStream());
    }

    /**
     * Konto samt aller Daten löschen (FA-AUTH-08): Fachdaten in einer Transaktion, alle Sitzungen der Person, danach
     * das Keycloak-Konto (bei Ausfall automatisch nachgeholt). Die doppelte Bestätigung führt der Client.
     */
    @DeleteMapping
    public ResponseEntity<Void> delete(Authentication authentication, HttpServletRequest request, HttpServletResponse response) {
        deletions.deleteAccount(currentUser.ownerId());
        // Sitzung dieses Geräts beenden, sonst schriebe Spring Session sie am Ende der Anfrage wieder zurück
        new SecurityContextLogoutHandler().logout(request, response, authentication);
        return ResponseEntity.noContent().build();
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
