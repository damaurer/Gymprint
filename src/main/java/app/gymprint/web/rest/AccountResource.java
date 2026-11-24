package app.gymprint.web.rest;

import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Liefert der App die angemeldete Person. Ohne Anmeldung antwortet die Sicherheitskette mit 401. */
@RestController
@RequestMapping("/api")
public class AccountResource {

    @GetMapping("/account")
    public AccountDto account(Authentication authentication) {
        OidcUser user = (OidcUser) authentication.getPrincipal();
        // Rollen aus der Anmeldung (nach KeycloakAuthoritiesMapper), nicht die unveränderten des Principals
        List<String> authorities = authentication.getAuthorities().stream().map(GrantedAuthority::getAuthority).sorted().toList();
        return new AccountDto(user.getPreferredUsername(), user.getFullName(), user.getEmail(), authorities);
    }

    public record AccountDto(String login, String name, String email, List<String> authorities) {}
}
