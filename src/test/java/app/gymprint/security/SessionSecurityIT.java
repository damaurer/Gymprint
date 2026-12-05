package app.gymprint.security;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrlPattern;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/** Sitzung und Abmeldung mit angemeldeter Person aus {@code oidcLogin()}, ohne Keycloak (#42). */
class SessionSecurityIT extends AbstractRepositoryIT {

    @Autowired
    private MockMvc mvc;

    @Autowired
    private ClientRegistrationRepository registrations;

    private RequestPostProcessor sportler1() {
        return oidcLogin()
            .clientRegistration(registrations.findByRegistrationId("keycloak"))
            .idToken(token -> token.claim("preferred_username", "sportler1").claim("sid", "sso-1"));
    }

    @Test
    void signedInPersonReachesTheApiWithAValidToken() throws Exception {
        mvc.perform(get("/api/account").with(sportler1())).andExpect(status().isOk()).andExpect(jsonPath("$.login").value("sportler1"));
    }

    @Test
    void apiWithoutSessionAnswers401AsProblem() throws Exception {
        mvc.perform(get("/api/account")).andExpect(status().isUnauthorized()).andExpect(jsonPath("$.errorKey").value("error.unauthorized"));
    }

    @Test
    void logoutNeedsCsrfToken() throws Exception {
        mvc.perform(post("/logout").with(sportler1())).andExpect(status().isForbidden());
    }

    @Test
    void logoutRedirectsToKeycloakAndBackToWelcome() throws Exception {
        mvc
            .perform(post("/logout").with(sportler1()).with(csrf()))
            .andExpect(status().isFound())
            .andExpect(redirectedUrlPattern("**/protocol/openid-connect/logout?id_token_hint=*&post_logout_redirect_uri=http://localhost/welcome"));
    }

    @Test
    void backChannelEndpointNeedsNoCsrfButAValidLogoutToken() throws Exception {
        // Keycloak schickt kein CSRF-Token; ein ungültiges Logout-Token lehnt der Endpunkt mit 400 ab
        mvc.perform(post("/logout/connect/back-channel/keycloak").param("logout_token", "invalid")).andExpect(status().isBadRequest());
    }
}
