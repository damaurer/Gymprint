package app.gymprint.security;

import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.authority.mapping.GrantedAuthoritiesMapper;
import org.springframework.security.oauth2.core.oidc.user.OidcUserAuthority;

/**
 * Übernimmt die Realm-Rollen aus dem ID-Token. Keycloak liefert sie im Claim {@code roles}
 * (Mapper im Realm) oder als {@code realm_access.roles}. Nur Rollen mit Präfix {@code ROLE_} zählen.
 */
public class KeycloakAuthoritiesMapper implements GrantedAuthoritiesMapper {

    @Override
    public Collection<? extends GrantedAuthority> mapAuthorities(Collection<? extends GrantedAuthority> authorities) {
        Set<GrantedAuthority> mapped = new HashSet<>();
        for (GrantedAuthority authority : authorities) {
            if (authority instanceof OidcUserAuthority oidc) {
                mapped.addAll(authoritiesFrom(oidc.getAttributes()));
            }
        }
        return mapped;
    }

    /** Rollen mit Präfix {@code ROLE_} aus den Claims eines Tokens, auch für Zugriffstokens der Apps (ADR 0127). */
    public static Set<GrantedAuthority> authoritiesFrom(Map<String, Object> claims) {
        return rolesFrom(claims).stream().filter(role -> role.startsWith("ROLE_")).map(SimpleGrantedAuthority::new).collect(Collectors.toUnmodifiableSet());
    }

    static List<String> rolesFrom(Map<String, Object> claims) {
        if (claims.get("roles") instanceof Collection<?> roles) {
            return roles.stream().map(String::valueOf).toList();
        }
        if (claims.get("realm_access") instanceof Map<?, ?> realmAccess && realmAccess.get("roles") instanceof Collection<?> roles) {
            return roles.stream().map(String::valueOf).toList();
        }
        return List.of();
    }
}
