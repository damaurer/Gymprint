package app.gymprint.admin;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.hasItems;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.slf4j.LoggerFactory;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/** Administrationsbereich (#44): Zugriff nur für ROLE_ADMIN, Betriebsansichten, Maskierung, Log-Level zur Laufzeit. */
@TestPropertySource(properties = "gymprint.admin.keycloak-console-url=https://sso.example.test/admin/gymprint/console/")
class AdminAccessIT extends AbstractRepositoryIT {

    private static final String LOGGER = "app.gymprint.admin.probe";

    private static RequestPostProcessor admin() {
        return oidcLogin().authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    private static RequestPostProcessor sportler() {
        return oidcLogin().authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER));
    }

    @ParameterizedTest
    @ValueSource(
        strings = {
            "/api/admin/overview",
            "/management/info",
            "/management/metrics",
            "/management/env",
            "/management/configprops",
            "/management/loggers",
            "/management/prometheus",
        }
    )
    void membersGetForbiddenAndAdminsGetAccess(String path) throws Exception {
        mockMvc.perform(get(path).with(sportler())).andExpect(status().isForbidden()).andExpect(jsonPath("$.errorKey").value("error.forbidden"));
        mockMvc.perform(get(path)).andExpect(status().isUnauthorized()).andExpect(jsonPath("$.errorKey").value("error.unauthorized"));
        mockMvc.perform(get(path).with(admin())).andExpect(status().isOk());
    }

    @Test
    void overviewListsAreasAndKeycloakConsole() throws Exception {
        mockMvc
            .perform(get("/api/admin/overview").with(admin()))
            .andExpect(jsonPath("$.areas[*].key", hasItems("operations", "users", "privacy")))
            .andExpect(jsonPath("$.openItems").isNumber())
            .andExpect(jsonPath("$.keycloakConsoleUrl").value("https://sso.example.test/admin/gymprint/console/"));
    }

    @Test
    void healthShowsDetailsOnlyToAdmins() throws Exception {
        mockMvc.perform(get("/management/health")).andExpect(jsonPath("$.status").value("UP")).andExpect(jsonPath("$.components").doesNotExist());
        mockMvc.perform(get("/management/health/liveness")).andExpect(status().isOk());
        mockMvc
            .perform(get("/management/health").with(admin()))
            .andExpect(jsonPath("$.components.db.status").value("UP"))
            .andExpect(jsonPath("$.components.db.details.database").value("PostgreSQL"));
    }

    @Test
    void configurationShowsValuesButMasksSecrets() throws Exception {
        String env = mockMvc
            .perform(get("/management/env").with(admin()))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        // Einfache Werte sind sichtbar, Geheimnisse nicht
        assertThat(env).contains("\"management.endpoints.web.base-path\"").contains("\"/management\"");
        assertThat(env).contains("\"gymprint.oidc.client-secret\"").doesNotContain("gymprint-local-dev-only");
        assertThat(env).contains("\"spring.datasource.password\"");

        String props = mockMvc.perform(get("/management/configprops").with(admin())).andReturn().getResponse().getContentAsString();
        assertThat(props).contains("keycloakConsoleUrl").doesNotContain("gymprint-local-dev-only");
    }

    @Test
    void logLevelChangeTakesEffectImmediately() throws Exception {
        ch.qos.logback.classic.Logger logger = (ch.qos.logback.classic.Logger) LoggerFactory.getLogger(LOGGER);
        assertThat(logger.isDebugEnabled()).isFalse();

        mockMvc
            .perform(
                post("/management/loggers/{name}", LOGGER).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"configuredLevel\": \"DEBUG\"}")
            )
            .andExpect(status().isNoContent());
        assertThat(logger.isDebugEnabled()).isTrue();
        mockMvc.perform(get("/management/loggers/{name}", LOGGER).with(admin())).andExpect(jsonPath("$.effectiveLevel").value("DEBUG"));

        mockMvc
            .perform(post("/management/loggers/{name}", LOGGER).with(sportler()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"configuredLevel\": \"TRACE\"}"))
            .andExpect(status().isForbidden());
        mockMvc
            .perform(post("/management/loggers/{name}", LOGGER).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"configuredLevel\": null}"))
            .andExpect(status().isNoContent());
        assertThat(logger.isDebugEnabled()).isFalse();
    }
}
