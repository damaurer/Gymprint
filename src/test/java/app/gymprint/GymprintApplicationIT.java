package app.gymprint;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.config.PostgresTestcontainer;
import app.gymprint.security.AuthoritiesConstants;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.info.BuildProperties;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
@Import(PostgresTestcontainer.class)
class GymprintApplicationIT {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private BuildProperties buildProperties;

    @Test
    void healthIsPublicAndUp() throws Exception {
        mockMvc.perform(get("/management/health")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("UP"));
    }

    @Test
    void accountWithoutLoginIsUnauthorized() throws Exception {
        mockMvc.perform(get("/api/account")).andExpect(status().isUnauthorized());
    }

    @Test
    void accountReturnsSignedInPerson() throws Exception {
        mockMvc
            .perform(
                get("/api/account").with(
                    oidcLogin()
                        // Eigenes Subject: Andere Tests melden sich mit dem Standard-Subject "user" ohne Namen an
                        .idToken(token ->
                            token.subject(UUID.randomUUID().toString()).claim("preferred_username", "anna").claim("name", "Anna Test")
                        )
                        .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER))
                )
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.login").value("anna"))
            .andExpect(jsonPath("$.name").value("Anna Test"))
            .andExpect(jsonPath("$.authorities[0]").value(AuthoritiesConstants.USER))
            .andExpect(jsonPath("$.appVersion").value(buildProperties.getVersion()))
            // Links der Einstellungen (#51): Kontoseite des Realms und Feedback
            .andExpect(jsonPath("$.links.account").value(org.hamcrest.Matchers.endsWith("/realms/gymprint/account")))
            .andExpect(jsonPath("$.links.feedback").value("https://github.com/damaurer/Gymprint/issues"));
    }

    @Test
    void infoShowsVersionAndCommit() throws Exception {
        mockMvc
            .perform(get("/management/info").with(oidcLogin().authorities(new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.build.version").value(buildProperties.getVersion()))
            .andExpect(jsonPath("$.git.commit.id").isNotEmpty());
    }

    @Test
    void managementRequiresAdmin() throws Exception {
        mockMvc
            .perform(get("/management/prometheus").with(oidcLogin().authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER))))
            .andExpect(status().isForbidden());
        mockMvc
            .perform(get("/management/prometheus").with(oidcLogin().authorities(new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN))))
            .andExpect(status().isOk());
    }

    @Test
    void loginRedirectsToKeycloak() throws Exception {
        mockMvc
            .perform(get("/oauth2/authorization/keycloak"))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string("Location", org.hamcrest.Matchers.startsWith("http://localhost:9080/realms/gymprint/protocol/openid-connect/auth")));
    }

    @Test
    void appRoutesAreForwardedToIndex() throws Exception {
        mockMvc.perform(get("/plans/42")).andExpect(status().isOk()).andExpect(content().string(org.hamcrest.Matchers.containsString("<gp-root")));
    }

    @Test
    void postWithoutCsrfTokenIsRejected() throws Exception {
        mockMvc.perform(post("/api/account").with(oidcLogin())).andExpect(status().isForbidden());
        mockMvc.perform(post("/api/account").with(oidcLogin()).with(csrf())).andExpect(status().isMethodNotAllowed());
    }
}
