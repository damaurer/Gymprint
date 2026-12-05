package app.gymprint.account;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.domain.UserProfile;
import app.gymprint.account.repository.UserProfileRepository;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;

/** Profil anlegen und abgleichen, Eigentümer aus der Anmeldung und /api/account (#43). */
class UserProfileIT extends AbstractRepositoryIT {

    @Autowired
    private UserProfileService service;

    @Autowired
    private UserProfileRepository profiles;

    @Test
    void firstSignInCreatesProfileAndLaterSignInsTakeOverChanges() {
        String subject = UUID.randomUUID().toString();
        UserProfile created = service.syncFromIdToken(user(subject, Map.of("name", "Sam Sportler", "email", "sam@localhost.test", "locale", "de")));
        assertThat(created.getDisplayName()).isEqualTo("Sam Sportler");
        assertThat(created.getEmail()).isEqualTo("sam@localhost.test");
        assertThat(created.getLanguage()).isEqualTo("de");
        assertThat(created.getCreatedAt()).isNotNull();

        // Unverändert: kein Schreibzugriff
        UserProfile same = service.syncFromIdToken(user(subject, Map.of("name", "Sam Sportler", "email", "sam@localhost.test", "locale", "de")));
        assertThat(same.getId()).isEqualTo(created.getId());
        assertThat(same.getVersion()).isEqualTo(created.getVersion());

        // In Keycloak geändert: beim nächsten Login übernommen
        UserProfile changed = service.syncFromIdToken(user(subject, Map.of("name", "Sam Neu", "email", "neu@localhost.test", "locale", "en")));
        assertThat(changed.getId()).isEqualTo(created.getId());
        assertThat(changed.getDisplayName()).isEqualTo("Sam Neu");
        assertThat(changed.getEmail()).isEqualTo("neu@localhost.test");
        assertThat(changed.getLanguage()).isEqualTo("en");
        assertThat(changed.getVersion()).isEqualTo(created.getVersion() + 1);
    }

    @Test
    void overlongNameAndUnreadableLanguageDoNotBreakTheSignIn() {
        // Keycloak erlaubt je 255 Zeichen für Vor- und Nachname; der Claim name ist dann länger als die Spalte
        String name = "V".repeat(255) + " " + "N".repeat(255);
        UserProfile profile = service.syncFromIdToken(user(UUID.randomUUID().toString(), Map.of("name", name, "locale", "de-DE-u-co-phonebk-x-sehr-lang")));
        assertThat(profile.getDisplayName()).hasSize(UserProfile.DISPLAY_NAME_LENGTH).isEqualTo(name.substring(0, UserProfile.DISPLAY_NAME_LENGTH));
        assertThat(profile.getLanguage()).isNull();
    }

    @Test
    void profileIsCreatedOnlyOnceEvenWhenRequestsRace() {
        String subject = UUID.randomUUID().toString();
        Integer first = tx.execute(status -> profiles.insertIfAbsent(UUID.randomUUID(), subject));
        Integer second = tx.execute(status -> profiles.insertIfAbsent(UUID.randomUUID(), subject));
        assertThat(first).isEqualTo(1);
        assertThat(second).isZero();
        UUID id = profiles.findIdByKeycloakSubject(subject).orElseThrow();
        assertThat(service.profileIdFor(user(subject, Map.of("name", "Spät")))).isEqualTo(id);
    }

    @Test
    void accountReturnsProfileRolesAndOwnId() throws Exception {
        TestUser sportler1 = newUser();
        TestUser sportler2 = newUser();
        assertThat(sportler1.ownerId()).isNotEqualTo(sportler2.ownerId());

        mockMvc
            .perform(get("/api/account").with(sportler1.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(sportler1.ownerId().toString()))
            .andExpect(jsonPath("$.name").value("Test Person"))
            .andExpect(jsonPath("$.timeZone").isEmpty())
            .andExpect(jsonPath("$.keycloakSubject").doesNotExist());
        mockMvc.perform(get("/api/account").with(sportler2.login())).andExpect(jsonPath("$.id").value(sportler2.ownerId().toString()));
    }

    @Test
    void ownerIsNeverTakenFromTheRequest() throws Exception {
        TestUser sportler1 = newUser();
        TestUser sportler2 = newUser();
        // Parameter mit fremder ID ändern nichts an der Person
        mockMvc
            .perform(get("/api/account").param("ownerId", sportler2.ownerId().toString()).param("id", sportler2.ownerId().toString()).with(sportler1.login()))
            .andExpect(jsonPath("$.id").value(sportler1.ownerId().toString()));
    }

    @Test
    void timeZoneComesFromTheClient() throws Exception {
        TestUser user = newUser();
        mockMvc
            .perform(
                put("/api/account/time-zone").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"timeZone\": \"Europe/Berlin\"}")
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.timeZone").value("Europe/Berlin"));
        assertThat(service.get(user.ownerId()).getTimeZone()).isEqualTo("Europe/Berlin");

        mockMvc
            .perform(put("/api/account/time-zone").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"timeZone\": \"Mars/Olympus\"}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.account.invalidTimeZone"));
        mockMvc
            .perform(put("/api/account/time-zone").with(oidcLogin()).contentType(MediaType.APPLICATION_JSON).content("{\"timeZone\": \"UTC\"}"))
            .andExpect(status().isForbidden());
    }

    private static OidcUser user(String subject, Map<String, Object> claims) {
        OidcIdToken token = OidcIdToken.withTokenValue("test-token")
            .subject(subject)
            .claims(all -> all.putAll(claims))
            .issuedAt(Instant.now())
            .expiresAt(Instant.now().plusSeconds(300))
            .build();
        return new DefaultOidcUser(List.of(), token);
    }
}
