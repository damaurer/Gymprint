package app.gymprint.account;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.keycloak.KeycloakAdminClient;
import app.gymprint.account.keycloak.KeycloakUnavailableException;
import app.gymprint.account.service.AccountDeletionService;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.MutableClock;
import app.gymprint.test.TestUser;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.web.client.ResourceAccessException;

/**
 * Fällt Keycloak bei der Kontolöschung aus (#52), sind die Daten trotzdem sofort gelöscht; das Löschen in Keycloak
 * holt der Lauf mit wachsendem Abstand nach. Bis dahin ist keine Anmeldung möglich, und die Administration sieht den
 * Eintrag als offenen Punkt.
 */
@Import(AccountDeletionRetryIT.Clocks.class)
class AccountDeletionRetryIT extends AbstractRepositoryIT {

    @TestConfiguration(proxyBeanMethods = false)
    static class Clocks {

        @Bean
        @Primary
        MutableClock testClock() {
            return new MutableClock();
        }
    }

    @MockitoBean
    private KeycloakAdminClient keycloak;

    @Autowired
    private AccountDeletionService deletions;

    @Autowired
    private ExampleNoteService notes;

    @Autowired
    private MutableClock clock;

    @Autowired
    private JdbcTemplate jdbc;

    @AfterEach
    void resetClock() {
        clock.reset();
    }

    @Test
    void keycloakOutageIsRetriedUntilTheUserIsDeleted() throws Exception {
        TestUser user = newUser();
        notes.create(user.ownerId(), null, "Kreuzheben");
        doThrow(new KeycloakUnavailableException(new ResourceAccessException("Verbindung abgelehnt"))).when(keycloak).deleteUser(anyString());

        mockMvc.perform(delete("/api/account").with(user.login()).with(csrf())).andExpect(status().isNoContent());

        assertThat(jdbc.queryForObject("select count(*) from user_profile where id = ?", Long.class, user.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select count(*) from example_note where owner_id = ?", Long.class, user.ownerId())).isZero();
        assertThat(jdbc.queryForMap("select attempts, last_error from account_deletion where keycloak_user_id = ?", user.subject()))
            .containsEntry("attempts", 1)
            .containsEntry("last_error", "ResourceAccessException");
        assertThat(deletions.isPending(user.subject())).isTrue();

        // Eine noch gültige Anmeldung legt kein neues Profil an
        mockMvc.perform(get("/api/account").with(user.login())).andExpect(status().isUnauthorized());
        assertThat(jdbc.queryForObject("select count(*) from user_profile where keycloak_subject = ?", Long.class, user.subject())).isZero();

        // Die Administration sieht die verzögerte Löschung
        mockMvc
            .perform(get("/api/admin/overview").with(admin()))
            .andExpect(jsonPath("$.areas[?(@.key == 'users')].openItems").value(org.hamcrest.Matchers.hasItem(org.hamcrest.Matchers.greaterThanOrEqualTo(1))));

        // Vor Ablauf des Abstands kein neuer Versuch; danach mit wieder erreichbarem Keycloak gelöscht
        deletions.retryDue();
        verify(keycloak, times(1)).deleteUser(user.subject());
        doNothing().when(keycloak).deleteUser(anyString());
        clock.advance(Duration.ofMinutes(2));
        deletions.retryDue();

        verify(keycloak, times(2)).deleteUser(user.subject());
        assertThat(deletions.isPending(user.subject())).isFalse();
    }

    @Test
    void secondFailureDoublesTheDelay() throws Exception {
        TestUser user = newUser();
        doThrow(new KeycloakUnavailableException(new ResourceAccessException("Zeitüberschreitung"))).when(keycloak).deleteUser(anyString());
        mockMvc.perform(delete("/api/account").with(user.login()).with(csrf())).andExpect(status().isNoContent());

        clock.advance(Duration.ofMinutes(1));
        deletions.retryDue();
        assertThat(jdbc.queryForObject("select attempts from account_deletion where keycloak_user_id = ?", Integer.class, user.subject())).isEqualTo(2);

        // Zweiter Fehlschlag: 2 Minuten Abstand
        clock.advance(Duration.ofSeconds(90));
        deletions.retryDue();
        verify(keycloak, times(2)).deleteUser(user.subject());
        clock.advance(Duration.ofSeconds(31));
        deletions.retryDue();
        verify(keycloak, times(3)).deleteUser(user.subject());
    }

    @Test
    void deletingWithoutLoginIsUnauthorizedAndWithoutCsrfForbidden() throws Exception {
        TestUser user = newUser();
        mockMvc.perform(delete("/api/account").with(csrf())).andExpect(status().isUnauthorized());
        mockMvc.perform(delete("/api/account").with(user.login())).andExpect(status().isForbidden());
        assertThat(jdbc.queryForObject("select count(*) from user_profile where id = ?", Long.class, user.ownerId())).isOne();
    }

    private static org.springframework.test.web.servlet.request.RequestPostProcessor admin() {
        return oidcLogin()
            .idToken(token -> token.subject("admin-" + UUID.randomUUID()).claim("preferred_username", "admin"))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }
}
