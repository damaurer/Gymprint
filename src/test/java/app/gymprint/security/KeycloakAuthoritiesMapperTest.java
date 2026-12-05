package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class KeycloakAuthoritiesMapperTest {

    @Test
    void readsRolesClaim() {
        assertThat(KeycloakAuthoritiesMapper.rolesFrom(Map.of("roles", List.of("ROLE_USER", "offline_access")))).containsExactly(
            "ROLE_USER",
            "offline_access"
        );
    }

    @Test
    void readsRealmAccessRoles() {
        assertThat(KeycloakAuthoritiesMapper.rolesFrom(Map.of("realm_access", Map.of("roles", List.of("ROLE_ADMIN"))))).containsExactly(
            "ROLE_ADMIN"
        );
    }

    @Test
    void withoutRolesReturnsEmpty() {
        assertThat(KeycloakAuthoritiesMapper.rolesFrom(Map.of())).isEmpty();
    }
}
